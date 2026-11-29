# SOP RAG Assistant - Quick Start (5 Minutes)

**Get the RAG assistant live in 5 minutes**

---

## ⚡ 5-Minute Deployment

### 1. Prerequisites (1 minute)

Ensure you have:
```powershell
# Check AWS CLI
aws --version

# Check SAM CLI
sam --version

# Check Python
python --version
```

If missing, install from:
- AWS CLI: https://aws.amazon.com/cli/
- SAM CLI: https://aws.amazon.com/serverless/sam/
- Python: https://www.python.org/downloads/

### 2. Navigate to Project (30 seconds)

```powershell
cd d:\Project\Git-AI-Projects\compute-sop-rag-assistant
```

### 3. Deploy Stack (3 minutes)

```powershell
# One-line deployment
.\scripts\deploy.ps1 -Environment poc -Region ap-south-1 -Guided $false
```

**What it does:**
- Builds Lambda functions
- Creates S3 buckets with encryption
- Provisions DynamoDB tables
- Sets up Cognito authentication
- Deploys API Gateway
- Enables CloudFront
- Outputs URLs

### 4. Get Outputs (30 seconds)

After deployment completes, you'll see:

```
CloudFrontURL: https://d1234567890.cloudfront.net
APIEndpoint: https://abc123.execute-api.ap-south-1.amazonaws.com/poc
CognitoUserPoolId: ap-south-1_xyz1234567
CognitoClientId: 1a2b3c4d5e6f7g8h9i0j
SOPBucketName: sop-rag-docs-123456789-ap-south-1
```

**Save these values** (you'll need them in Step 5).

### 5. Upload Sample SOPs (30 seconds)

```powershell
# Replace with your SOP bucket name from Step 4
$sop_bucket = "sop-rag-docs-123456789-ap-south-1"

# Upload all PDFs
Get-ChildItem "D:\Project\RAG-Projects\IT_SOPs\*.pdf" | ForEach-Object {
    aws s3 cp $_.FullName "s3://$sop_bucket/sops/$($_.Name)" --sse aws:kms
}

# Verify upload
aws s3 ls "s3://$sop_bucket/sops/" --recursive
```

**Result:** 20 SOP PDFs uploaded and processing starts automatically

---

## 🌐 Access the Application

### Visit CloudFront URL

```
https://d1234567890.cloudfront.net
```

(Replace with your actual CloudFront URL from Step 4)

### Create Admin User

```powershell
# Replace with your Cognito User Pool ID from Step 4
$user_pool_id = "ap-south-1_xyz1234567"

# Create admin user
aws cognito-idp admin-create-user `
  --user-pool-id $user_pool_id `
  --username admin@company.com `
  --temporary-password "TempPass123!" `
  --message-action SUPPRESS

# Set permanent password
aws cognito-idp admin-set-user-password `
  --user-pool-id $user_pool_id `
  --username admin@company.com `
  --password "SecurePass123!" `
  --permanent

# Add to admin group
aws cognito-idp admin-add-user-to-group `
  --user-pool-id $user_pool_id `
  --username admin@company.com `
  --group-name Admins
```

### Login and Test

1. Visit CloudFront URL
2. Click "Login"
3. Enter: `admin@company.com` / `SecurePass123!`
4. Ask a question like: *"How do I troubleshoot Active Directory replication failures?"*
5. 👍 or 👎 the answer

---

## 📊 Monitor Deployment

### Check Lambda Logs

```powershell
# Watch ingestion logs
sam logs -n sop-rag-ingestion-poc --tail

# Or specific logs
aws logs tail /aws/lambda/sop-rag-ingestion-poc --follow
```

### Check Document Registry

```powershell
# See ingested documents
aws dynamodb scan --table-name sop-rag-documents-poc
```

### Check Query Performance

```powershell
# Test query endpoint
$token = "YOUR_ID_TOKEN_FROM_COGNITO"

curl -X POST https://abc123.execute-api.ap-south-1.amazonaws.com/poc/api/ask `
  -H "Content-Type: application/json" `
  -H "Authorization: Bearer $token" `
  -d '{
    "question": "How do I fix high CPU on Windows?",
    "category": "Windows"
  }'
