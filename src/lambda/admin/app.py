"""
Admin Lambda: Manages document upload, deletion, and re-indexing.
Provides endpoints for /api/docs listing and /api/delete-doc.
"""

import json
import boto3
import logging
import os
from datetime import datetime
from typing import List, Dict

logger = logging.getLogger()
logger.setLevel(logging.INFO)

s3_client = boto3.client('s3')
dynamodb_client = boto3.client('dynamodb')

SOP_BUCKET = os.environ['SOP_BUCKET']
VECTOR_BUCKET = os.environ['VECTOR_BUCKET']
REGISTRY_TABLE = os.environ['REGISTRY_TABLE']


def list_documents():
    """
    Lambda handler for GET /api/docs endpoint.
    Returns list of indexed documents with status and chunk counts.
    """
    logger.info("Listing documents")
    
    try:
        # Scan document registry
        response = dynamodb_client.scan(
            TableName=REGISTRY_TABLE,
            ProjectionExpression='doc_id, title, category, platform, risk, chunks_count, status, ingested_at'
        )
        
        documents = []
        for item in response.get('Items', []):
            doc = {
                'doc_id': item['doc_id']['S'],
                'title': item.get('title', {}).get('S', 'Unknown'),
                'category': item.get('category', {}).get('S', 'General'),
                'platform': item.get('platform', {}).get('S', 'General'),
                'risk': item.get('risk', {}).get('S', 'Medium'),
                'chunks_count': int(item.get('chunks_count', {}).get('N', 0)),
                'status': item.get('status', {}).get('S', 'pending'),
                'ingested_at': item.get('ingested_at', {}).get('S', '')
            }
            documents.append(doc)
        
        # Sort by ingested_at descending
        documents.sort(key=lambda x: x['ingested_at'], reverse=True)
        
        logger.info(f"Retrieved {len(documents)} documents")
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'documents': documents,
                'total': len(documents)
            })
        }
    
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Failed to list documents: {error_msg}", exc_info=True)
        
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'error': 'Failed to list documents',
                'details': error_msg
            })
        }


def delete_document(doc_id: str) -> Dict:
    """
    Delete a document and its vectors from the system.
    """
    logger.info(f"Deleting document {doc_id}")
    
    try:
        # Find all vectors for this document
        vectors_deleted = 0
        
        # List all vectors in S3
        response = s3_client.list_objects_v2(
            Bucket=VECTOR_BUCKET,
            Prefix='vectors/',
            MaxKeys=10000
        )
        
        if 'Contents' in response:
            for obj in response['Contents']:
                vector_key = obj['Key']
                
                # Check if this vector belongs to the doc
                try:
                    vector_response = s3_client.get_object(
                        Bucket=VECTOR_BUCKET,
                        Key=vector_key
                    )
                    vector_data = json.loads(vector_response['Body'].read())
                    
                    if vector_data.get('metadata', {}).get('doc_id') == doc_id:
                        # Delete vector
                        s3_client.delete_object(
                            Bucket=VECTOR_BUCKET,
                            Key=vector_key
                        )
                        vectors_deleted += 1
                except Exception as e:
                    logger.warning(f"Failed to process vector {vector_key}: {str(e)}")
                    continue
        
        # Delete from registry
        dynamodb_client.delete_item(
            TableName=REGISTRY_TABLE,
            Key={
                'doc_id': {'S': doc_id},
                'uploaded_at': {'N': '0'}  # Will need to handle this better
            }
        )
        
        logger.info(f"Deleted {vectors_deleted} vectors for {doc_id}")
        
        return {
            'statusCode': 200,
            'body': {
                'message': f'Document {doc_id} deleted',
                'vectors_deleted': vectors_deleted
            }
        }
    
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Failed to delete document {doc_id}: {error_msg}", exc_info=True)
        
        return {
            'statusCode': 500,
            'body': {
                'error': 'Failed to delete document',
                'details': error_msg
            }
        }


def get_upload_url(doc_id: str) -> str:
    """
    Generate a pre-signed URL for uploading a document to S3.
    """
    logger.info(f"Generating upload URL for {doc_id}")
    
    try:
        s3_key = f"sops/{doc_id}.pdf"
        
        url = s3_client.generate_presigned_url(
            'put_object',
            Params={
                'Bucket': SOP_BUCKET,
                'Key': s3_key,
                'ContentType': 'application/pdf'
            },
            ExpiresIn=3600  # 1 hour
        )
        
        logger.info(f"Generated presigned URL for {s3_key}")
        
        return url
    
    except Exception as e:
        logger.error(f"Failed to generate upload URL: {str(e)}")
        raise


def lambda_handler(event, context):
    """
    Admin Lambda handler for document management endpoints.
    Supports:
    - GET /api/docs - list documents
    - POST /api/delete-doc - delete a document
    - POST /api/upload-url - get presigned upload URL
    """
    logger.info(f"Received admin event: {json.dumps(event)}")
    
    try:
        # Determine operation from path
        path = event.get('path', '')
        method = event.get('httpMethod', 'GET')
        
        # Route to handler
        if method == 'GET' and '/docs' in path:
            return list_documents()
        
        elif method == 'POST' and '/delete-doc' in path:
            body = json.loads(event.get('body', '{}'))
            doc_id = body.get('doc_id')
            
            if not doc_id:
                return {
                    'statusCode': 400,
                    'body': json.dumps({'error': 'doc_id is required'})
                }
            
            result = delete_document(doc_id)
            return {
                'statusCode': result['statusCode'],
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps(result['body'])
            }
        
        elif method == 'POST' and '/upload-url' in path:
            body = json.loads(event.get('body', '{}'))
            doc_id = body.get('doc_id')
            
            if not doc_id:
                return {
                    'statusCode': 400,
                    'headers': {'Content-Type': 'application/json'},
                    'body': json.dumps({'error': 'doc_id is required'})
                }
            
            upload_url = get_upload_url(doc_id)
            
            return {
                'statusCode': 200,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({
                    'upload_url': upload_url,
                    'doc_id': doc_id,
                    'expires_in': 3600
                })
            }
        
        else:
            return {
                'statusCode': 404,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'Endpoint not found'})
            }
    
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Admin operation failed: {error_msg}", exc_info=True)
        
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'error': 'Operation failed',
                'details': error_msg
            })
        }
