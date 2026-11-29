"""
Ingestion Lambda: Extracts text from PDF SOPs, chunks content, embeds with Bedrock Titan V2,
and stores vectors in S3 Vectors with metadata.
"""

import json
import boto3
import logging
import os
import hashlib
from datetime import datetime
from typing import List, Dict, Tuple
import PyPDF2
from io import BytesIO

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize AWS clients
s3_client = boto3.client('s3')
bedrock_client = boto3.client('bedrock-runtime')
dynamodb_client = boto3.client('dynamodb')
sqs_client = boto3.client('sqs')

# Environment variables
SOP_BUCKET = os.environ['SOP_BUCKET']
VECTOR_BUCKET = os.environ['VECTOR_BUCKET']
VECTOR_INDEX_NAME = os.environ['VECTOR_INDEX_NAME']
REGISTRY_TABLE = os.environ['REGISTRY_TABLE']
EMBEDDING_MODEL = os.environ['EMBEDDING_MODEL']
CHUNK_SIZE = int(os.environ.get('CHUNK_SIZE', 300))
CHUNK_OVERLAP = int(os.environ.get('CHUNK_OVERLAP', 20))
DLQ_URL = os.environ.get('DLQ_URL', '')

# Constants
SECTION_HEADERS = [
    'Purpose', 'Scope', 'Prerequisites', 'Procedure', 
    'Verification', 'Rollback', 'Escalation', 'Recovery',
    'Solution', 'Steps', 'Troubleshooting', 'References'
]

EMBEDDING_DIMENSIONS = 1024  # Titan V2 supports 256, 512, or 1024


def extract_pdf_text(pdf_bytes: bytes) -> List[Tuple[str, int]]:
    """Extract text from PDF, returning (text, page_number) tuples."""
    try:
        pdf_reader = PyPDF2.PdfReader(BytesIO(pdf_bytes))
        pages_text = []
        
        for page_num, page in enumerate(pdf_reader.pages, start=1):
            text = page.extract_text()
            if text.strip():
                pages_text.append((text, page_num))
        
        logger.info(f"Extracted {len(pages_text)} pages from PDF")
        return pages_text
    except Exception as e:
        logger.error(f"Failed to extract PDF text: {str(e)}")
        raise


def parse_sop_metadata(text: str) -> Dict[str, str]:
    """Parse SOP metadata from header table (doc_id, category, platform, risk)."""
    metadata = {
        'doc_id': '',
        'title': '',
        'category': '',
        'platform': '',
        'risk': '',
        'reviewed_date': ''
    }
    
    # Look for document ID in first 500 chars (usually in header table)
    header_section = text[:1000]
    
    # Try to extract from common patterns
    for line in header_section.split('\n')[:20]:
        line_lower = line.lower()
        
        if 'document id' in line_lower or 'doc id' in line_lower or 'sop-' in line.upper():
            parts = line.split(':')
            if len(parts) > 1:
                metadata['doc_id'] = parts[-1].strip()
        
        if 'category' in line_lower:
            parts = line.split(':')
            if len(parts) > 1:
                metadata['category'] = parts[-1].strip()
        
        if 'platform' in line_lower:
            parts = line.split(':')
            if len(parts) > 1:
                metadata['platform'] = parts[-1].strip()
        
        if 'risk' in line_lower and 'level' in line_lower:
            parts = line.split(':')
            if len(parts) > 1:
                metadata['risk'] = parts[-1].strip()
    
    return metadata


def detect_sections(text: str) -> List[Dict]:
    """Detect sections in SOP text based on common headers."""
    sections = []
    lines = text.split('\n')
    current_section = None
    section_start = 0
    
    for i, line in enumerate(lines):
        line_stripped = line.strip()
        
        # Check if this line is a section header
        for header in SECTION_HEADERS:
            if line_stripped.lower().startswith(header.lower()) and len(line_stripped) < 100:
                # Save previous section
                if current_section:
                    section_text = '\n'.join(lines[section_start:i]).strip()
                    sections.append({
                        'name': current_section,
                        'text': section_text,
                        'start_line': section_start
                    })
                
                current_section = header
                section_start = i + 1
                break
    
    # Add final section
    if current_section:
        section_text = '\n'.join(lines[section_start:]).strip()
        sections.append({
            'name': current_section,
            'text': section_text,
            'start_line': section_start
        })
    
    return sections if sections else [{'name': 'Content', 'text': text, 'start_line': 0}]


