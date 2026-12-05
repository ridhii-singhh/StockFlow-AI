param(
    [switch]$AllowQualityWarnings
)

$ErrorActionPreference = "Stop"

Set-Location (Split-Path $PSScriptRoot -Parent)

function Check-Result($message) {
    if ($LASTEXITCODE -ne 0) {
        throw $message
    }
}

Write-Host "StockFlow AI - MLOps Deployment" -ForegroundColor Cyan

$context = kubectl config current-context
Check-Result "Kubernetes context check failed"

if ($context -ne "docker-desktop") {
    throw "Unexpected Kubernetes context: $context"
}

# 1. Identify latest training run

$latest = Get-ChildItem .\ml\runs -Directory |
    Sort-Object Name -Descending |
    Select-Object -First 1

if (-not $latest) {
    throw "No MLOps training runs available"
}

$manifest = Get-Content "$($latest.FullName)\run_manifest.json" -Raw |
    ConvertFrom-Json

if ($manifest.status -ne "SUCCESS") {
    throw "Latest training run did not succeed"
}

$runId = $manifest.run_id

Write-Host "[1/6] Selected run: $runId"

# 2. Check technical validation and model quality

$validation = Get-Content "$($latest.FullName)\validation_report.json" -Raw |
    ConvertFrom-Json

if ($validation.technical_validation -ne "PASSED") {
    throw "Technical validation failed"
}

$warnings = @($validation.quality_warnings)

if ($warnings.Count -gt 0) {

    foreach ($warning in $warnings) {
        Write-Warning $warning
    }

    if (-not $AllowQualityWarnings) {
        throw "Model quality warnings require explicit approval"
    }
}

Write-Host "[2/6] Validation reviewed"

# 3. Verify artifact checksums

foreach ($artifact in $manifest.artifacts.PSObject.Properties) {

    $path = Join-Path $latest.FullName $artifact.Name

    if (-not (Test-Path $path)) {
        throw "Missing artifact: $path"
    }

    $actual = (Get-FileHash $path -Algorithm SHA256).Hash

    if ($actual -ne $artifact.Value.sha256) {
        throw "Artifact checksum mismatch: $path"
    }
}

Write-Host "[3/6] Artifact integrity verified"

# 4. Prepare validated ML service artifacts

$files = @(
    "model_metadata.json",
    "model_comparison.csv",
    "seven_day_metrics.json",
    "future_forecast.csv",
    "restock_recommendations.csv",
    "restock_summary.json",
    "validation_report.json",
    "run_manifest.json"
)

foreach ($file in $files) {

    Copy-Item `
        "$($latest.FullName)\$file" `
        ".\services\ml_service\artifacts\$file" `
        -Force
}

Write-Host "[4/6] Validated artifacts prepared"

# 5. Build versioned image

$image = "stockflow-ml:$runId"

docker build -t $image .\services\ml_service

Check-Result "ML image build failed"

Write-Host "[5/6] Image built: $image"

# 6. Deploy and verify

kubectl set image deployment/ml-service "ml-service=$image" -n stockflow

Check-Result "ML deployment update failed"

kubectl rollout status deployment/ml-service -n stockflow --timeout=180s

if ($LASTEXITCODE -ne 0) {

    Write-Warning "Rollout failed. Attempting rollback."

    kubectl rollout undo deployment/ml-service -n stockflow

    Check-Result "Automatic rollback failed"

    kubectl rollout status deployment/ml-service -n stockflow --timeout=180s

    Check-Result "Rollback verification failed"

    throw "New ML release failed. Previous deployment restored."
}

Write-Host "[6/6] ML rollout successful" -ForegroundColor Green

kubectl get pods -n stockflow -l app=ml-service

Write-Host ""
Write-Host "MLOPS DEPLOYMENT SUCCESSFUL" -ForegroundColor Green
Write-Host "Deployed version: $runId"

