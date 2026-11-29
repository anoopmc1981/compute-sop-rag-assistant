# SOP RAG Assistant - System Architecture

**Complete technical architecture for the Serverless RAG system on AWS**

---

## 📐 High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        End Users                                │
│                   (Browser / Web Client)                        │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                    CloudFront CDN                               │
│         (Global Distribution, HTTPS, Caching)                  │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                   S3 Static Website                             │
│            (Frontend SPA: HTML/CSS/JavaScript)                 │
│         Hosting: sop-rag-frontend-dev-*/sop-rag-frontend-*     │
└────────────────────────┬────────────────────────────────────────┘
                         │
                 ┌───────┴───────┐
                 │               │
                 ▼               ▼
        ┌──────────────┐  ┌────────────────┐
        │ Cognito      │  │ API Gateway    │
        │ OAuth2 Login │  │ (HTTP API)     │
        └──────────────┘  └────────┬───────┘
                                   │
                    ┌──────────────┼──────────────┐
                    │              │              │
                    ▼              ▼              ▼
            ┌────────────┐  ┌────────────┐  ┌────────────┐
            │ Ingestion  │  │ Query      │  │ Admin      │
            │ Lambda     │  │ Lambda     │  │ Lambda     │
            │ Function   │  │ Function   │  │ Function   │
            └─────┬──────┘  └─────┬──────┘  └────────────┘
                  │               │
         ┌────────┴───────┐       │
         │                │       │
         ▼                ▼       ▼
    ┌──────────┐    ┌──────────────────┐
    │ SQS DLQ  │    │ Bedrock APIs     │
    │ (Errors) │    │ ├─ Titan V2      │
    └──────────┘    │ │  (Embeddings)   │
                    │ └─ Nova Lite      │
         ┌──────────┤   (Generation)    │
         │          └──────────────────┘
         │
         ▼
    ┌──────────────────────────────────────┐
    │     Data & Vector Storage            │
    ├──────────────────────────────────────┤
    │ S3 Bucket: SOP Documents             │
    │ ├─ sop-rag-docs-dev-*                │
    │ └─ sop-rag-docs-* (prod)             │
    │                                      │
    │ S3 Bucket: Vector Index              │
    │ ├─ sop-rag-vectors-dev-*             │
    │ └─ sop-rag-vectors-* (prod)          │
    │   └─ Stores Titan V2 embeddings      │
    │                                      │
    │ DynamoDB: Document Registry          │
    │ ├─ sop-rag-dev-DocumentRegistry      │
    │ └─ sop-rag-poc-DocumentRegistry      │
    │                                      │
    │ DynamoDB: Feedback Table             │
    │ ├─ sop-rag-dev-FeedbackTable         │
    │ └─ sop-rag-poc-FeedbackTable         │
    └──────────────────────────────────────┘
         │
         ▼
    ┌──────────────────┐
    │ KMS Encryption   │
    │ (At-Rest Enc.)   │
    └──────────────────┘
```

---

## 🔄 Data Flow

### **1. Document Ingestion Flow**

```
User Uploads PDF to S3
  ↓
S3 Trigger Event
  ↓
IngestionFunction (Lambda)
  ├─ Extract text from PDF
  ├─ Chunk into ~300-token segments
  ├─ Generate embeddings (Titan V2)
  │   └─ 1024-dimensional vectors
  ├─ Store chunks in DynamoDB
  ├─ Store vectors in S3 vector index
  ├─ Update DocumentRegistry (metadata)
  └─ Error? → Send to SQS DLQ
  
Vectors ready for search ✅
```

### **2. Query/Q&A Flow**

```
User Asks Question (Chat Interface)
  ↓
Frontend sends query to Query Lambda (via API Gateway)
  ↓
QueryFunction (Lambda)
  ├─ Embed question (Titan V2)
  │   └─ Generate 1024-dim vector
  ├─ Search S3 vector index
  │   └─ Cosine similarity search (TopK=5)
  ├─ Retrieve relevant chunks from DynamoDB
  ├─ Filter by relevance threshold (0.5)
  ├─ Generate answer (Nova Lite)
  │   ├─ Input: Question + Top chunks
  │   └─ Output: Answer + citations
  ├─ Store interaction (feedback table)
  └─ Return response with citations
  
