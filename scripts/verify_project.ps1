$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path -LiteralPath $python)) {
    throw "Missing .venv. Create it with: py -m venv .venv"
}

$services = @(
    "api", "tool_layer", "scouts", "kb", "analyst", "orchestrator",
    "scorer", "validators", "verdict", "agenticops", "model_server",
    "critic", "ui"
)
$originalPythonPath = $env:PYTHONPATH
try {
    foreach ($service in $services) {
        Write-Host "Testing services/$service" -ForegroundColor Cyan
        $serviceRoot = Join-Path $projectRoot "services\$service"
        $env:PYTHONPATH = "$serviceRoot;$projectRoot"
        Push-Location $serviceRoot
        try {
            & $python -m pytest -q tests
            if ($LASTEXITCODE -ne 0) { throw "Tests failed for $service" }
        }
        finally { Pop-Location }
    }

    $env:PYTHONPATH = $projectRoot
    Write-Host "Testing jobs and evaluation utilities" -ForegroundColor Cyan
    & $python -m pytest -q jobs\finetune\tests eval\tests scripts\tests
    if ($LASTEXITCODE -ne 0) { throw "Job or evaluation tests failed" }
    & $python -m eval.validate_human_review eval
    if ($LASTEXITCODE -ne 0) { throw "Human retrieval review validation failed" }
    & $python -m eval.evaluate_bm25_human
    if ($LASTEXITCODE -ne 0) { throw "BM25 human review validation failed" }
    & $python -m eval.real_evidence.validate_real_evidence
    if ($LASTEXITCODE -ne 0) { throw "Real-source verdict case validation failed" }

    Write-Host "Running static checks" -ForegroundColor Cyan
    & $python -m ruff check services jobs eval scripts
    if ($LASTEXITCODE -ne 0) { throw "Ruff failed" }
    & node --check services\ui\app.js
    if ($LASTEXITCODE -ne 0) { throw "JavaScript syntax check failed" }
    & docker compose config --quiet
    if ($LASTEXITCODE -ne 0) { throw "Docker Compose validation failed" }
    & kubectl kustomize k8s\base | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Kubernetes rendering failed" }
}
finally {
    $env:PYTHONPATH = $originalPythonPath
    Set-Location $projectRoot
}

Write-Host "All project checks passed." -ForegroundColor Green
