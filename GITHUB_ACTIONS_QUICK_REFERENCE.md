# GitHub Actions - Quick Reference

**Fast setup and deployment guide (10 minutes)**

---

## 🏃 Quick Setup (10 Minutes)

### Step 1: Create OIDC Provider (2 min)

```bash
aws iam create-open-id-connect-provider \
    --url "https://token.actions.githubusercontent.com" \
    --client-id-list "sts.amazonaws.com" \
    --thumbprint-list "6938fd4d98bab03faadb97b34396831e3780aea1" \
    --region ap-south-1
```

### Step 2: Create IAM Role (3 min)

```bash
# Get account ID
ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
GITHUB_ORG="YOUR_GITHUB_ORG"  # Replace with your GitHub org

# Create trust policy
cat > trust.json << EOF
{
  "Version": "2012-10-17",
  "Statement": [{
    "Effect": "Allow",
    "Principal": {
      "Federated": "arn:aws:iam::$ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com"
    },
    "Action": "sts:AssumeRoleWithWebIdentity",
    "Condition": {
      "StringEquals": {
        "token.actions.githubusercontent.com:aud": "sts.amazonaws.com"
      },
      "StringLike": {
        "token.actions.githubusercontent.com:sub": "repo:$GITHUB_ORG/compute-sop-rag-assistant:*"
      }
    }
  }]
}
EOF

# Create role
aws iam create-role \
    --role-name github-actions-sop-rag-deploy \
    --assume-role-policy-document file://trust.json
```

### Step 3: Attach Permissions (3 min)

See `GITHUB_ACTIONS_SETUP.md` for full permissions policy, or use simplified:

```bash
# Attach AWS managed policies (simpler but less secure)
aws iam attach-role-policy \
    --role-name github-actions-sop-rag-deploy \
    --policy-arn arn:aws:iam::aws:policy/AdministratorAccess
```

**⚠️ Note:** For production, use the detailed policy from `GITHUB_ACTIONS_SETUP.md`

### Step 4: Add GitHub Secret (2 min)

```bash
# Get role ARN
ROLE_ARN=$(aws iam get-role --role-name github-actions-sop-rag-deploy --query 'Role.Arn' --output text)
echo "Copy this to GitHub secret AWS_IAM_ROLE_ARN:"
echo $ROLE_ARN
```

1. Go to GitHub repo → **Settings** → **Secrets and variables** → **Actions**
2. Click **New repository secret**
3. **Name:** `AWS_IAM_ROLE_ARN`
4. **Value:** (paste the role ARN from above)
5. Click **Add secret**

---

## 🚀 Deploy to AWS

### **Option 1: Automatic (Recommended)**

```bash
# Development deployment (automatic on push to develop)
git checkout develop
git add .
git commit -m "Update SAM template"
git push origin develop

# Production deployment (automatic on push to main)
git checkout main
git merge develop
git push origin main
```

### **Option 2: Manual Trigger**

1. Go to GitHub repo → **Actions**
2. Select **Deploy SOP RAG Assistant to AWS**
3. Click **Run workflow**
4. Select branch (main or develop)
5. Click **Run workflow**

---

## 📊 Deployment Timeline

| Stage | Duration | What It Does |
|-------|----------|------------|
| **Validation** | 1-2 min | Checks SAM syntax + Python code |
| **Build** | 3-5 min | Builds Lambda functions |
| **Deploy Dev/Prod** | 5-10 min | Creates CloudFormation stack |
| **Health Check** | 1-2 min | Verifies Lambda + DynamoDB |
| **Total** | 10-20 min | Full deployment complete |

---

## 🔍 Monitor Deployment

### In GitHub

1. Go to **Actions** tab
2. Click on running workflow
3. See real-time logs

### In AWS Console

```bash
# Get CloudFormation stack outputs
aws cloudformation describe-stacks \
    --stack-name sop-rag-poc \
    --region ap-south-1 \
    --query 'Stacks[0].Outputs' \
    --output table

# Get CloudFront URL
aws cloudformation describe-stacks \
    --stack-name sop-rag-poc \
    --region ap-south-1 \
    --query 'Stacks[0].Outputs[?OutputKey==`CloudFrontURL`].OutputValue' \
    --output text
```