Answer delivered with sources ✅
```

### **3. Feedback Flow**

```
User provides feedback (Thumbs up/down)
  ↓
Frontend sends to Feedback Lambda (via API Gateway)
  ↓
FeedbackFunction (Lambda)
  ├─ Store feedback record
  ├─ Link to query interaction
  ├─ Track useful vs not useful
  └─ Optional: User notes/comments
  
Feedback stored for analysis ✅
```

---

## 🏗️ Component Details

### **Frontend (S3 Static Hosting)**

**What:** Single-page application (SPA) with vanilla JavaScript
**Where:** `frontend/index.html` + `frontend/css/` + `frontend/js/`
**Hosted in:** S3 bucket (sop-rag-frontend-dev-* / sop-rag-frontend-*)
**Served via:** CloudFront CDN with HTTPS

**Features:**
- Cognito OAuth2 authentication
- Chat interface for questions
- Real-time response streaming (future)
- Citation display with document links
- Feedback collection (thumbs up/down)
- Responsive design (desktop & mobile)

---

### **API Gateway (HTTP API)**

**What:** RESTful API endpoints
**Type:** HTTP API (not REST API, for cost efficiency)
**Endpoints:**
- `POST /ask` - Ask a question
- `POST /feedback` - Submit feedback
- `GET /documents` - List uploaded documents
- `POST /documents` - Upload new document
- `DELETE /documents/{id}` - Delete document

**Authentication:** Cognito User Pool JWT tokens
**CORS:** Enabled for CloudFront domain

---

### **Lambda Functions (Compute)**

#### **1. IngestionFunction**
- **Trigger:** S3 object upload to `sops/` prefix
- **Runtime:** Python 3.12, x86_64
- **Memory:** 512 MB
- **Timeout:** 60 seconds
- **Process:**
  1. Download PDF from S3
  2. Extract text (using pypdf or similar)
  3. Chunk text (recursive splitter, 300 tokens, 20% overlap)
  4. Generate embeddings (Bedrock Titan V2)
  5. Store in DynamoDB
  6. Store vectors in S3 index
  7. Update metadata

#### **2. QueryFunction**
- **Trigger:** API Gateway POST /ask
- **Runtime:** Python 3.12, x86_64
- **Memory:** 512 MB
- **Timeout:** 60 seconds
- **Process:**
  1. Receive question from frontend
  2. Generate embedding (Titan V2)
  3. Search vector index (cosine similarity)
  4. Retrieve top-K chunks (K=5)
  5. Filter by threshold (0.5)
  6. Generate answer (Nova Lite)
  7. Format with citations
  8. Return to frontend

#### **3. AdminFunction**
- **Trigger:** API Gateway endpoints
- **Runtime:** Python 3.12, x86_64
- **Memory:** 512 MB
- **Timeout:** 60 seconds
- **Endpoints:**
  - GET `/documents` - List all documents
  - POST `/documents` - Upload new document
  - DELETE `/documents/{id}` - Delete document
  - GET `/documents/{id}/status` - Ingestion status

#### **4. FeedbackFunction**
- **Trigger:** API Gateway POST /feedback
- **Runtime:** Python 3.12, x86_64
- **Memory:** 512 MB
- **Timeout:** 30 seconds
- **Process:**
  1. Receive feedback from frontend
  2. Store in DynamoDB
  3. Link to query ID
  4. Track useful/not useful
  5. Optional: Store user notes

---

### **Bedrock Models**

#### **1. Titan Embeddings V2**
- **Model ID:** `amazon.titan-embed-text-v2:0`
- **Purpose:** Convert text to vectors
- **Input:** Text (up to 8K tokens)
- **Output:** 1024-dimensional vector
- **Used for:**
  - Document chunks → vectors (ingestion)
  - User questions → vectors (query)
- **Region:** ap-south-1 (Mumbai)

#### **2. Nova Lite**
- **Model ID:** `us.amazon.nova-lite-v1:0`
- **Purpose:** Generate answers
- **Input:** System prompt + question + context
- **Output:** Natural language answer with citations
- **Used for:** Generate responses in query function
- **Region:** ap-south-1 (via APAC inference profile)

---

### **Storage Services**

#### **S3: SOP Documents Bucket**
- **Purpose:** Store original PDF files
- **Encryption:** KMS (at rest)
- **Versioning:** Enabled
- **Lifecycle:** Keep all versions (or archive old)
- **Bucket names:**
  - Dev: `sop-rag-docs-dev-{account-id}-ap-south-1`
  - Prod: `sop-rag-docs-{account-id}-ap-south-1`
- **Folder structure:**
  ```
  s3://sop-rag-docs-*/
  ├─ sops/
  │  ├─ troubleshooting-guide.pdf
  │  ├─ windows-admin-guide.pdf
  │  └─ ... (20+ more)
  └─ metadata/
     └─ index.json
  ```

#### **S3: Vector Index Bucket**
- **Purpose:** Store embeddings as vectors
- **Encryption:** KMS (at rest)
- **Versioning:** Disabled (vectors are immutable)
- **Bucket names:**
  - Dev: `sop-rag-vectors-dev-{account-id}-ap-south-1`
  - Prod: `sop-rag-vectors-{account-id}-ap-south-1`
- **Folder structure:**
  ```
  s3://sop-rag-vectors-*/
  ├─ embeddings/
  │  ├─ 2024-11-19/
  │  │  ├─ troubleshooting-guide.json
  │  │  │  └─ [1024-dim vectors for each chunk]
  │  │  ├─ windows-admin-guide.json
  │  │  └─ ... (more)
  │  └─ 2024-11-20/
  │     └─ ... (new uploads)
  └─ index.json  # Vector search index
  ```

#### **S3: Frontend Website Bucket**
- **Purpose:** Serve static SPA
- **Encryption:** KMS (at rest)
- **Versioning:** Enabled
- **Bucket names:**
  - Dev: `sop-rag-frontend-dev-{account-id}-ap-south-1`
  - Prod: `sop-rag-frontend-{account-id}-ap-south-1`
- **Contents:**
  ```
  s3://sop-rag-frontend-*/
  ├─ index.html
  ├─ css/
  │  └─ style.css
  ├─ js/
  │  ├─ auth.js (Cognito login)
  │  ├─ app.js (Chat interface)
  │  └─ api.js (API calls)
  └─ ... (assets)
  ```

#### **DynamoDB: Document Registry Table**
- **Purpose:** Track uploaded documents and metadata
- **Partition Key:** `DocumentID` (UUID)
- **Sort Key:** `UploadedAt` (timestamp)
- **Attributes:**
  ```json
  {
    "DocumentID": "uuid",
    "DocumentName": "troubleshooting-guide.pdf",
    "UploadedAt": "2024-11-19T10:30:00Z",
    "UploadedBy": "user@example.com",
    "FileSize": 2048576,
    "PageCount": 42,
    "ChunkCount": 234,
    "EmbeddingStatus": "COMPLETED|IN_PROGRESS|FAILED",
    "VectorsBucket": "s3://sop-rag-vectors-*/embeddings/...",
    "TTL": 1735689600 (optional expiration)
  }
  ```
- **Billing:** On-demand capacity

#### **DynamoDB: Feedback Table**
- **Purpose:** Store user feedback
- **Partition Key:** `FeedbackID` (UUID)
- **Sort Key:** `Timestamp` (timestamp)
- **Attributes:**
  ```json
  {
    "FeedbackID": "uuid",
    "QueryID": "uuid-of-query",
    "Useful": true|false,
    "Rating": 1-5,
    "UserNotes": "Could be more accurate",
    "Timestamp": "2024-11-19T10:35:00Z",
    "UserID": "user@example.com",
    "Question": "How to restart print spooler?",
    "Answer": "To restart...",
    "Sources": ["doc1.pdf", "doc2.pdf"]
  }
  ```
- **Billing:** On-demand capacity
- **TTL:** 90 days (optional)

---

### **Cognito User Pool**

**Purpose:** User authentication and authorization
**Features:**
- Email/password authentication
- Multi-factor authentication (optional)
- User groups (admin, users)
- OAuth2 integration with app

**Configuration:**
- Pool name: `sop-rag-users`
- Minimum password: 8 chars, mixed case, numbers
- MFA: Optional (can be enforced)
- User deletion: Soft delete (30-day recovery window)

**Client:**
- Type: Web application
- Domain: sop-rag-{environment}
- Callback URLs: `https://{cloudfront-domain}/callback`
- Logout URLs: `https://{cloudfront-domain}/logout`
- Allowed scopes: openid, email, profile

