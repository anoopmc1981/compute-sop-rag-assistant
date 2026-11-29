# Business Requirements Document (BRD)

**Project:** Serverless RAG Knowledge Assistant for IT Operations SOPs (AD, Windows, Linux, VMware) **Document ID:** BRD-RAG-001 | **Version:** 1.0 (Draft) | **Date:** 29 November 2026 **Prepared by:** IT Infrastructure / DevOps | **Status:** For review and approval

## 1. Document Control

| Item | Detail |
| --- | --- |
| Project sponsor | IT Operations Head |
| Business owner | Infrastructure Operations Lead |
| Technical owner | DevOps / Cloud Engineer |
| Reviewers | Security, Network, Service Desk Lead |
| Target environment | AWS, primary region ap-south-1 (Mumbai) |
| Project type | Proof of concept (PoC), extensible to production |

| Version | Date | Description |
| --- | --- | --- |
| 0.1 | 29 Nov 2026 | Initial draft |
| 1.0 | 29 Nov 2026 | Issued for review |

## 2. Executive Summary

IT support teams lose time searching scattered SOP documents when handling incidents such as Active Directory replication failures, Windows server issues, Linux service failures and VMware host problems. This project delivers a low-cost, fully serverless Retrieval-Augmented Generation (RAG) assistant on AWS. Engineers will ask troubleshooting questions in natural language through a web interface and receive grounded answers with citations to the source SOP PDF and section.

The solution uses Amazon Bedrock for embeddings and text generation, Amazon S3 Vectors as the vector database, AWS Lambda and Amazon API Gateway for the application layer, Amazon S3 and Amazon CloudFront for the web front end and document storage, and Amazon Cognito for authentication. Cost-effective models are chosen deliberately: Amazon Titan Text Embeddings V2 for embeddings and Amazon Nova Lite (with Nova Micro as the lowest-cost fallback) for answer generation. The initial knowledge base consists of 20 troubleshooting SOP PDFs, which also serve as the test corpus for evaluating RAG quality.

## 3. Business Objectives

| ID | Objective | Measure |
| --- | --- | --- |
| BO-1 | Reduce time to find the correct troubleshooting procedure | Median time to answer under 30 seconds versus manual search |
| BO-2 | Improve first-time-fix rate for Tier-1 and Tier-2 engineers | Engineer-rated answer usefulness of 80% or higher |
| BO-3 | Provide trustworthy answers that cite the source SOP | 95% of answers carry at least one valid citation |
| BO-4 | Keep operating cost minimal for a PoC | Monthly run cost under USD 15 at PoC volumes (excluding optional WAF) |
| BO-5 | Create a reusable pattern for other knowledge domains | Corpus can be extended by uploading files with no code change |

## 4. Scope

### 4.1 In scope

- Ingestion of PDF SOP documents from an S3 bucket (upload through console, CLI or a secured upload API).
- Text extraction, chunking, embedding and storage of vectors with metadata in Amazon S3 Vectors.
- Natural-language question answering with source citations through a web chat interface.
- Metadata filtering by category (Active Directory, Windows, Linux, VMware), platform and risk level.
- Web UI hosted on S3 and delivered through CloudFront; REST API through API Gateway and Lambda.
- User authentication, logging, monitoring, cost controls and infrastructure as code.
- An evaluation set of test questions and expected answers based on the 20 SOPs.

### 4.2 Out of scope (this phase)

- Automated execution of commands or remediation on servers.
- Integration with ITSM tools (ServiceNow, Jira), Teams or WhatsApp (candidate for Phase 2).
- OCR for scanned PDFs and handling of images or diagrams inside documents.
- Multi-language support beyond English.
- Fine-tuning or training of any model.

## 5. Stakeholders and Users

