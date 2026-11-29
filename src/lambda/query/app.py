"""
Query Lambda: Processes user questions, retrieves relevant chunks from S3 Vectors,
and generates answers using Bedrock Nova Lite with grounding.
"""

import json
import boto3
import logging
import os
import uuid
from datetime import datetime
from typing import List, Dict, Tuple
from decimal import Decimal

logger = logging.getLogger()
logger.setLevel(logging.INFO)

# Initialize AWS clients
bedrock_client = boto3.client('bedrock-runtime')
dynamodb_client = boto3.client('dynamodb')
s3_client = boto3.client('s3')

# Environment variables
VECTOR_BUCKET = os.environ['VECTOR_BUCKET']
REGISTRY_TABLE = os.environ['REGISTRY_TABLE']
EMBEDDING_MODEL = os.environ['EMBEDDING_MODEL']
GENERATION_MODEL = os.environ['GENERATION_MODEL']
TOP_K = int(os.environ.get('TOP_K', 5))
RELEVANCE_THRESHOLD = float(os.environ.get('RELEVANCE_THRESHOLD', 0.5))
FEEDBACK_TABLE = os.environ.get('FEEDBACK_TABLE', 'sop-rag-feedback-poc')

EMBEDDING_DIMENSIONS = 1024


def embed_question(question: str) -> List[float]:
    """Embed user question using Titan V2."""
    try:
        response = bedrock_client.invoke_model(
            modelId=EMBEDDING_MODEL,
            body=json.dumps({
                'inputText': question,
                'dimensions': EMBEDDING_DIMENSIONS
            }),
            contentType='application/json',
            accept='application/json'
        )
        
        response_body = json.loads(response['body'].read())
        embedding = response_body.get('embedding', [])
        logger.info(f"Generated question embedding of dimension {len(embedding)}")
        return embedding
    except Exception as e:
        logger.error(f"Failed to embed question: {str(e)}")
        raise


def cosine_similarity(vec1: List[float], vec2: List[float]) -> float:
    """Calculate cosine similarity between two vectors."""
    import math
    
    dot_product = sum(a * b for a, b in zip(vec1, vec2))
    magnitude1 = math.sqrt(sum(a * a for a in vec1))
    magnitude2 = math.sqrt(sum(b * b for b in vec2))
    
    if magnitude1 == 0 or magnitude2 == 0:
        return 0.0
    
    return dot_product / (magnitude1 * magnitude2)


def query_vectors(question_embedding: List[float], category_filter: str = None, 
                  platform_filter: str = None) -> List[Dict]:
    """
    Query S3 Vectors for relevant chunks.
    Returns list of chunks with similarity scores.
    """
    try:
        # List all vector files in S3
        response = s3_client.list_objects_v2(
            Bucket=VECTOR_BUCKET,
            Prefix='vectors/',
            MaxKeys=1000
        )
        
        results = []
        
        if 'Contents' not in response:
            logger.warning("No vectors found in S3")
            return []
        
        for obj in response['Contents']:
            try:
                # Read vector file
                vector_response = s3_client.get_object(
                    Bucket=VECTOR_BUCKET,
                    Key=obj['Key']
                )
                vector_data = json.loads(vector_response['Body'].read())
                
                # Check metadata filters
                metadata = vector_data.get('metadata', {})
                
                if category_filter and metadata.get('category') != category_filter:
                    continue
                
                if platform_filter and metadata.get('platform') != platform_filter:
                    continue
                
                # Calculate similarity
                vector = vector_data.get('vector', [])
                similarity = cosine_similarity(question_embedding, vector)
                
                if similarity >= RELEVANCE_THRESHOLD:
                    results.append({
                        'vector_id': vector_data.get('id'),
                        'chunk_text': metadata.get('chunk_text', ''),
                        'doc_id': metadata.get('doc_id', ''),
                        'section': metadata.get('section', ''),
                        'page': int(metadata.get('page', 1)),
                        'category': metadata.get('category', ''),
                        'platform': metadata.get('platform', ''),
                        'risk': metadata.get('risk', ''),
                        'similarity': similarity
                    })
            except Exception as e:
                logger.warning(f"Failed to process vector {obj['Key']}: {str(e)}")
                continue
        
        # Sort by similarity and return top-k
        results.sort(key=lambda x: x['similarity'], reverse=True)
        return results[:TOP_K]
    
    except Exception as e:
        logger.error(f"Failed to query vectors: {str(e)}")
        return []


def get_document_title(doc_id: str) -> str:
    """Get document title from registry."""
    try:
        response = dynamodb_client.query(
            TableName=REGISTRY_TABLE,
            KeyConditionExpression='doc_id = :doc_id',
            ExpressionAttributeValues={':doc_id': {'S': doc_id}},
            Limit=1,
            ScanIndexForward=False
        )
        
        if response['Items']:
            return response['Items'][0].get('title', {}).get('S', doc_id)
        return doc_id
    except Exception as e:
        logger.warning(f"Failed to get document title: {str(e)}")
        return doc_id