---

### **CloudFront Distribution**

**Purpose:** Global CDN with HTTPS
**Origin:** S3 frontend bucket
**Features:**
- HTTPS only (TLS 1.2+)
- Caching: index.html (1 min), assets (1 day)
- Compression: gzip enabled
- Security: AWS WAF optional
- DDoS: AWS Shield Standard (included)

**Domain:**
- Dev: `d1234567890.cloudfront.net`
- Prod: Custom domain (optional)

---

### **KMS Master Key**

**Purpose:** Encryption for data at rest
**Usage:**
- S3 bucket encryption (default key)
- DynamoDB encryption (optional)
- Secrets in Parameter Store

**Key Policy:** 
- Root account access
- Lambda execution role access
- Rotation: Enabled (annual)

---

### **SQS Dead Letter Queue (DLQ)**

**Purpose:** Capture failed ingestion jobs
**Queue Name:** `sop-rag-{env}-ingestion-dlq`
**Message Retention:** 14 days
**Max Receives:** 3

**When Messages Appear:**
- PDF extraction fails
- Embedding generation fails
- S3 write fails
- Unexpected errors in Lambda

**Monitoring:**
```powershell
aws sqs get-queue-attributes \
  --queue-url <dlq-url> \
  --attribute-names All
```

---

### **CloudWatch Logging**

