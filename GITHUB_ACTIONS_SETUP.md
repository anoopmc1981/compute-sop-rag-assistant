# GitHub Actions Setup for SOP RAG Assistant Deployment

**Complete guide to set up GitHub Actions with AWS OIDC for secure, automated deployment**

---

## 🔐 Why OIDC?

**Before (Using Secrets):** ❌
- AWS Access Key ID + Secret stored as GitHub secrets
- Credentials stored in GitHub
- Need to rotate regularly
- Risk of exposure

**After (Using OIDC):** ✅
- No long-lived credentials stored
- Trust relationship with GitHub
- Automatic token generation per workflow run
- Short-lived credentials (1 hour)
- Audit trail in AWS

---

## 📋 Prerequisites

- GitHub repository with admin access
- AWS account with admin or IAM permissions
- AWS CLI v2 installed locally (for setup)

---

## 🔧 Setup Steps

### **Step 1: Create GitHub OIDC Provider in AWS**

This creates a trust relationship between GitHub and AWS.

#### Option A: Using AWS CLI (Recommended)

```bash
# Variables
GITHUB_ORG="YOUR_GITHUB_ORG"  # e.g., "my-company"
GITHUB_REPO="compute-sop-rag-assistant"
AWS_REGION="ap-south-1"
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)

# Create OIDC provider
aws iam create-open-id-connect-provider \
    --url "https://token.actions.githubusercontent.com" \
    --client-id-list "sts.amazonaws.com" \
    --thumbprint-list "6938fd4d98bab03faadb97b34396831e3780aea1" \
    --region $AWS_REGION

echo "✅ OIDC Provider created"
```

#### Option B: Using AWS Console

1. Go to **IAM Console** → **Identity Providers**
2. Click **Add Provider**
3. Select **OpenID Connect**
4. **Provider URL:** `https://token.actions.githubusercontent.com`
5. **Audience:** `sts.amazonaws.com`
6. **Thumbprint:** `6938fd4d98bab03faadb97b34396831e3780aea1`
7. Click **Add provider**

---

### **Step 2: Create IAM Role for GitHub Actions**

This role will be assumed by GitHub Actions workflows.

```bash
# Create trust policy JSON
cat > trust-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Federated": "arn:aws:iam::ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
      },
      "Action": "sts:AssumeRoleWithWebIdentity",
      "Condition": {
        "StringEquals": {
          "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
        },
        "StringLike": {
          "token.actions.githubusercontent.com:sub": "repo:GITHUB_ORG/compute-sop-rag-assistant:*"
        }
      }
    }
  ]
}
EOF

# Replace placeholders
sed -i "s/ACCOUNT_ID/$ACCOUNT_ID/" trust-policy.json
sed -i "s/GITHUB_ORG/$GITHUB_ORG/" trust-policy.json

# Create role
aws iam create-role \
    --role-name github-actions-sop-rag-deploy \
    --assume-role-policy-document file://trust-policy.json \
    --description "GitHub Actions role for SOP RAG Assistant deployment"

echo "✅ IAM Role created: github-actions-sop-rag-deploy"
```

---

### **Step 3: Attach Permissions Policy**