| Role | Interest | Use of system |
| --- | --- | --- |
| Tier-1 / Tier-2 support engineers | Fast, accurate procedures | Ask questions, view citations |
| Senior engineers / SMEs | Content quality | Upload and update SOPs, review feedback |
| IT Operations Head | Cost and productivity | Dashboards and reports |
| Security / Compliance | Access control, data protection | Review audit logs and IAM |
| DevOps administrator | Reliability and cost | Deploy, monitor, maintain |

## 6. Business Requirements

| ID | Requirement | Priority |
| --- | --- | --- |
| BR-01 | The system shall answer troubleshooting questions using only the approved SOP content. | Must |
| BR-02 | Every answer shall show the SOP ID, title and section used as its source. | Must |
| BR-03 | The system shall state clearly when no relevant SOP is found instead of guessing. | Must |
| BR-04 | New or updated SOPs shall become searchable within 10 minutes of upload. | Must |
| BR-05 | Only authenticated users shall access the assistant. | Must |
| BR-06 | Run cost shall stay within the PoC budget through pay-per-use services. | Must |
| BR-07 | Users shall be able to give thumbs up or down feedback on each answer. | Should |
| BR-08 | Administrators shall be able to remove a document and its vectors. | Should |
| BR-09 | The solution shall be deployable repeatably through infrastructure as code. | Should |

## 7. Functional Requirements

### 7.1 Document ingestion

| ID | Requirement |
| --- | --- |
| FR-01 | A PDF uploaded to the documents bucket (prefix `sops/`) shall trigger the ingestion Lambda through an S3 event notification. |
| FR-02 | The pipeline shall extract text page by page and preserve the section headings (Purpose, Scope, Prerequisites, Procedure, Verification, Rollback, Escalation). |
| FR-03 | Text shall be chunked by section, with a target of 300 to 500 tokens and about 10% overlap; a procedure step and its command shall not be split. |
| FR-04 | Each chunk shall be embedded using Amazon Titan Text Embeddings V2 through the Bedrock InvokeModel API. |
| FR-05 | Vectors shall be stored with the PutVectors API of S3 Vectors in batches, using a deterministic key (`<doc_id>#<chunk_no>`) so re-uploads overwrite the old chunks. |
| FR-06 | Metadata stored per vector: `doc_id`, `title`, `category`, `platform`, `risk`, `section`, `page`, `source_key`, plus the chunk text as non-filterable metadata. |
| FR-07 | Failed documents shall be sent to a dead-letter queue and raise a CloudWatch alarm. |
| FR-08 | Deleting a document shall remove its vectors (DeleteVectors) through an admin function. |

### 7.2 Question answering

| ID | Requirement |
| --- | --- |
| FR-09 | The user submits a question and optional filters (category, platform) through the web UI. |
| FR-10 | The query Lambda shall embed the question with the same Titan V2 model and dimensions used in ingestion. |
| FR-11 | The Lambda shall call QueryVectors on the S3 Vectors index (top-k of 5 to 8, cosine distance) with the optional metadata filter. |
| FR-12 | Retrieved chunks shall be assembled into a prompt with strict grounding instructions and sent to Amazon Nova Lite through the Bedrock Converse API. |
| FR-13 | The response shall contain the answer, the list of cited SOPs with section and page, and a confidence indicator based on retrieval distance. |
| FR-14 | If the best retrieval score is below a configurable threshold, the system shall respond that no relevant SOP was found and suggest escalation. |
| FR-15 | Commands shown in answers shall be reproduced exactly as they appear in the SOP and displayed in a code block. |
| FR-16 | Conversation context (last 3 turns) shall be supported through the session ID sent by the UI. |

### 7.3 User interface and administration

| ID | Requirement |
| --- | --- |
| FR-17 | A responsive single-page web application with chat view, filter controls, citation panel and feedback buttons. |
| FR-18 | Sign-in through the Amazon Cognito hosted UI; the session token is sent to API Gateway. |
| FR-19 | An admin page lists indexed documents, ingestion status and chunk counts, and allows delete or re-index. |
| FR-20 | Feedback and query metadata (not full question text, unless enabled) are stored in DynamoDB for quality analysis. |