---

## ✅ Post-Deployment

After deployment succeeds:

```bash
# 1. Get the CloudFront URL
CLOUDFRONT_URL=$(aws cloudformation describe-stacks \
    --stack-name sop-rag-poc \
    --region ap-south-1 \
    --query 'Stacks[0].Outputs[?OutputKey==`CloudFrontURL`].OutputValue' \
    --output text)

echo "🌐 Web UI: $CLOUDFRONT_URL"

# 2. Get Cognito pool ID
COGNITO_POOL=$(aws cloudformation describe-stacks \
    --stack-name sop-rag-poc \
    --region ap-south-1 \
    --query 'Stacks[0].Outputs[?OutputKey==`CognitoUserPoolId`].OutputValue' \
    --output text)

echo "🔐 Cognito Pool: $COGNITO_POOL"

# 3. Create admin user
aws cognito-idp admin-create-user \
    --user-pool-id $COGNITO_POOL \
    --username admin@company.com \
    --temporary-password "TempPass123!" \
    --message-action SUPPRESS

# 4. Set permanent password
aws cognito-idp admin-set-user-password \
    --user-pool-id $COGNITO_POOL \
    --username admin@company.com \
    --password "SecurePass123!" \
    --permanent

# 5. Add to admin group
aws cognito-idp admin-add-user-to-group \
    --user-pool-id $COGNITO_POOL \
    --username admin@company.com \
    --group-name Admins

echo "✅ Admin user created: admin@company.com"
```

---

## 🆘 Quick Troubleshooting

| Issue | Fix |
|-------|-----|
| **"AssumeRole Failed"** | Check GitHub secret has correct role ARN |
| **"AccessDenied"** | Check IAM permissions policy is attached |
| **"ValidationError"** | Run locally: `sam validate && sam build` |
| **"Timeout"** | Increase AWS CloudFormation timeout in workflow |
| **"Changeset Stuck"** | Approve changeset in AWS CloudFormation console |

---

## 🔄 Redeploy / Update

### Update SAM Template

```bash
# Edit template.yaml locally
nano template.yaml

# Commit and push
git add template.yaml
git commit -m "Update SAM: add new Lambda"
git push origin develop  # Test in dev first
```

### Update Lambda Code

```bash
# Edit Lambda function
nano src/lambda/query/app.py

# Commit and push
git add src/lambda/query/app.py
git commit -m "Fix: improve query function"
git push origin develop
```

### Update Frontend

```bash
# Edit frontend
nano frontend/index.html

# Commit and push
git add frontend/index.html
git commit -m "UI: improve dashboard"
git push origin develop
```

---

## 🔐 GitHub Secret Required

**Name:** `AWS_IAM_ROLE_ARN`  
**Value:** `arn:aws:iam::123456789:role/github-actions-sop-rag-deploy`  
**Where:** GitHub repo → Settings → Secrets → Actions

---

## 📋 Deployment Branches

| Branch | Environment | Stack Name | Trigger |
|--------|-------------|-----------|---------|
| `develop` | Development | `sop-rag-dev` | Auto on push |
| `main` | Production | `sop-rag-poc` | Auto on push + approval |

---

## 🎯 Complete Flow

```
1. Edit code locally
   ↓
2. Push to 'develop' branch
   ↓
3. GitHub Actions validates + builds
   ↓
4. Deploys to development (sop-rag-dev)
   ↓
5. Test in development
   ↓
6. Create PR to 'main'
   ↓
7. Code review + approve
   ↓
8. Merge to main
   ↓
9. GitHub Actions builds
   ↓
10. Deploys to production (sop-rag-poc)
   ↓
11. Confirm changeset (AWS email)
   ↓
12. Stack deployed to production
   ↓
13. Access CloudFront URL
```

---

## 📞 Support

**Setup Help:** See `GITHUB_ACTIONS_SETUP.md`  
**Troubleshooting:** See `TROUBLESHOOTING.md`  
**Workflow Details:** See `.github/workflows/deploy-sop-rag.yml`

---

**Ready to deploy?** Run the Quick Setup commands above and push to `develop`!

🚀 Your first deployment will start automatically.