**Log Groups:**
- `/aws/lambda/sop-rag-dev-IngestionFunction`
- `/aws/lambda/sop-rag-dev-QueryFunction`
- `/aws/lambda/sop-rag-dev-AdminFunction`
- `/aws/lambda/sop-rag-dev-FeedbackFunction`
- `/aws/lambda/sop-rag-poc-IngestionFunction` (prod)
- ... (more for prod)

**Log Retention:**
- Dev: 7 days
- Prod: 30 days

**Metrics:**
- Lambda duration, errors, throttles
- API Gateway latency, errors
- DynamoDB consumed capacity
- S3 request count

---

## 🔐 Security Architecture

### **Network Security**
- ✅ CloudFront HTTPS only (TLS 1.2+)
- ✅ API Gateway authorization (Cognito JWT)
- ✅ No public S3 access (block all)
- ✅ VPC optional (Lambdas can be in VPC if needed)

### **Data Security**
- ✅ KMS encryption at rest (S3, DynamoDB)
- ✅ Encryption in transit (HTTPS)
- ✅ S3 bucket policies restrict access
- ✅ DynamoDB encryption enabled

### **Access Control**
- ✅ IAM roles: Least privilege
- ✅ Lambda roles scoped to resources
- ✅ Cognito OAuth2 for user authentication
- ✅ API Gateway authorization checks

### **Audit & Monitoring**
- ✅ CloudWatch Logs for all functions
- ✅ CloudTrail for API calls (optional)
- ✅ X-Ray tracing (optional)
- ✅ DLQ for failed jobs

---

## 📊 Scaling Characteristics

### **Ingestion Pipeline**
- **Concurrency:** Default 1000 concurrent executions
- **Cold start:** ~2-3 seconds (Python)
- **Warm start:** <100ms
- **Scaling:** Auto-scales on S3 events
- **Bottleneck:** Bedrock API rate limits (can request increase)

### **Query Pipeline**
- **Concurrency:** Default 1000 concurrent executions
- **Response time:** 2-5 seconds (typical)
- **Scaling:** Auto-scales on API Gateway requests
- **Bottleneck:** Bedrock API rate limits (can request increase)