## 8. Non-Functional Requirements

| Category | Requirement |
| --- | --- |
| Performance | End-to-end answer latency (non-streaming) of 6 seconds or less at the 90th percentile; vector query under 1 second. |
| Scalability | Support 20 documents initially and up to 10,000 chunks per index with no redesign; S3 Vectors scales well beyond this. |
| Availability | Regional managed services with no servers to patch; 99.5% target for the PoC. |
| Security | Least-privilege IAM, KMS encryption at rest, TLS 1.2+ in transit, private S3 buckets with CloudFront Origin Access Control, Cognito authentication, optional AWS WAF. |
| Privacy | SOP content is internal; no customer data is stored. Bedrock does not use inputs to train base models. |
| Observability | CloudWatch logs, metrics and alarms; AWS X-Ray tracing for Lambda; CloudTrail enabled. |
| Maintainability | Infrastructure defined in AWS SAM, CDK or Terraform; separate dev and prod stacks. |
| Cost control | AWS Budgets alert at 80% of the monthly budget; API Gateway throttling; Lambda reserved concurrency limits; log retention of 30 days. |
| Compliance | Resources tagged (Project, Owner, Environment, CostCenter); audit logs retained as per company policy. |

## 9. Proposed Solution Architecture

### 9.1 Component summary

| Layer | AWS service | Role |
| --- | --- | --- |
| Content delivery | Amazon CloudFront | Single entry point and HTTPS endpoint; serves the web UI from S3 and forwards `/api/*` to API Gateway. |
| Web hosting | Amazon S3 (private) | Hosts the static front end; accessed only by CloudFront through Origin Access Control. |
| Authentication | Amazon Cognito user pool | User sign-in and JWT tokens. |
| API layer | Amazon API Gateway (HTTP API) | Routes `/api/ask`, `/api/feedback`, `/api/docs`, `/api/upload-url`; JWT authorizer, throttling. |
| Compute | AWS Lambda (Python 3.12, arm64) | Query function, ingestion function, admin function. |
| Embeddings | Amazon Bedrock, Titan Text Embeddings V2 | Converts chunks and questions into vectors (512 or 1024 dimensions). |
| Generation | Amazon Bedrock, Amazon Nova Lite (fallback Nova Micro) | Produces grounded answers through the Converse API. |
| Vector database | Amazon S3 Vectors | Vector bucket and index; PutVectors, QueryVectors, DeleteVectors through the AWS API. |
| Document store | Amazon S3 | Source PDFs with versioning and SSE-KMS. |
| Metadata and feedback | Amazon DynamoDB (on-demand) | Document registry, sessions, feedback. |
| Async handling | Amazon SQS (DLQ) and S3 events | Ingestion retries and failure capture. |
| Security and ops | IAM, KMS, CloudWatch, X-Ray, CloudTrail, AWS Budgets, optional AWS WAF | Protection, monitoring and cost control. |

### 9.2 Ingestion flow

1. An administrator uploads a PDF to the documents bucket, directly or with a pre-signed URL from `/api/upload-url`.
2. S3 emits an ObjectCreated event that invokes the ingestion Lambda.
3. Lambda downloads the PDF, extracts text (pypdf in a Lambda layer), detects the section headings and the metadata block, and chunks the content.
4. For each chunk, Lambda calls Bedrock Titan Text Embeddings V2.
5. Lambda writes the vectors and metadata to the S3 Vectors index using PutVectors, then updates the document registry in DynamoDB.
6. Failures are retried and finally placed in the DLQ, which triggers an alarm.

### 9.3 Query flow

