# AWS Authentication Verification Guide

**Check if GitHub Actions successfully authenticated with AWS using OIDC**

---

## ✅ How to Verify AWS Authentication Success

### **Method 1: Check GitHub Actions Workflow Logs**

1. Go to: **GitHub Repository → Actions tab**
2. Click on the latest workflow run
3. Look for the **"Configure AWS credentials"** step
4. Expand it and check for:

✅ **Success indicators:**
```
✅ Successfully retrieved AWS credentials
✅ Setting AWS_REGION environment variable to ap-south-1
✅ Setting AWS_ROLE_SESSION_NAME environment variable to GitHubActions
```

❌ **Failure indicators:**
```
❌ Error: Unable to assume role
❌ Invalid OIDC token
❌ AssumeRole failed
❌ Access Denied
```

### **Method 2: Check "Verify AWS credentials" Step**

After "Configure AWS credentials" step, there's a step: **"Verify AWS credentials"**

✅ **This should output:**
```
{
    "UserId": "AIDACKCEVSQ6C2EXAMPLE:GitHubActions",
    "Account": "123456789012",
    "Arn": "arn:aws:iam::123456789012:role/github-actions-sop-rag-deploy"
}
✅ AWS credentials configured successfully
```

---

## 📋 Checklist: Verify OIDC Setup

### **In GitHub**

- [ ] Repository → Settings → Secrets and variables → Actions
- [ ] Secret exists: `AWS_IAM_ROLE_ARN`
- [ ] Value format: `arn:aws:iam::ACCOUNT_ID:role/github-actions-sop-rag-deploy`
- [ ] No typos in secret value

### **In AWS Console**

**IAM → Identity Providers:**
- [ ] Provider exists: `token.actions.githubusercontent.com`
- [ ] Type: OpenID Connect
- [ ] Thumbprint: `6938fd4d98bab03faadb97b34396831e3780aea1`

**IAM → Roles:**
- [ ] Role name: `github-actions-sop-rag-deploy`
- [ ] Trust relationships section shows GitHub OIDC provider
- [ ] Trust policy includes your GitHub org/repo
- [ ] Policies attached with necessary permissions

### **CloudFormation**

- [ ] Stack exists: `sop-rag-dev` (dev deployment)
- [ ] Stack status: `CREATE_COMPLETE` or `UPDATE_COMPLETE`
- [ ] All resources created (Lambda, DynamoDB, S3, etc.)

---

## 🧪 Quick Test Commands

### **Test 1: Verify OIDC Provider in AWS**

```bash
# List OIDC providers
aws iam list-open-id-connect-providers

# Should show:
# arn:aws:iam::ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com
```

### **Test 2: Verify IAM Role**

```bash
# Get role details
aws iam get-role --role-name github-actions-sop-rag-deploy

# Should output role ARN and creation date
```

### **Test 3: Verify Trust Policy**

```bash
# Get trust policy
aws iam get-role --role-name github-actions-sop-rag-deploy \
  --query 'Role.AssumeRolePolicyDocument'

# Should show OIDC provider as principal
```

### **Test 4: Check CloudFormation Stack**

```bash
# Get stack status
aws cloudformation describe-stacks \
  --stack-name sop-rag-dev \
  --region ap-south-1 \
  --query 'Stacks[0].StackStatus'

# Should output: CREATE_COMPLETE or UPDATE_COMPLETE
```

### **Test 5: Get Deployment Outputs**

```bash
# Get CloudFormation outputs
aws cloudformation describe-stacks \
  --stack-name sop-rag-dev \
  --region ap-south-1 \
  --query 'Stacks[0].Outputs'

# Should show: CloudFrontURL, APIEndpoint, etc.
```

---

## 🔍 Troubleshooting Authentication Failures

### **If GitHub Actions Shows: "AssumeRole Failed"**

**Possible causes:**
1. ❌ GitHub secret `AWS_IAM_ROLE_ARN` is incorrect
2. ❌ OIDC provider not created in AWS
3. ❌ Trust policy doesn't include your GitHub org/repo
4. ❌ IAM role doesn't exist

**Fix:**
```bash
# 1. Verify secret in GitHub
# Settings → Secrets → AWS_IAM_ROLE_ARN
# Check exact value

# 2. Verify OIDC provider
aws iam list-open-id-connect-providers

# 3. Verify trust policy includes your repo
aws iam get-role --role-name github-actions-sop-rag-deploy \
  --query 'Role.AssumeRolePolicyDocument'
```

### **If AWS Credentials Show: "AccessDenied"**

**Possible causes:**
1. ❌ IAM role missing required permissions
2. ❌ Permissions policy not attached
3. ❌ Resource ARNs too restrictive

**Fix:**
```bash
# 1. Check attached policies
aws iam list-attached-role-policies \
  --role-name github-actions-sop-rag-deploy

# 2. Check inline policies
aws iam list-role-policies \
  --role-name github-actions-sop-rag-deploy

# 3. If permissions missing, attach policy via AWS Console
```