def build_grounded_prompt(question: str, retrieved_chunks: List[Dict]) -> Tuple[str, List[Dict]]:
    """
    Build a prompt that grounds the answer in retrieved chunks.
    Returns (prompt, citations_list).
    """
    
    if not retrieved_chunks:
        return "No relevant SOPs found in the knowledge base. Please escalate to a senior engineer.", []
    
    # Build context from chunks
    context = "Reference SOPs:\n\n"
    citations = []
    
    for idx, chunk in enumerate(retrieved_chunks, 1):
        doc_id = chunk['doc_id']
        doc_title = get_document_title(doc_id)
        section = chunk['section']
        page = chunk['page']
        similarity = chunk['similarity']
        
        context += f"[Source {idx}] {doc_id}: {doc_title} - Section: {section} (Page {page}, Match: {similarity:.2%})\n"
        context += f"{chunk['chunk_text']}\n\n"
        
        # Store citation
        citations.append({
            'doc_id': doc_id,
            'title': doc_title,
            'section': section,
            'page': page,
            'similarity': round(similarity, 3)
        })
    
    prompt = f"""You are a helpful IT operations assistant. Answer the user's question using ONLY the provided SOP reference materials. 
If the reference materials do not contain information needed to answer the question, clearly state "I don't have information about that in the available SOPs."

IMPORTANT RULES:
1. Base your answer only on the provided SOPs
2. Do NOT make up information or instructions
3. Always cite which SOP and section you used
4. If multiple SOPs are relevant, cite all of them
5. For commands or procedures, reproduce them exactly as shown in the SOP
6. If the question cannot be answered from the SOPs, suggest escalation

REFERENCE MATERIALS:
{context}

USER QUESTION: {question}

ANSWER:
(Start your answer. Include [Source X] references where applicable.)
"""
    
    return prompt, citations


def call_bedrock_converse(prompt: str) -> Tuple[str, int]:
    """
    Call Bedrock Converse API with Nova Lite model.
    Returns (answer_text, input_tokens).
    """
    try:
        response = bedrock_client.converse(
            modelId=GENERATION_MODEL,
            messages=[
                {
                    'role': 'user',
                    'content': [
                        {
                            'type': 'text',
                            'text': prompt
                        }
                    ]
                }
            ],
            inferenceConfig={
                'temperature': 0.3,  # Low temperature for consistency
                'maxTokens': 1024,
                'topP': 0.9
            }
        )
        
        # Extract answer
        answer_text = ''
        for content in response['content']:
            if content['type'] == 'text':
                answer_text += content['text']
        
        # Get token counts
        usage = response.get('usage', {})
        input_tokens = usage.get('inputTokens', 0)
        
        logger.info(f"Generated answer with {len(answer_text)} characters")
        return answer_text, input_tokens
    
    except Exception as e:
        logger.error(f"Failed to call Bedrock: {str(e)}")
        raise


def save_query_metadata(session_id: str, question: str, answer: str, 
                       retrieved_chunks: List[Dict], input_tokens: int):
    """Save query metadata and answer to DynamoDB for feedback and analytics."""
    try:
        # Prepare metadata
        item = {
            'session_id': {'S': session_id},
            'timestamp': {'N': str(int(datetime.utcnow().timestamp()))},
            'question_text': {'S': question[:500]},  # Store first 500 chars
            'answer_text': {'S': answer[:1000]},  # Store first 1000 chars
            'chunk_count': {'N': str(len(retrieved_chunks))},
            'input_tokens': {'N': str(input_tokens)},
            'created_at': {'S': datetime.utcnow().isoformat()}
        }
        
        # Add source docs
        source_docs = list(set(chunk['doc_id'] for chunk in retrieved_chunks))
        if source_docs:
            item['source_docs'] = {'SS': source_docs}
        
        # Store in DynamoDB
        dynamodb_client.put_item(
            TableName=FEEDBACK_TABLE,
            Item=item
        )
        logger.info(f"Saved query metadata for session {session_id}")
    except Exception as e:
        logger.warning(f"Failed to save query metadata: {str(e)}")


def lambda_handler(event, context):
    """
    Main Lambda handler for /api/ask endpoint.
    """
    logger.info(f"Received event: {json.dumps(event)}")
    
    try:
        # Parse request body
        body = json.loads(event.get('body', '{}'))
        question = body.get('question', '').strip()
        category_filter = body.get('category')
        platform_filter = body.get('platform')
        session_id = body.get('session_id', str(uuid.uuid4()))
        
        if not question:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'Question is required'})
            }
        
        logger.info(f"Processing question: {question[:100]}...")
        
        # Embed question
        question_embedding = embed_question(question)
        
        # Query vectors
        retrieved_chunks = query_vectors(
            question_embedding,
            category_filter=category_filter,
            platform_filter=platform_filter
        )
        
        logger.info(f"Retrieved {len(retrieved_chunks)} relevant chunks")
        
        # Build grounded prompt
        prompt, citations = build_grounded_prompt(question, retrieved_chunks)
        
        # Generate answer
        answer, input_tokens = call_bedrock_converse(prompt)
        
        # Save metadata
        save_query_metadata(session_id, question, answer, retrieved_chunks, input_tokens)
        
        # Build response
        response_body = {
            'session_id': session_id,
            'question': question,
            'answer': answer,
            'citations': citations,
            'retrieved_chunks': len(retrieved_chunks),
            'relevance_threshold_met': len(retrieved_chunks) >= TOP_K // 2,
            'timestamp': datetime.utcnow().isoformat()
        }
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps(response_body)
        }
    
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Query failed: {error_msg}", exc_info=True)
        
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'error': 'Failed to process question',
                'details': error_msg
            })
        }