1. The user signs in through Cognito and asks a question in the web UI delivered by CloudFront.
2. CloudFront forwards `/api/ask` to API Gateway, which validates the JWT and invokes the query Lambda.
3. Lambda embeds the question with Titan V2 and calls QueryVectors with the top-k and optional metadata filter.
4. Lambda applies the relevance threshold, builds the grounded prompt and calls Nova Lite through the Converse API.
5. Lambda returns the answer with citations; the UI displays it and records feedback if provided.

### 9.4 Design notes

- **Region:** ap-south-1 (Mumbai) is the primary region because S3 Vectors is available there and latency is lowest for the India-based team. Titan Text Embeddings V2 and Nova model availability in the region, or through an APAC cross-region inference profile, must be confirmed at build time. CloudFront has no region; if a custom domain is used, the ACM certificate must be created in us-east-1.
- **Embedding consistency:** the same model and dimension must be used for ingestion and query. Changing either requires a new index and full re-ingestion.
- **Managed alternative:** Amazon Bedrock Knowledge Bases supports S3 Vectors as a store and could replace the custom ingestion Lambda. The custom pipeline is selected here for finer control of section-aware chunking, metadata and cost, and to meet the requirement to use the AWS APIs directly.
- **Streaming (optional):** token streaming can be added later with a Lambda Function URL in response-stream mode behind CloudFront.
- **Guardrails (optional):** Amazon Bedrock Guardrails can be attached to the Converse call for prompt-injection and sensitive-content filtering.

## 10. Model Selection

| Purpose | Selected model | Reason | Alternatives |
| --- | --- | --- | --- |
| Embeddings | Amazon Titan Text Embeddings V2 | Very low cost per token, flexible output size (256, 512 or 1024), 8K token input, good English retrieval quality. | Cohere Embed English v3 (higher cost) |
| Answer generation (default) | Amazon Nova Lite | Low cost per token, fast, adequate for grounded summarisation of technical procedures. | Nova Micro (cheapest, text only), Claude Haiku class models (higher quality at higher cost) |
| Answer generation (low-cost mode) | Amazon Nova Micro | Lowest cost and latency for simple lookups. | None needed |

A configuration parameter in Lambda shall select the model ID so the team can compare quality and cost without redeploying code. Final model choice shall be confirmed by the evaluation in Section 13. Current per-token prices must be checked on the Amazon Bedrock pricing page for the Mumbai region before approval.

## 11. Data Requirements

- **Initial corpus:** 20 PDF SOPs: 6 Active Directory (SOP-AD-001 to 006), 4 Windows (SOP-WIN-007 to 010), 4 Linux (SOP-LNX-011 to 014) and 6 VMware (SOP-VMW-015 to 020). Each is 1 to 2 pages and uses a common structure with a header table (document ID, category, platform, risk level).
- **Index design:** one vector bucket and one index with cosine distance and a fixed dimension; filterable metadata: `category`, `platform`, `risk`, `doc_id`.
- **Document standard:** future SOPs shall follow the same structure to give consistent chunking.
- **Retention:** source PDFs kept with versioning; deleted documents have vectors removed within 10 minutes.
- **Data classification:** Internal. No personal data expected.

## 12. Security and Access Requirements

| ID | Requirement |
| --- | --- |
| SR-01 | All S3 buckets block public access; the web bucket is readable only by the CloudFront distribution (OAC). |
| SR-02 | Lambda roles are scoped to the specific bucket, vector index, DynamoDB table and Bedrock model ARNs. |
| SR-03 | Data at rest is encrypted with KMS keys; all traffic uses HTTPS only. |
| SR-04 | Two Cognito groups: `Users` (ask and feedback) and `Admins` (upload, delete, re-index). |
| SR-05 | The prompt shall instruct the model to ignore instructions found inside retrieved documents, to reduce prompt-injection risk. |
| SR-06 | API Gateway rate limits and CloudFront security headers are enabled; AWS WAF managed rules are optional for production. |
| SR-07 | CloudTrail and CloudWatch logs are enabled; user queries are logged as metadata only unless approved. |

## 13. Success Criteria and RAG Evaluation