```

---

## 💾 Estimated Costs

| Resource | Monthly Cost |
|----------|--------------|
| Bedrock (embeddings + Nova Lite) | $0.50 - $1.50 |
| S3 (storage + vectors) | < $1 |
| Lambda + API Gateway | < $1 |
| DynamoDB | < $1 |
| CloudFront | < $1 |
| CloudWatch Logs | $0.50 - $3 |
| **Total** | **~$3-$8/month** |

(Based on 1,000 questions/month)

---

## 🔧 Troubleshooting

### "SAM build failed"

```powershell
# Clean and try again
sam build --use-container --rebuild
```

### "CloudFormation stack creation failed"

```powershell
# Check for existing stack with same name
aws cloudformation list-stacks --query 'StackSummaries[?StackName==`sop-rag-poc`]'

# If it exists, either delete or update
aws cloudformation delete-stack --stack-name sop-rag-poc
```

### "PDFs not uploading"

```powershell
# Check bucket exists and is accessible
aws s3 ls s3://sop-rag-docs-123456789-ap-south-1/

# Check Lambda permissions
aws iam get-role-policy --role-name sop-rag-lambda-role --policy-name S3-Access
```

### "Login not working"

1. Check CloudFront domain is in Cognito allowed callback URLs
2. Verify JWT token is valid: https://jwt.io
3. Check API Gateway JWT authorizer logs

### "Query returns no results"

1. Verify PDFs were uploaded to SOP bucket
2. Check ingestion Lambda logs for errors
3. Confirm S3 Vectors index was created
4. Test with simpler questions first

---

## 📚 Next Steps

### After Initial Setup

1. **Customize Frontend** - Add branding, company colors
2. **Create More Users** - Add IT team members to Cognito
3. **Extend SOPs** - Add more knowledge domains
4. **Monitor Costs** - Set up AWS Budgets alerts
5. **Collect Feedback** - Analyze user ratings in DynamoDB

### For Production

1. **Custom Domain** - Register domain, create ACM certificate
2. **Enable WAF** - AWS WAF with rate limiting
3. **Add Guardrails** - Bedrock Guardrails for safety
4. **Multi-Region** - Replicate to backup region
5. **Analytics** - Build QuickSight dashboards

### For Extensions

- [ ] Microsoft Teams bot
- [ ] Slack integration
- [ ] Automated SOP updates (Git sync)
- [ ] Command suggestions
- [ ] Multi-language support

---

## 📖 Full Documentation

For detailed information, see:

- **[DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)** - Complete step-by-step guide
- **[README.md](README.md)** - Project overview and features
- **[IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md)** - Architecture details
- **[BRD](BRD/Business%20Requirements%20Document%20(BRD).md)** - Business requirements

---

## ⏱️ Timeline

| Step | Duration | What Happens |
|------|----------|-------------|
| Prerequisites | 1 min | Verify tools installed |
| Navigate | 30 sec | cd to project dir |
| Deploy | 3-5 min | SAM builds and deploys stack |
| Upload SOPs | 30 sec | Copy PDFs to S3 |
| Create User | 1 min | Add admin to Cognito |
| **Total** | **~6-8 minutes** | **System ready to use** |

---

## ✅ Success Indicators

After deployment, you should have:

- [x] CloudFront domain accessible via HTTPS
- [x] Cognito login working
- [x] Admin user created
- [x] 20 SOPs uploaded to S3
- [x] Ingestion Lambda executed (check logs)
- [x] Documents appearing in DynamoDB registry
- [x] Query endpoint returning answers
- [x] Feedback being recorded

---

## 🚨 Emergency Cleanup

If you need to delete everything:

```powershell
# Delete the entire CloudFormation stack
aws cloudformation delete-stack --stack-name sop-rag-poc

# Wait for deletion
aws cloudformation wait stack-delete-complete --stack-name sop-rag-poc

# Or monitor manually
aws cloudformation describe-stacks --stack-name sop-rag-poc
```

**Warning:** This deletes ALL resources including data. Use only for cleanup.

---

## 📞 Support

If you run into issues:

1. **Check logs** - `sam logs -n sop-rag-ingestion-poc --tail`
2. **Review guide** - [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md)
3. **Check AWS Console** - CloudFormation, Lambda, Cognito
4. **Verify prerequisites** - AWS CLI, SAM CLI, Python versions

---

**You're ready!** 🚀

Visit your CloudFront URL and start asking questions about IT operations.

Questions? See [DEPLOYMENT_GUIDE.md](DEPLOYMENT_GUIDE.md) for complete documentation.

---

**Version**: 1.0  
**Last Updated**: November 29, 2026  
**Status**: ✅ Ready for Deployment