### **Storage**
- **S3:** Unlimited objects/data
- **DynamoDB:** On-demand (auto-scales)
- **CloudFront:** Edge locations worldwide

---

## 🔄 Deployment Architecture

### **Infrastructure as Code**

**Template:** `template.yaml` (SAM/CloudFormation)
**Parameters:**
- Environment: dev, poc, prod
- AWS Region: ap-south-1 (default)
- Bucket names (auto-generated if not specified)
- Model IDs (Bedrock)
- Log retention (days)

**Stacks:**
- Dev: `sop-rag-dev` (develop branch)
- Prod: `sop-rag-poc` (main branch)

### **CI/CD Pipeline**

**GitHub Actions Workflow:** `.github/workflows/deploy-sop-rag.yml`

```
Push to GitHub (develop or main)
  ↓
Validate (SAM template syntax check)
  ↓
Build (Lambda functions → Docker)
  ↓
Deploy-Dev OR Deploy-Prod
  ├─ Assume IAM role (AWS OIDC)
  ├─ Deploy CloudFormation stack
  ├─ Wait for completion
  └─ Output CloudFront URL
```

---

## 📈 Performance Characteristics

### **Typical Response Times**

| Operation | Time | Notes |
|-----------|------|-------|
| **Question embed** | 500ms | Bedrock Titan V2 |
| **Vector search** | 100ms | S3 lookup + cosine similarity |
| **Retrieve chunks** | 100ms | DynamoDB query |
| **Generate answer** | 2-3s | Bedrock Nova Lite |
| **Total latency** | 3-4s | End-to-end |

### **Throughput**

| Metric | Capacity | Notes |
|--------|----------|-------|
| **QPS** | 100+ | API Gateway concurrency |
| **Ingestion** | 10/min | PDF uploads |
| **Storage** | Unlimited | S3 + DynamoDB |

---

## 🛠️ Operational Considerations

### **Monitoring**

```powershell
# Check Lambda errors
aws logs tail /aws/lambda/sop-rag-dev-QueryFunction --follow

# Monitor DynamoDB
aws cloudwatch get-metric-statistics \
  --metric-name ConsumedWriteCapacityUnits \
  --namespace AWS/DynamoDB

# Check S3 bucket size
aws s3 ls s3://sop-rag-docs-dev-* --recursive --summarize
```

### **Maintenance**

- **Weekly:** Review CloudWatch logs for errors
- **Monthly:** Check DynamoDB capacity and costs
- **Quarterly:** Update Bedrock model versions
- **Annually:** Review KMS key rotation

### **Troubleshooting**

| Issue | Check |
|-------|-------|
| Slow queries | CloudWatch Logs for Bedrock latency |
| Failed ingestion | SQS DLQ for error messages |
| Auth errors | Cognito user pool settings |
| High costs | CloudWatch Logs, DynamoDB metrics |

---

## 📋 Summary Table

| Component | Technology | Purpose | Scaling |
|-----------|-----------|---------|---------|
| **Frontend** | S3 + CloudFront | Static SPA hosting | CDN edge caching |
| **Auth** | Cognito | User authentication | Unlimited users |
| **API** | API Gateway HTTP API | REST endpoints | Auto-scales to 1000 TPS |
| **Compute** | Lambda (x86_64) | Function execution | Auto-scales 0-1000 concurrent |
| **Embeddings** | Bedrock Titan V2 | Vector generation | Rate-limited (can increase) |
| **Generation** | Bedrock Nova Lite | Answer generation | Rate-limited (can increase) |
| **Vector Store** | S3 | Embedding storage | Unlimited |
| **Registry** | DynamoDB | Document metadata | Auto-scales on-demand |
| **Feedback** | DynamoDB | User feedback | Auto-scales on-demand |
| **Encryption** | KMS | Key management | Unlimited |
| **Logging** | CloudWatch | Monitoring | Unlimited retention (cost-based) |
| **DLQ** | SQS | Error tracking | Unlimited messages |

---

**Last Updated:** November 19, 2026
**Status:** Production Ready ✅