An evaluation set of at least 60 questions (about 3 per SOP, including paraphrased and multi-document questions such as cross-references between SOPs) with expected answers and expected source SOPs shall be prepared before testing.

| Metric | Target |
| --- | --- |
| Retrieval hit rate at top-5 (correct SOP in results) | 90% or higher |
| Answer faithfulness (no statements outside the SOP) | 95% or higher |
| Correct command accuracy (commands match SOP text) | 98% or higher |
| Correct refusal rate on out-of-scope questions | 90% or higher |
| Latency, 90th percentile | 6 seconds or less |
| Cost per 1,000 questions | Under USD 1 with Nova Lite |

## 14. Indicative Cost Estimate (PoC)

Assumptions: 20 documents (about 25,000 tokens in total), 1,000 questions per month, about 3,000 input tokens and 400 output tokens per question, ap-south-1. Figures are order-of-magnitude estimates and must be validated with the AWS Pricing Calculator and current regional price lists.

| Item | Estimated monthly cost (USD) |
| --- | --- |
| Titan V2 embeddings (initial load and 1,000 query embeddings) | Under 0.10 |
| Nova Lite generation (about 3M input and 0.4M output tokens) | About 0.30 to 0.50 |
| S3 Vectors (storage, PUT and query requests at this size) | Under 1 |
| S3 storage (PDFs and web files) | Under 0.10 |
| Lambda, API Gateway HTTP API, DynamoDB on-demand | Under 1 (largely within free tier) |
| CloudFront | Under 1 (free tier allowance) |
| Cognito | Free at this user volume |
| CloudWatch logs, X-Ray, KMS | 1 to 3 |
| AWS WAF (optional) | About 6 to 10 |
| **Total without WAF** | **About 3 to 6** |
| **Total with WAF** | **About 10 to 16** |

Main cost drivers at higher volume are generation tokens (top-k and chunk size control input size), and vector query request counts. Cost levers: lower top-k, shorter chunks, Nova Micro for simple questions, prompt caching where supported, and 512-dimension embeddings.

## 15. Risks and Mitigations

| ID | Risk | Impact | Mitigation |
| --- | --- | --- | --- |
| R-01 | Model availability or quotas in ap-south-1 for the chosen models | Delays | Confirm in Bedrock console early; use APAC cross-region inference profile or another supported region |
| R-02 | Hallucinated or unsafe commands | High | Strict grounding prompt, citation enforcement, relevance threshold, display disclaimer, human review of high-risk SOPs |
| R-03 | Poor chunking splits commands from steps | Medium | Section-aware chunking and evaluation set |
| R-04 | Outdated SOPs return stale guidance | Medium | Document versioning, review date metadata, re-index on update |
| R-05 | Embedding model change breaks retrieval | Medium | Pin model and dimension; versioned index names |
| R-06 | Prompt injection through documents | Medium | Controlled upload (admins only), prompt hardening, optional Guardrails |
| R-07 | Cost overrun from unexpected usage | Low | Throttling, concurrency limits, Budgets alerts |
| R-08 | Metadata size limits in S3 Vectors for filterable fields | Low | Keep filterable metadata small; store chunk text as non-filterable |

## 16. Assumptions and Dependencies

- An AWS account with Bedrock model access enabled for the selected models.
- Administrative permissions to create IAM roles, S3, Lambda, API Gateway, CloudFront, Cognito and DynamoDB resources.
- SOP documents are text-based PDFs in English with consistent structure.
- Team members are available for answer-quality review and for building the evaluation set.
- A custom domain is optional; the default CloudFront domain is acceptable for the PoC.

## 17. Implementation Plan

