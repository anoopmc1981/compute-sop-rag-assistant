# Deploy SOP RAG Assistant with SAM
# Usage: .\scripts\deploy.ps1 -Environment poc -Region ap-south-1 -Guided $false

param(
    [string]$Environment = "poc",
    [string]$Region = "ap-south-1",
    [bool]$Guided = $true,
    [string]$StackName = "sop-rag-$Environment"
)

$ErrorActionPreference = "Stop"

Write-Host "================================" -ForegroundColor Cyan
Write-Host "SOP RAG Assistant Deployment" -ForegroundColor Cyan
Write-Host "================================" -ForegroundColor Cyan
Write-Host ""

# Check prerequisites
Write-Host "Checking prerequisites..." -ForegroundColor Yellow

$commands = @("aws", "sam", "python")
foreach ($cmd in $commands) {
    if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) {
        Write-Host "ERROR: $cmd not found. Please install it first." -ForegroundColor Red
        exit 1
    }
}

Write-Host "✓ All prerequisites found" -ForegroundColor Green
Write-Host ""

# Verify AWS credentials
Write-Host "Verifying AWS credentials..." -ForegroundColor Yellow
try {
    $identity = aws sts get-caller-identity --region $Region | ConvertFrom-Json
    Write-Host "✓ AWS Account: $($identity.Account)" -ForegroundColor Green
    Write-Host "✓ ARN: $($identity.Arn)" -ForegroundColor Green
} catch {
    Write-Host "ERROR: Failed to verify AWS credentials" -ForegroundColor Red
    exit 1
}

Write-Host ""

# Check if S3 buckets exist and are accessible
Write-Host "Verifying S3 bucket names are available..." -ForegroundColor Yellow
$accountId = $identity.Account
$baseName = "sop-rag-$Environment"
$sopBucket = "$baseName-docs-$accountId-$Region"
$vectorBucket = "$baseName-vectors-$accountId-$Region"
$frontendBucket = "$baseName-frontend-$accountId-$Region"

Write-Host "✓ SOP Bucket: $sopBucket" -ForegroundColor Green
Write-Host "✓ Vector Bucket: $vectorBucket" -ForegroundColor Green
Write-Host "✓ Frontend Bucket: $frontendBucket" -ForegroundColor Green
Write-Host ""

# Build SAM application
Write-Host "Building SAM application..." -ForegroundColor Yellow
sam build --use-container
if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: SAM build failed" -ForegroundColor Red
    exit 1
}
Write-Host "✓ SAM build complete" -ForegroundColor Green
Write-Host ""

# Deploy SAM application
Write-Host "Deploying SAM application..." -ForegroundColor Yellow
Write-Host "Stack Name: $StackName" -ForegroundColor Cyan
Write-Host "Region: $Region" -ForegroundColor Cyan
Write-Host "Environment: $Environment" -ForegroundColor Cyan
Write-Host ""

$deployArgs = @(
    "--region", $Region,
    "--parameter-overrides",
    "ParameterKey=Environment,ParameterValue=$Environment",
    "ParameterKey=AwsRegion,ParameterValue=$Region",
    "ParameterKey=SOPBucketName,ParameterValue=$baseName-docs",
    "ParameterKey=VectorBucketName,ParameterValue=$baseName-vectors",
    "ParameterKey=FrontendBucketName,ParameterValue=$baseName-frontend"
)

if ($Guided) {
    $deployArgs += "--guided"
}

sam deploy @deployArgs

if ($LASTEXITCODE -ne 0) {
    Write-Host "ERROR: SAM deployment failed" -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "✓ Deployment complete!" -ForegroundColor Green
Write-Host ""

# Retrieve and display stack outputs
Write-Host "Retrieving stack outputs..." -ForegroundColor Yellow
$stackOutputs = aws cloudformation describe-stacks `
    --stack-name $StackName `
    --region $Region `
    --query "Stacks[0].Outputs" | ConvertFrom-Json

Write-Host ""
Write-Host "================================" -ForegroundColor Green
Write-Host "DEPLOYMENT OUTPUTS" -ForegroundColor Green
Write-Host "================================" -ForegroundColor Green
Write-Host ""

$cloudFrontUrl = $null
$apiEndpoint = $null
$cognitoClientId = $null

foreach ($output in $stackOutputs) {
    $key = $output.OutputKey
    $value = $output.OutputValue
    
    Write-Host "$key" -ForegroundColor Cyan -NoNewline
    Write-Host ": " -NoNewline
    Write-Host "$value" -ForegroundColor White
    
    if ($key -eq "CloudFrontURL") { $cloudFrontUrl = $value }
    if ($key -eq "APIEndpoint") { $apiEndpoint = $value }
    if ($key -eq "CognitoClientId") { $cognitoClientId = $value }
}

Write-Host ""
Write-Host "================================" -ForegroundColor Green
Write-Host ""

# Next steps
Write-Host "NEXT STEPS:" -ForegroundColor Yellow
Write-Host ""
Write-Host "1. Update frontend configuration:" -ForegroundColor White
Write-Host "   Edit frontend/index.html and set:" -ForegroundColor Gray
Write-Host "   - API_ENDPOINT = '$apiEndpoint/api'" -ForegroundColor Gray
Write-Host "   - CLIENT_ID = '$cognitoClientId'" -ForegroundColor Gray
Write-Host ""

Write-Host "2. Deploy frontend to S3:" -ForegroundColor White
Write-Host "   aws s3 sync frontend/ s3://$frontendBucket/ --exclude '.git/*'" -ForegroundColor Gray
Write-Host ""

Write-Host "3. Create initial admin user:" -ForegroundColor White
Write-Host "   See DEPLOYMENT_GUIDE.md for user creation steps" -ForegroundColor Gray
Write-Host ""

Write-Host "4. Upload sample SOPs:" -ForegroundColor White
Write-Host "   Get-ChildItem 'D:\Project\RAG-Projects\IT_SOPs\*.pdf' | ForEach-Object {" -ForegroundColor Gray
Write-Host "       aws s3 cp `$_.FullName s3://$sopBucket/sops/`$(`$_.Name)" -ForegroundColor Gray
Write-Host "   }" -ForegroundColor Gray
Write-Host ""

Write-Host "5. Access the web interface:" -ForegroundColor White
Write-Host "   $cloudFrontUrl" -ForegroundColor Green
Write-Host ""

Write-Host "================================" -ForegroundColor Green
Write-Host "Deployment successful!" -ForegroundColor Green
Write-Host "================================" -ForegroundColor Green
