"""
Feedback Lambda: Records user feedback (thumbs up/down) for answers.
"""

import json
import boto3
import logging
import os
import uuid
from datetime import datetime

logger = logging.getLogger()
logger.setLevel(logging.INFO)

dynamodb_client = boto3.client('dynamodb')

FEEDBACK_TABLE = os.environ.get('FEEDBACK_TABLE', 'sop-rag-feedback-poc')


def lambda_handler(event, context):
    """
    Main Lambda handler for /api/feedback endpoint.
    Records feedback (thumbs up/down) for answers.
    """
    logger.info(f"Received feedback event: {json.dumps(event)}")
    
    try:
        # Parse request
        body = json.loads(event.get('body', '{}'))
        
        session_id = body.get('session_id')
        feedback_type = body.get('feedback_type', '').lower()  # 'thumbs_up' or 'thumbs_down'
        comments = body.get('comments', '')
        question = body.get('question', '')
        answer_summary = body.get('answer_summary', '')
        
        if not session_id or feedback_type not in ['thumbs_up', 'thumbs_down']:
            return {
                'statusCode': 400,
                'headers': {'Content-Type': 'application/json'},
                'body': json.dumps({'error': 'Invalid feedback type or missing session_id'})
            }
        
        # Create feedback item
        feedback_id = str(uuid.uuid4())
        timestamp = int(datetime.utcnow().timestamp())
        
        item = {
            'feedback_id': {'S': feedback_id},
            'session_id': {'S': session_id},
            'timestamp': {'N': str(timestamp)},
            'feedback_type': {'S': feedback_type},
            'comments': {'S': comments},
            'question_summary': {'S': question[:200]},
            'answer_summary': {'S': answer_summary[:300]},
            'created_at': {'S': datetime.utcnow().isoformat()}
        }
        
        # Store feedback
        dynamodb_client.put_item(
            TableName=FEEDBACK_TABLE,
            Item=item
        )
        
        logger.info(f"Stored feedback {feedback_id} for session {session_id}")
        
        return {
            'statusCode': 200,
            'headers': {
                'Content-Type': 'application/json',
                'Access-Control-Allow-Origin': '*'
            },
            'body': json.dumps({
                'feedback_id': feedback_id,
                'message': 'Feedback recorded successfully',
                'timestamp': datetime.utcnow().isoformat()
            })
        }
    
    except Exception as e:
        error_msg = str(e)
        logger.error(f"Feedback failed: {error_msg}", exc_info=True)
        
        return {
            'statusCode': 500,
            'headers': {'Content-Type': 'application/json'},
            'body': json.dumps({
                'error': 'Failed to record feedback',
                'details': error_msg
            })
        }