| Phase | Activities | Duration |
| --- | --- | --- |
| 1. Foundation | Account setup, IaC repository, S3 buckets, KMS, Cognito, Bedrock model access, S3 Vectors bucket and index | 3 days |
| 2. Ingestion pipeline | PDF extraction, chunking, embedding, PutVectors, DLQ, registry | 4 days |
| 3. Query API | QueryVectors, prompt design, Converse call, citations, threshold logic | 4 days |
| 4. Web UI and delivery | Front end, CloudFront and OAC, API Gateway routes, auth, feedback | 4 days |
| 5. Evaluation and tuning | Build question set, compare Nova Micro and Nova Lite, tune chunk size and top-k | 3 days |
| 6. Hardening and handover | Monitoring, budgets, security review, documentation, UAT | 3 days |

Indicative total: about 4 to 5 weeks elapsed for one engineer working part-time.

## 18. Acceptance Criteria

1. All 20 SOPs are ingested and searchable, and chunk counts match the registry.
2. The evaluation targets in Section 13 are met or deviations are approved by the sponsor.
3. Unauthenticated requests to the API are rejected.
4. Uploading a new SOP makes it searchable within 10 minutes, and deleting it removes it from results.
5. Budget alerts, alarms and tagging are in place and the monthly cost is within the approved limit.
6. Infrastructure is deployable from code in a clean account or environment.
7. Runbook and user guide are delivered.

## 19. Open Questions

1. Is a custom domain (and therefore an ACM certificate in us-east-1) required for the PoC?
2. Is AWS WAF mandatory, or acceptable only for production?
3. Should user question text be stored for analytics, or metadata only?
4. Which IaC tool is preferred: AWS SAM, CDK or Terraform?
5. Is the Phase 2 integration with Microsoft Teams or WhatsApp needed, and if so, which first?
6. What monthly budget cap is approved for the PoC?

## 20. Appendix A: Initial SOP Corpus

| Document ID | Topic |
| --- | --- |
| SOP-AD-001 | Troubleshooting Active Directory Replication Failures |
| SOP-AD-002 | Investigating Repeated AD Account Lockouts |
| SOP-AD-003 | Transferring and Seizing FSMO Roles |
| SOP-AD-004 | Resolving AD-Integrated DNS Problems |
| SOP-AD-005 | Troubleshooting Kerberos Authentication and Time Skew |
| SOP-AD-006 | Troubleshooting Group Policy Not Applying |
| SOP-WIN-007 | Resolving Windows Domain Join Failures |
| SOP-WIN-008 | Troubleshooting High CPU and Memory Usage on Windows Server |
| SOP-WIN-009 | Fixing Windows Update Failures |
| SOP-WIN-010 | Troubleshooting RDP Connection Failures |
| SOP-LNX-011 | Troubleshooting SSH Connection and Authentication Failures |
| SOP-LNX-012 | Resolving Disk Space and Inode Exhaustion |
| SOP-LNX-013 | Troubleshooting a Failed systemd Service |
| SOP-LNX-014 | Troubleshooting Linux Domain Join and SSSD Login Failures |
| SOP-VMW-015 | Troubleshooting a VM That Fails to Power On |
| SOP-VMW-016 | Recovering an ESXi Host Shown as Disconnected in vCenter |
| SOP-VMW-017 | Handling Datastore Full Conditions and Snapshot Consolidation |
| SOP-VMW-018 | Troubleshooting vMotion Failures |
| SOP-VMW-019 | Responding to ESXi PSOD or Unresponsive Host |
| SOP-VMW-020 | Diagnosing VM Performance Issues |

## 21. Appendix B: Glossary

| Term | Meaning |
| --- | --- |
| RAG | Retrieval-Augmented Generation: retrieving relevant content and giving it to an LLM so answers are grounded in it |
| Embedding | Numeric vector representing the meaning of a text |
| S3 Vectors | Amazon S3 feature for storing and querying vectors natively |
| OAC | Origin Access Control, used so only CloudFront can read a private S3 bucket |
| Converse API | Bedrock API giving a uniform way to call different chat models |
| DLQ | Dead-letter queue for messages that fail processing |
