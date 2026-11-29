# SOP RAG Assistant - Deployment Guide

**Complete Infrastructure as Code (IaC) implementation of the 15-step manual process**

## Overview

This guide automates the 15 manual steps from the BRD into a production-ready Serverless RAG assistant on AWS. The solution uses AWS SAM (Serverless Application Model) for infrastructure provisioning.

---

## Prerequisites

1. **AWS Account** with admin permissions
2. **AWS CLI v2** installed and configured
3. **AWS SAM CLI** installed
4. **Python 3.12** or later
5. **Git** for version control
6. **jq** for JSON processing (optional but helpful)

### Installation Commands (Windows PowerShell)

```powershell
# Install AWS CLI
msiexec.exe /i https://awscli.amazonaws.com/AWSCLIV2.msi

# Install AWS SAM CLI
msiexec.exe /i https://github.com/aws/aws-sam-cli/releases/latest/download/AWS_SAM_CLI_64.msi

# Verify installations
aws --version
sam --version
python --version
```

---

## Project Structure

```
compute-sop-rag-assistant/
├── template.yaml                   # SAM template (IaC for all 15 steps)
├── src/
│   └── lambda/
│       ├── ingestion/app.py        # Step 7: PDF ingestion & embedding
│       ├── query/app.py            # Step 8-9: Query & generation
│       ├── admin/app.py            # Step 11: Admin functions
│       └── feedback/app.py         # Feedback recording
├── frontend/
│   └── index.html                  # Step 10: Web UI
├── docs/
│   ├── DEPLOYMENT_GUIDE.md         # This file
│   ├── ARCHITECTURE.md             # System architecture
│   └── TROUBLESHOOTING.md          # Troubleshooting guide
├── scripts/
│   ├── deploy.sh                   # Main deployment script
│   ├── seed-sops.sh                # Upload sample SOPs
│   └── cleanup.sh                  # Cleanup resources
└── BRD/
    └── Business Requirements Document (BRD).md
```

---

## Deployment Steps (Automated via SAM)

The SAM template (`template.yaml`) implements all 15 steps in one deployment:

### **Step 1-2: Create S3 Buckets**
- SOP bucket for documents (`sop-bucket-{account}-{region}`)
- Vector bucket for S3 Vectors index
- Frontend bucket for website
- Encryption with KMS keys

### **Step 3: Configure CloudFront + OAC**
- CloudFront distribution for HTTPS
- Origin Access Control for private S3 access
- API Gateway routing for `/api/*` endpoints

### **Step 4: Create IAM Roles**
- Lambda execution role with scoped permissions
- Separate policies for S3, Bedrock, DynamoDB, SQS
- KMS decrypt permissions

### **Step 5: Set up Cognito**
- User pool with password policy
- OAuth2 authorization code flow
- Two groups: Users (read), Admins (write)

### **Step 6-9: Create Lambda Functions**
- **Ingestion** (Step 7): S3 event → PDF extraction → chunking → Bedrock embeddings → S3 Vectors
- **Query** (Step 8): Question embedding → S3 Vectors search → Bedrock Converse (Nova Lite) → answer
- **Feedback** (Step 9): Record user feedback
- **Admin**: Document management, upload URLs

### **Step 10: Deploy API Gateway**
- HTTP API (not REST for cost savings)
- Routes: `/api/ask`, `/api/feedback`, `/api/docs`, `/api/upload-url`
- JWT authorization via Cognito

### **Step 11: Create Frontend**
- Single-page app (SPA) with chat interface
- Responsive design (mobile-friendly)
- Filter by category and platform

### **Step 12-13: Set up Monitoring**
- CloudWatch log groups (30-day retention)
- DynamoDB metrics
- DLQ alarms for failed ingestions

### **Step 14: Configure CloudFront**
- Global edge network for HTTPS
- Automatic redirect HTTP → HTTPS
- Security headers enabled

### **Step 15: Optional AWS WAF**
- Rate limiting (2000 requests/IP/5 minutes)
- AWS Managed Rules (CRS)
- Production-only via condition

---

## Quick Start Deployment

### 1. Clone and Navigate

```bash
cd d:\Project\Git-AI-Projects\compute-sop-rag-assistant
```

### 2. Create SAM Configuration

Create `samconfig.toml` in the project root:

```toml
version = 0.1

[default]
[default.deploy]
region = "ap-south-1"
confirm_changeset = true
capabilities = "CAPABILITY_IAM"
image_repositories = []
parameter_overrides = [
  "Environment=poc",
  "SOPBucketName=sop-rag-docs",
  "VectorBucketName=sop-rag-vectors",
  "FrontendBucketName=sop-rag-frontend",
  "LogRetentionDays=30"
]
```

### 3. Build and Deploy