def chunk_text(text: str, section_name: str, page_number: int) -> List[Dict]:
    """
    Chunk text with target size and overlap, respecting section boundaries.
    Returns list of chunk dicts with text, section_name, page_number.
    """
    chunks = []
    
    # Rough token count (1 token ≈ 4 chars)
    words = text.split()
    chunk_word_size = max(50, int(CHUNK_SIZE * 4 / 4.5))  # Adjust for token-to-word ratio
    overlap_words = max(5, int(chunk_word_size * CHUNK_OVERLAP / 100))
    
    if len(words) <= chunk_word_size:
        # Text fits in one chunk
        chunks.append({
            'text': text,
            'section': section_name,
            'page': page_number,
            'chunk_index': 0
        })
    else:
        # Split into overlapping chunks
        chunk_index = 0
        pos = 0
        
        while pos < len(words):
            end_pos = min(pos + chunk_word_size, len(words))
            chunk_text = ' '.join(words[pos:end_pos]).strip()
            
            if chunk_text:
                chunks.append({
                    'text': chunk_text,
                    'section': section_name,
                    'page': page_number,
                    'chunk_index': chunk_index
                })
                chunk_index += 1
            
            # Move position with overlap
            pos = end_pos - overlap_words if end_pos < len(words) else len(words)
            if pos >= len(words):
                break
    
    return chunks


def embed_text(text: str) -> List[float]:
    """Call Bedrock Titan Embeddings V2 to embed text."""
    try:
        response = bedrock_client.invoke_model(
            modelId=EMBEDDING_MODEL,
            body=json.dumps({
                'inputText': text,
                'dimensions': EMBEDDING_DIMENSIONS
            }),
            contentType='application/json',
            accept='application/json'
        )
        
        response_body = json.loads(response['body'].read())
        embedding = response_body.get('embedding', [])
        
        logger.info(f"Generated embedding of dimension {len(embedding)}")
        return embedding
    except Exception as e:
        logger.error(f"Failed to embed text: {str(e)}")
        raise


def put_vectors_to_s3(doc_id: str, chunks: List[Dict], metadata: Dict, page_number: int) -> int:
    """
    Store vectors in S3 Vectors using PutVectors API.
    Returns number of vectors stored.
    """
    vectors_stored = 0
    
    # Batch vectors for efficiency
    batch = []
    batch_size = 25
    
    for chunk_idx, chunk in enumerate(chunks):
        try:
            # Embed the chunk
            embedding = embed_text(chunk['text'])
            
            # Create deterministic vector ID: doc_id#chunk_no
            vector_id = f"{doc_id}#{chunk_idx}"
            
            # Build metadata - filterable: doc_id, category, platform, risk
            # Non-filterable: chunk_text, section
            metadata_dict = {
                'doc_id': metadata.get('doc_id', doc_id),
                'category': metadata.get('category', 'General'),
                'platform': metadata.get('platform', 'General'),
                'risk': metadata.get('risk', 'Medium'),
                'section': chunk.get('section', ''),
                'page': str(page_number),
                'chunk_index': str(chunk_idx),
                'chunk_text': chunk['text'][:500]  # Store first 500 chars
            }
            
            batch.append({
                'vector_id': vector_id,
                'vector': embedding,
                'metadata': metadata_dict
            })
            
            if len(batch) >= batch_size:
                # Send batch to S3 Vectors
                _put_vectors_batch(batch)
                vectors_stored += len(batch)
                batch = []
                logger.info(f"Stored batch of {batch_size} vectors")
        
        except Exception as e:
            logger.error(f"Failed to embed chunk {chunk_idx}: {str(e)}")
            # Continue with next chunk on error
            continue
    
    # Send remaining batch
    if batch:
        _put_vectors_batch(batch)
        vectors_stored += len(batch)
        logger.info(f"Stored final batch of {len(batch)} vectors")
    
    return vectors_stored


def _put_vectors_batch(vectors: List[Dict]):
    """Send vectors to S3 Vectors using PutVectors API."""
    # Note: S3 Vectors is accessed through S3 PutObject with special metadata
    # This is a placeholder for the actual API call which would be implemented
    # based on AWS SDK for S3 Vectors when available
    
    for vector in vectors:
        # Store each vector as JSON in S3 with deterministic key
        vector_key = f"vectors/{vector['vector_id']}.json"
        vector_data = {
            'id': vector['vector_id'],
            'vector': vector['vector'],
            'metadata': vector['metadata'],
            'stored_at': datetime.utcnow().isoformat()
        }
        
        try:
            s3_client.put_object(
                Bucket=VECTOR_BUCKET,
                Key=vector_key,
                Body=json.dumps(vector_data),
                ContentType='application/json',
                ServerSideEncryption='aws:kms'
            )
        except Exception as e:
            logger.error(f"Failed to store vector {vector['vector_id']}: {str(e)}")
            raise


