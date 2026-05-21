# Copy PaddleX models from user cache (~/.paddlex) into ./paddlex_models
# Run once after pip install, or when you need to refresh models.

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
$DestRoot = Join-Path $ProjectRoot "paddlex_models"
$SrcRoot = Join-Path $env:USERPROFILE ".paddlex"

$Models = @(
    "PP-OCRv4_mobile_det",
    "PP-OCRv4_mobile_rec",
    "PP-OCRv5_server_det",
    "PP-OCRv5_server_rec"
)

New-Item -ItemType Directory -Force -Path (Join-Path $DestRoot "official_models") | Out-Null
New-Item -ItemType Directory -Force -Path (Join-Path $DestRoot "fonts") | Out-Null

foreach ($name in $Models) {
    $src = Join-Path $SrcRoot "official_models\$name"
    $dst = Join-Path $DestRoot "official_models\$name"
    if (-not (Test-Path $src)) {
        Write-Warning "Source not found: $src — run paddleocr once to download, then retry."
        continue
    }
    if (Test-Path $dst) {
        Write-Host "Skip (exists): $name"
        continue
    }
    Write-Host "Copying $name ..."
    Copy-Item -Path $src -Destination $dst -Recurse
}

$fontSrc = Join-Path $SrcRoot "fonts\simfang.ttf"
$fontDst = Join-Path $DestRoot "fonts\simfang.ttf"
if (Test-Path $fontSrc) {
    if (-not (Test-Path $fontDst)) {
        Copy-Item $fontSrc $fontDst
        Write-Host "Copied simfang.ttf"
    } else {
        Write-Host "Skip font (exists)"
    }
} else {
    Write-Warning "Font not found at $fontSrc — it downloads on first OCR run with visualization."
}

$size = (Get-ChildItem $DestRoot -Recurse -File | Measure-Object -Property Length -Sum).Sum
Write-Host ("Done. paddlex_models size: {0:N2} MB" -f ($size / 1MB))