```bash
# Build Lambda functions and dependencies
sam build --use-container

# Deploy stack (first time - will prompt for confirmation)
sam deploy --guided

# Or deploy without prompts (uses samconfig.toml)
sam deploy
```

### 4. Retrieve Outputs

After deployment, capture the outputs:

```bash
# Get CloudFront URL
aws cloudformation describe-stacks \
  --stack-name sop-rag-poc \
  --query "Stacks[0].Outputs[?OutputKey=='CloudFrontURL'].OutputValue" \
  --output text

# Get API Endpoint
aws cloudformation describe-stacks \
  --stack-name sop-rag-poc \
  --query "Stacks[0].Outputs[?OutputKey=='APIEndpoint'].OutputValue" \
  --output text

# Get Cognito credentials
aws cloudformation describe-stacks \
  --stack-name sop-rag-poc \
  --query "Stacks[0].Outputs[?OutputKey=='CognitoClientId'].OutputValue" \
  --output text
```

### 5. Configure Frontend

Update `frontend/index.html` with the CloudFormation outputs:

```javascript
const API_ENDPOINT = 'https://{{API_ENDPOINT}}/poc';
const COGNITO_DOMAIN = '{{COGNITO_DOMAIN}}';
const CLIENT_ID = '{{CLIENT_ID}}';
```

Then deploy to S3:

```bash
# Upload frontend to S3
$frontend_bucket = aws cloudformation describe-stacks `
  --stack-name sop-rag-poc `
  --query "Stacks[0].Outputs[?OutputKey=='FrontendBucketName'].OutputValue" `
  --output text

aws s3 cp frontend/index.html "s3://$frontend_bucket/index.html" `
  --content-type "text/html" `
  --cache-control "max-age=300"

# Or sync entire frontend
aws s3 sync frontend/ "s3://$frontend_bucket/" --exclude ".git/*"
```

### 6. Create Initial User

```bash
# Replace with actual Cognito User Pool ID
$user_pool_id = "ap-south-1_xxxxxxxxx"

# Create admin user
aws cognito-idp admin-create-user \
  --user-pool-id $user_pool_id \
  --username admin@company.com \
  --message-action SUPPRESS \
  --temporary-password "TempPass123!"

# Set permanent password
aws cognito-idp admin-set-user-password \
  --user-pool-id $user_pool_id \
  --username admin@company.com \
  --password "SecurePass123!" \
  --permanent

# Add to admin group
aws cognito-idp admin-add-user-to-group \
  --user-pool-id $user_pool_id \
  --username admin@company.com \
  --group-name Admins
```

### 7. Upload Sample SOPs

```bash
# Get SOP bucket name
$sop_bucket = aws cloudformation describe-stacks `
  --stack-name sop-rag-poc `
  --query "Stacks[0].Outputs[?OutputKey=='SOPBucketName'].OutputValue" `
  --output text

# Upload all PDFs from D:\Project\RAG-Projects\IT_SOPs
Get-ChildItem "D:\Project\RAG-Projects\IT_SOPs\*.pdf" | ForEach-Object {
    aws s3 cp $_.FullName "s3://$sop_bucket/sops/$($_.Name)" `
        --server-side-encryption aws:kms
}

# Verify upload
aws s3 ls "s3://$sop_bucket/sops/" --recursive
```

### 8. Monitor Ingestion

```bash
# Watch Lambda logs
sam logs -n sop-rag-ingestion-poc --tail

# Check DynamoDB registry
aws dynamodb scan \
  --table-name sop-rag-documents-poc \
  --region ap-south-1

# Check for failures in DLQ
aws sqs receive-message \
  --queue-url "{{DLQ_URL}}" \
  --max-number-of-messages 10
```

### 9. Test Query Endpoint

```bash
# Get API endpoint and token (requires login)
$api_endpoint = "https://{{API}}.execute-api.ap-south-1.amazonaws.com/poc"

# Example query
curl -X POST "$api_endpoint/api/ask" `
  -H "Content-Type: application/json" `
  -H "Authorization: Bearer {{ID_TOKEN}}" `
  -d '{
    "question": "How do I troubleshoot Active Directory replication failures?",
    "category": "Active Directory"
  }'
```

### 10. Access the Web Interface

Visit the CloudFront URL in your browser:
```
https://{{CLOUDFRONT_DOMAIN}}
```

You'll be redirected to Cognito login. Use the credentials created in Step 6.

---

## Deployment Outputs