```bash
# Create permissions policy JSON
cat > permissions-policy.json << 'EOF'
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "CloudFormation",
      "Effect": "Allow",
      "Action": [
        "cloudformation:CreateStack",
        "cloudformation:UpdateStack",
        "cloudformation:DeleteStack",
        "cloudformation:DescribeStacks",
        "cloudformation:DescribeStackEvents",
        "cloudformation:ValidateTemplate",
        "cloudformation:GetTemplateSummary"
      ],
      "Resource": "arn:aws:cloudformation:*:*:stack/sop-rag-*/*"
    },
    {
      "Sid": "IAM",
      "Effect": "Allow",
      "Action": [
        "iam:CreateRole",
        "iam:DeleteRole",
        "iam:AttachRolePolicy",
        "iam:DetachRolePolicy",
        "iam:GetRole",
        "iam:PassRole",
        "iam:CreatePolicy",
        "iam:DeletePolicy",
        "iam:GetPolicy"
      ],
      "Resource": [
        "arn:aws:iam::*:role/sop-rag-*",
        "arn:aws:iam::*:policy/sop-rag-*"
      ]
    },
    {
      "Sid": "Lambda",
      "Effect": "Allow",
      "Action": [
        "lambda:CreateFunction",
        "lambda:UpdateFunctionCode",
        "lambda:GetFunction",
        "lambda:DeleteFunction",
        "lambda:AddPermission",
        "lambda:RemovePermission",
        "lambda:PublishVersion",
        "lambda:CreateEventSourceMapping"
      ],
      "Resource": "arn:aws:lambda:*:*:function/sop-rag-*"
    },
    {
      "Sid": "S3",
      "Effect": "Allow",
      "Action": [
        "s3:CreateBucket",
        "s3:DeleteBucket",
        "s3:PutBucketEncryption",
        "s3:PutBucketVersioning",
        "s3:PutBucketPolicy",
        "s3:GetBucket*",
        "s3:PutObject",
        "s3:GetObject"
      ],
      "Resource": [
        "arn:aws:s3:::sop-rag-*",
        "arn:aws:s3:::sop-rag-*/*"
      ]
    },
    {
      "Sid": "DynamoDB",
      "Effect": "Allow",
      "Action": [
        "dynamodb:CreateTable",
        "dynamodb:DeleteTable",
        "dynamodb:DescribeTable",
        "dynamodb:UpdateTable"
      ],
      "Resource": "arn:aws:dynamodb:*:*:table/sop-rag-*"
    },
    {
      "Sid": "APIGateway",
      "Effect": "Allow",
      "Action": [
        "apigateway:*"
      ],
      "Resource": "arn:aws:apigateway:*::/apis/*"
    },
    {
      "Sid": "Cognito",
      "Effect": "Allow",
      "Action": [
        "cognito-idp:CreateUserPool",
        "cognito-idp:DeleteUserPool",
        "cognito-idp:DescribeUserPool",
        "cognito-idp:CreateUserPoolClient",
        "cognito-idp:DeleteUserPoolClient"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudFront",
      "Effect": "Allow",
      "Action": [
        "cloudfront:CreateDistribution",
        "cloudfront:DeleteDistribution",
        "cloudfront:DescribeDistribution",
        "cloudfront:UpdateDistribution"
      ],
      "Resource": "*"
    },
    {
      "Sid": "KMS",
      "Effect": "Allow",
      "Action": [
        "kms:CreateKey",
        "kms:DeleteKey",
        "kms:DescribeKey",
        "kms:CreateAlias",
        "kms:DeleteAlias"
      ],
      "Resource": "*"
    },
    {
      "Sid": "CloudWatch",
      "Effect": "Allow",
      "Action": [
        "logs:CreateLogGroup",
        "logs:DeleteLogGroup",
        "logs:DescribeLogGroups",
        "logs:PutRetentionPolicy"
      ],
      "Resource": "arn:aws:logs:*:*:log-group:/aws/lambda/sop-rag-*"
    },
    {
      "Sid": "SQS",
      "Effect": "Allow",
      "Action": [
        "sqs:CreateQueue",
        "sqs:DeleteQueue",
        "sqs:GetQueueAttributes"
      ],
      "Resource": "arn:aws:sqs:*:*:sop-rag-*"
    },
    {
      "Sid": "EC2",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeImages",
        "ec2:DescribeSecurityGroups"
      ],
      "Resource": "*"
    }
  ]
}
EOF

# Attach policy to role
aws iam put-role-policy \
    --role-name github-actions-sop-rag-deploy \
    --policy-name sop-rag-deployment-policy \
    --policy-document file://permissions-policy.json

echo "✅ Permissions policy attached"
```

---

### **Step 4: Add GitHub Secret**

1. Go to your GitHub repository
2. Settings → **Secrets and variables** → **Actions**
3. Click **New repository secret**
4. **Name:** `AWS_IAM_ROLE_ARN`
5. **Value:** `arn:aws:iam::ACCOUNT_ID:role/github-actions-sop-rag-deploy`
   - Replace `ACCOUNT_ID` with your AWS account ID

```bash
# Get your role ARN
ROLE_ARN=$(aws iam get-role --role-name github-actions-sop-rag-deploy --query 'Role.Arn' --output text)
echo "Add this as GitHub secret AWS_IAM_ROLE_ARN:"
echo $ROLE_ARN
```

6. Click **Add secret**

---

### **Step 5: Create S3 Bucket for SAM Artifacts**

SAM CLI needs an S3 bucket to store CloudFormation artifacts.

```bash
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
AWS_REGION="ap-south-1"
BUCKET_NAME="aws-sam-cli-managed-default-samclisourcebucket-$ACCOUNT_ID-$AWS_REGION"

# Create bucket
aws s3 mb s3://$BUCKET_NAME --region $AWS_REGION

# Enable versioning
aws s3api put-bucket-versioning \
    --bucket $BUCKET_NAME \
    --versioning-configuration Status=Enabled

# Block public access
aws s3api put-public-access-block \
    --bucket $BUCKET_NAME \
    --public-access-block-configuration "BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true"

echo "✅ SAM artifacts bucket created: $BUCKET_NAME"
```

---

### **Step 6: Verify Setup**

```bash
# Test OIDC provider
aws iam list-open-id-connect-providers

# Test IAM role
aws iam get-role --role-name github-actions-sop-rag-deploy

# Test S3 bucket
aws s3 ls s3://$BUCKET_NAME

echo "✅ All setup verified"
```

---

## 🚀 Trigger Deployment

### **Automatic Deployment**

Pushes to `develop` branch deploy to development:
```bash
git checkout develop
git add .
git commit -m "Update SAM template"
git push origin develop
```

Pushes to `main` branch deploy to production:
```bash
git checkout main
git merge develop
git push origin main
```

