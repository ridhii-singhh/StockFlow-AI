$ErrorActionPreference = "Stop"

Set-Location (Split-Path $PSScriptRoot -Parent)

function Check-Result($message) {
    if ($LASTEXITCODE -ne 0) {
        throw $message
    }
}

Write-Host "StockFlow AI - Automated Deployment" -ForegroundColor Cyan

$context = kubectl config current-context
Check-Result "Cannot read Kubernetes context"

if ($context -ne "docker-desktop") {
    throw "Unexpected Kubernetes context: $context"
}

$archive = ".\release\stockflow-images.tar.gz"
$checksum = ".\release\SHA256SUMS.txt"
$commitFile = ".\release\commit-sha.txt"

foreach ($file in @($archive, $checksum, $commitFile)) {
    if (-not (Test-Path $file)) {
        throw "Missing release file: $file"
    }
}

Write-Host "[1/5] Verifying artifact integrity"

$expected = ((Get-Content $checksum -Raw).Trim() -split '\s+')[0]
$actual = (Get-FileHash $archive -Algorithm SHA256).Hash

if ($actual -ne $expected) {
    throw "Checksum mismatch. Deployment aborted."
}

$commit = (Get-Content $commitFile -Raw).Trim()

if ($commit -notmatch '^[a-fA-F0-9]{40}$') {
    throw "Invalid commit SHA"
}

Write-Host "Checksum verified" -ForegroundColor Green
Write-Host "Release commit: $commit"

Write-Host "[2/5] Loading verified Docker images"

docker load -i $archive
Check-Result "Docker image loading failed"

$services = @(
    @{Name="product-service"; Image="stockflow-product"},
    @{Name="inventory-service"; Image="stockflow-inventory"},
    @{Name="order-service"; Image="stockflow-order"},
    @{Name="ml-service"; Image="stockflow-ml"},
    @{Name="frontend"; Image="stockflow-frontend"}
)

Write-Host "[3/5] Assigning release image tags"

foreach ($service in $services) {

    $image = $service.Image

    docker tag "${image}:1.0" "${image}:${commit}"
    Check-Result "Image tagging failed for $image"
}

Write-Host "[4/5] Updating Kubernetes deployments"

foreach ($service in $services) {

    $name = $service.Name
    $image = $service.Image

    kubectl set image "deployment/$name" "${name}=${image}:${commit}" -n stockflow
    Check-Result "Deployment update failed for $name"

    kubectl rollout status "deployment/$name" -n stockflow --timeout=180s
    Check-Result "Rollout failed for $name"

    Write-Host "$name rollout successful" -ForegroundColor Green
}

Write-Host "[5/5] Verifying deployment status"

kubectl get deployments -n stockflow
Check-Result "Deployment verification failed"

kubectl get pods -n stockflow
Check-Result "Pod verification failed"

kubectl get hpa -n stockflow
Check-Result "HPA verification failed"

Write-Host "All application rollouts completed successfully" -ForegroundColor Green
Write-Host "Release: $commit"

