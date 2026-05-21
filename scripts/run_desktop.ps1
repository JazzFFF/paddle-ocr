# Launch PaddleOCR desktop GUI (reads paddleocr.local.yaml automatically).

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $Python)) {
    $Python = "python"
}

Push-Location $ProjectRoot
try {
    & $Python -m app.main
} finally {
    Pop-Location
}