### **Manual Deployment**

1. Go to your repository
2. **Actions** → **Deploy SOP RAG Assistant to AWS**
3. Click **Run workflow**
4. Select branch (main or develop)
5. Click **Run workflow**

---

## 📊 Workflow Execution

### **Validation Job**
- ✅ Checks SAM template syntax
- ✅ Validates Python code
- ✅ Verifies requirements.txt

### **Build Job**
- ✅ Runs `sam build --use-container`
- ✅ Caches build artifacts
- ✅ Uploads to GitHub

### **Deploy to Dev (if pushing to develop)**
- ✅ Deploys stack `sop-rag-dev`
- ✅ Outputs development URLs
- ✅ Runs health checks

### **Deploy to Prod (if pushing to main)**
- ✅ Deploys stack `sop-rag-poc`
- ✅ Outputs production URLs
- ✅ Verifies all resources
- ✅ Requires confirmation

---

## 🔍 Monitor Deployment

### **In GitHub**

1. Go to **Actions** tab
2. Click on workflow run
3. See real-time logs

### **In AWS Console**

1. **CloudFormation** → View stack creation progress
2. **Lambda** → Verify functions deployed
3. **DynamoDB** → Check tables created
4. **CloudFront** → Verify distribution enabled

### **Via AWS CLI**

```bash
# Watch CloudFormation events
aws cloudformation describe-stack-events \
    --stack-name sop-rag-poc \
    --region ap-south-1 \
    --query 'StackEvents[0:10]'

# Check Lambda functions
aws lambda list-functions \
    --region ap-south-1 \
    --query 'Functions[?starts_with(FunctionName, `sop-rag`)]'

# Get CloudFront URL
aws cloudformation describe-stacks \
    --stack-name sop-rag-poc \
    --region ap-south-1 \
    --query 'Stacks[0].Outputs'
```

---

## 🆘 Troubleshooting

### **GitHub Actions Fails: "AssumeRole Failed"**

**Problem:** `User: arn:aws:iam::ACCOUNT_ID:sts` is not authorized to perform

**Solution:**
1. Verify trust policy in IAM role
2. Check GitHub org/repo name matches
3. Verify OIDC provider thumbprint:
   ```bash
   curl -s https://token.actions.githubusercontent.com/.well-known/openid-configuration
   ```

### **Deployment Fails: "AccessDenied on S3"**

**Problem:** Permissions policy missing S3 access

**Solution:**
1. Update permissions policy with S3 permissions
2. Run `aws iam put-role-policy` again

### **CloudFormation Fails: "Invalid Request"**

**Problem:** SAM template syntax error

**Solution:**
1. Check workflow logs for error details
2. Run locally: `sam validate`
3. Run locally: `sam build`

### **Deployment Stuck: "Waiting for Changeset"**

**Problem:** Changeset confirmation required

**Solution:**
- For dev: Uses `--no-confirm-changeset`
- For prod: Uses `--confirm-changeset` (wait for email confirmation or add `--no-fail-on-empty-changeset`)

---

## 📝 Workflow File

The workflow file (`.github/workflows/deploy-sop-rag.yml`) includes:

- **Validation:** SAM template + Python syntax
- **Build:** SAM build with container
- **Deploy Dev:** On push to `develop` branch
- **Deploy Prod:** On push to `main` branch
- **Health Checks:** Verifies Lambda + DynamoDB
- **Notifications:** GitHub step summary with outputs
- **Cleanup:** Removes build artifacts

---

## 🔐 Security Best Practices

✅ **No hardcoded credentials** in workflow  
✅ **OIDC authentication** (not long-lived keys)  
✅ **Environment protection rules** (require approval for production)  
✅ **Least privilege IAM** (specific resource ARNs)  
✅ **Audit trail** (all actions in CloudTrail)  
✅ **Automatic token expiry** (1 hour max)  

---

## 🎯 Next Steps

1. ✅ Set up OIDC provider
2. ✅ Create IAM role
3. ✅ Attach permissions
4. ✅ Add GitHub secret
5. ✅ Create S3 bucket
6. ✅ Push to develop branch (triggers dev deployment)
7. ✅ Verify dev stack
8. ✅ Create pull request to main
9. ✅ Merge to main (triggers prod deployment)
10. ✅ Confirm changeset in email
11. ✅ Access CloudFront URL

---

## 📚 Additional Resources

- **GitHub Actions OIDC:** https://docs.github.com/en/actions/deployment/security-hardening-your-deployments/about-security-hardening-with-openid-connect
- **AWS OIDC Provider:** https://docs.aws.amazon.com/IAM/latest/UserGuide/id_roles_providers_create_oidc.html
- **SAM Deployment:** https://docs.aws.amazon.com/serverless-application-model/latest/developerguide/serverless-deploying.html
- **GitHub Secrets:** https://docs.github.com/en/actions/security-guides/encrypted-secrets

---

**Version:** 1.0  
**Last Updated:** November 29, 2026  
**Status:** ✅ Complete