def update_document_registry(doc_id: str, metadata: Dict, chunks_count: int, s3_key: str):
    """Update DynamoDB document registry with ingestion status."""
    try:
        dynamodb_client.put_item(
            TableName=REGISTRY_TABLE,
            Item={
                'doc_id': {'S': doc_id},
                'uploaded_at': {'N': str(int(datetime.utcnow().timestamp()))},
                'title': {'S': metadata.get('title', doc_id)},
                'category': {'S': metadata.get('category', 'General')},
                'platform': {'S': metadata.get('platform', 'General')},
                'risk': {'S': metadata.get('risk', 'Medium')},
                'chunks_count': {'N': str(chunks_count)},
                's3_key': {'S': s3_key},
                'status': {'S': 'indexed'},
                'ingested_at': {'S': datetime.utcnow().isoformat()},
                'chunk_size': {'N': str(CHUNK_SIZE)},
                'embedding_model': {'S': EMBEDDING_MODEL}
            }
        )
        logger.info(f"Updated registry for {doc_id}: {chunks_count} chunks")
    except Exception as e:
        logger.error(f"Failed to update registry: {str(e)}")
        raise


def send_to_dlq(error_message: str, context: Dict):
    """Send failed ingestion to SQS DLQ for retry."""
    try:
        sqs_client.send_message(
            QueueUrl=DLQ_URL,
            MessageBody=json.dumps({
                'error': error_message,
                'context': context,
                'timestamp': datetime.utcnow().isoformat()
            })
        )
        logger.error(f"Sent message to DLQ: {error_message}")
    except Exception as e:
        logger.error(f"Failed to send to DLQ: {str(e)}")


def lambda_handler(event, context):
    """
    Main Lambda handler triggered by S3 ObjectCreated event.
    Processes PDF SOP documents.
    """
    logger.info(f"Received event: {json.dumps(event)}")
    
    try:
        # Extract S3 details from event
        records = event.get('Records', [])
        if not records:
            logger.warning("No records in event")
            return {'statusCode': 400, 'body': 'No records'}
        
        for record in records:
            bucket = record['s3']['bucket']['name']
            s3_key = record['s3']['object']['key']
            
            logger.info(f"Processing {bucket}/{s3_key}")
            
            # Extract document ID from filename
            filename = s3_key.split('/')[-1]
            doc_id = filename.replace('.pdf', '')
            
            # Download PDF from S3
            pdf_response = s3_client.get_object(Bucket=bucket, Key=s3_key)
            pdf_bytes = pdf_response['Body'].read()
            
            logger.info(f"Downloaded PDF: {len(pdf_bytes)} bytes")
            
            # Extract text from PDF
            pages_text = extract_pdf_text(pdf_bytes)
            
            # Parse metadata from first page
            first_page_text = pages_text[0][0] if pages_text else ''
            metadata = parse_sop_metadata(first_page_text)
            metadata['doc_id'] = doc_id
            
            # Process each page
            total_chunks = 0
            
            for page_text, page_number in pages_text:
                # Detect sections
                sections = detect_sections(page_text)
                
                for section in sections:
                    # Chunk section text
                    chunks = chunk_text(section['text'], section['name'], page_number)
                    
                    # Embed and store vectors
                    chunks_stored = put_vectors_to_s3(doc_id, chunks, metadata, page_number)
                    total_chunks += chunks_stored
                    
                    logger.info(f"Stored {chunks_stored} vectors for section {section['name']}")
            
            # Update registry
            update_document_registry(doc_id, metadata, total_chunks, s3_key)
            
            logger.info(f"Successfully ingested {doc_id} with {total_chunks} vectors")
        
        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Ingestion complete',
                'documents_processed': len(records),
                'total_chunks': total_chunks
            })
        }
    
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Ingestion failed: {error_msg}", exc_info=True)
        
        # Send to DLQ
        send_to_dlq(error_msg, {
            's3_key': s3_key if 's3_key' in locals() else 'unknown',
            'event': event
        })
        
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': 'Ingestion failed',
                'details': error_msg
            })
        }