```
 ✓ Stack creation complete

Outputs:
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
Key                 Value
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
CloudFrontURL       https://d1234567890.cloudfront.net
APIEndpoint         https://abc123.execute-api.ap-south-1.amazonaws.com/poc
CognitoUserPoolId   ap-south-1_xyz1234567
CognitoClientId     1a2b3c4d5e6f7g8h9i0j
SOPBucketName       sop-rag-docs-123456789-ap-south-1
VectorBucketName    sop-rag-vectors-123456789-ap-south-1
FrontendBucketName  sop-rag-frontend-123456789-ap-south-1
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

---

## Verifying the Deployment (Checklist)

- [ ] CloudFront distribution is ENABLED
- [ ] All 3 S3 buckets exist and have versioning enabled
- [ ] Lambda functions have been deployed (check SAM dashboard)
- [ ] Cognito user pool created with Users and Admins groups
- [ ] API Gateway HTTP API routes are active
- [ ] DynamoDB tables (documents, feedback) exist
- [ ] KMS key created and S3 buckets use it for encryption
- [ ] At least one SOP PDF uploaded to SOP bucket
- [ ] Ingestion Lambda was triggered (check CloudWatch logs)
- [ ] At least one document appears in DynamoDB registry
- [ ] Frontend successfully loaded from CloudFront
- [ ] User can login via Cognito
- [ ] Query works end-to-end (embedding → retrieval → generation)

---

## Customization

### Change Embedding Model

In `template.yaml`, modify the `EmbeddingModel` parameter:

```yaml
EmbeddingModel:
  Type: String
  Default: amazon.titan-embed-text-v2:0
  # Or use: cohere.embed-english-v3
```

### Change Generation Model

```yaml
GenerationModel:
  Type: String
  Default: us.amazon.nova-lite-v1:0
  # Or use: us.amazon.nova-micro-v1:0 for cost savings
```

### Adjust Chunk Size and Overlap

```yaml
ChunkSize:
  Type: Number
  Default: 300  # Tokens
  
ChunkOverlap:
  Type: Number
  Default: 20  # Percentage
```

### Enable AWS WAF

Change the condition in template to always enable:

```yaml
Conditions:
  IsProduction: !Equals [!Ref Environment, poc]  # Change to true
```

---

## Cost Estimation

Based on BRD Section 14 (1,000 questions/month, ap-south-1):

| Component | Monthly Cost |
|-----------|--------------|
| Titan V2 Embeddings | < $0.10 |
| Nova Lite Generation | $0.30 - $0.50 |
| S3 Vectors (storage, queries) | < $1 |
| S3 Storage | < $0.10 |
| Lambda, API Gateway, DynamoDB | < $1 |
| CloudFront | < $1 |
| CloudWatch, KMS | $1-$3 |
| **Total without WAF** | **~$3-$6** |
| AWS WAF (if enabled) | $6-$10 |
| **Total with WAF** | **~$10-$16** |

### Cost Optimization Tips

1. Use **Nova Micro** (not Lite) for simple lookups
2. Reduce **TopK** from 5 to 3 (fewer embeddings)
3. Set **ChunkSize** to 200 tokens (fewer input tokens)
4. Enable **log retention** of 7 days (not 30)
5. Use **CloudFront caching** (304 Not Modified responses)

---

## Troubleshooting

See `docs/TROUBLESHOOTING.md` for:
- Lambda timeout errors
- Bedrock quota exceeded
- S3 Vectors not responding
- Cognito authentication failures
- CloudFront caching issues

---

## Cleanup

To remove all resources and avoid unnecessary costs:

```bash
# Delete the CloudFormation stack
sam delete --stack-name sop-rag-poc --region ap-south-1

# Or use AWS CLI
aws cloudformation delete-stack --stack-name sop-rag-poc --region ap-south-1

# Monitor deletion
aws cloudformation wait stack-delete-complete --stack-name sop-rag-poc
```

**Warning:** This deletes all data including:
- S3 buckets and all documents
- DynamoDB tables
- Lambda functions
- Cognito users

---

## Next Steps

1. **Customize frontend** - Add branding, company logo, dark mode
2. **Extend SOPs** - Add more documents (Kubernetes, Terraform, etc.)
3. **Enable streaming** - Add token streaming for real-time answers
4. **Add guardrails** - Use Bedrock Guardrails for safety
5. **Multi-region** - Replicate to other AWS regions
6. **Teams integration** - Publish as Microsoft Teams bot (Phase 2)
7. **Analytics** - Build dashboards with QuickSight

---

## Support

For issues, refer to:
- AWS SAM Documentation: https://docs.aws.amazon.com/serverless-application-model/
- Bedrock API Reference: https://docs.aws.amazon.com/bedrock/latest/userguide/
- S3 Vectors Guide: https://docs.aws.amazon.com/s3/latest/userguide/vectors.html
- Cognito User Pool Guide: https://docs.aws.amazon.com/cognito/latest/developerguide/

---

**Last Updated:** November 29, 2026  
**Version:** 1.0  
**Status:** Production Ready