### **If Deployment Shows: "CloudFormation StackFailure"**

**Possible causes:**
1. ❌ Lambda permissions not in IAM role
2. ❌ S3 bucket creation failed (name already exists)
3. ❌ KMS key creation failed
4. ❌ DynamoDB permissions missing

**Fix:**
```bash
# Check CloudFormation stack events
aws cloudformation describe-stack-events \
  --stack-name sop-rag-dev \
  --region ap-south-1 \
  --query 'StackEvents' | head -20
```

---

## 📊 Expected Workflow Log Output

### **Step 1: Configure AWS Credentials** ✅

```
Retrieving OIDC Provider ARN
Found OIDC Provider: arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com
Retrieving temporary AWS credentials from OIDC provider
Requesting token from OIDC provider
aws sts assume-role-with-web-identity succeeded
Setting AWS_ACCESS_KEY_ID
Setting AWS_SECRET_ACCESS_KEY
Setting AWS_SESSION_TOKEN
AWS credentials configured successfully
```

### **Step 2: Verify AWS Credentials** ✅

```
{
    "UserId": "AIDACKCEVSQ6C2EXAMPLE:GitHubActions",
    "Account": "123456789012",
    "Arn": "arn:aws:iam::123456789012:role/github-actions-sop-rag-deploy"
}
✅ AWS credentials configured successfully
```

### **Step 3: Validate SAM Template** ✅

```
Validating SAM template template.yaml
Template validated successfully
✅ SAM template validation passed
```

### **Step 4: Build SAM Application** ✅

```
Starting SAM CLI build process
Building function 'IngestionFunction'
Building function 'QueryFunction'
Building function 'AdminFunction'
Building function 'FeedbackFunction'
Build Succeeded
✅ SAM build completed successfully
```

### **Step 5: Deploy to AWS** ✅

```
Deploying CloudFormation stack sop-rag-dev
Resources created: 13
  - 3 S3 Buckets
  - 4 Lambda Functions
  - 2 DynamoDB Tables
  - 1 API Gateway
  - 1 CloudFront Distribution
  - Cognito, KMS, CloudWatch, SQS
Stack deployment completed successfully
✅ Deployment to development completed
```

### **Step 6: Post Outputs** ✅

```
CloudFront URL: https://d1234567890.cloudfront.net
API Endpoint: https://abc123.execute-api.ap-south-1.amazonaws.com/dev
Cognito Pool: ap-south-1_abcdef123456
✅ CloudFormation outputs retrieved
```

---

## 🎯 Final Verification Checklist

Before considering authentication successful:

- [ ] GitHub Actions workflow log shows "✅ AWS credentials configured successfully"
- [ ] "Verify AWS credentials" step outputs valid Account ID and Role ARN
- [ ] SAM validation step passes (no errors)
- [ ] SAM build step succeeds
- [ ] CloudFormation deployment shows stack creation events
- [ ] Stack status shows `CREATE_COMPLETE` or `UPDATE_COMPLETE`
- [ ] CloudFront URL is provided in outputs
- [ ] Can access CloudFront URL in browser (shows Cognito login)

---

## ✅ Success Indicators

**If you see ALL of these, AWS authentication is successful:**

1. ✅ GitHub Actions workflow completed without authentication errors
2. ✅ AWS credentials verified with correct Account ID
3. ✅ CloudFormation stack created successfully
4. ✅ All 13 resources deployed:
   - Lambda functions visible in AWS Console
   - S3 buckets created and encrypted
   - DynamoDB tables exist
   - API Gateway HTTP API active
   - CloudFront distribution enabled
5. ✅ CloudFront URL accessible in browser
6. ✅ Cognito login page loads

---

## 📞 If Authentication Failed

**Check GitHub Actions logs for the EXACT error:**

1. Go to Actions tab
2. Find the failed workflow
3. Expand the "Configure AWS credentials" step
4. Copy the error message
5. Cross-reference with troubleshooting section above

**Common errors:**
- `ClientError: An error occurred (ValidationError)` → Check OIDC provider setup
- `NotAssumed: User: arn:aws:iam::` → Check trust policy
- `AccessDenied: User is not authorized` → Check IAM permissions
- `ValidationError in SAM template` → Check template.yaml syntax

---

## 🚀 To Re-trigger Workflow

If you want to test authentication again:

```bash
# Option 1: Push a small change
git add .
git commit -m "test: re-trigger GitHub Actions workflow"
git push origin develop

# Option 2: Manual trigger in GitHub
# Actions → Deploy SOP RAG Assistant → Run workflow

# Option 3: Check specific step logs
# Actions → Latest run → Expand step you want to review
```

---

**To verify: Check GitHub Actions workflow logs for successful AWS authentication!**

Look for: **"✅ AWS credentials configured successfully"** message
