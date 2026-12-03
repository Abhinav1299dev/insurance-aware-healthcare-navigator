# One-time setup on Windows: Python environment, backend packages, frontend build.
# Run from the repository root:
#   powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

function Step($msg) { Write-Host "`n==> $msg" -ForegroundColor Cyan }

Step 'Checking Python 3.12'
$py = $null
try { & py -3.12 --version | Out-Null; if ($LASTEXITCODE -eq 0) { $py = @('py', '-3.12') } } catch {}
if (-not $py) {
    throw 'Python 3.12 not found. Install it with:  winget install --id Python.Python.3.12 --scope user'
}

Step 'Creating the virtual environment (.venv)'
if (-not (Test-Path '.venv\Scripts\python.exe')) {
    & $py[0] $py[1] -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw 'Could not create .venv' }
}
$venvPy = Join-Path $root '.venv\Scripts\python.exe'

Step 'Installing backend packages (first run takes a few minutes)'
& $venvPy -m pip install --upgrade pip --quiet
& $venvPy -m pip install -r backend\requirements-dev.txt --quiet
if ($LASTEXITCODE -ne 0) { throw 'pip install failed' }

Step 'Creating backend\.env (local development settings)'
if (-not (Test-Path 'backend\.env')) {
    Copy-Item 'backend\.env.example' 'backend\.env'
    Write-Host 'Created backend\.env from .env.example'
} else {
    Write-Host 'backend\.env already exists, left unchanged'
}

Step 'Installing frontend packages and building the web app'
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) { throw 'Node.js not found. Install it with:  winget install OpenJS.NodeJS.LTS' }
Push-Location frontend
try {
    npm ci --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw 'npm ci failed' }
    npm run build
    if ($LASTEXITCODE -ne 0) { throw 'frontend build failed' }
} finally { Pop-Location }

if (-not (Get-Command tesseract -ErrorAction SilentlyContinue)) {
    Write-Host "`nNote: Tesseract OCR is not installed. Text-based PDFs work; scanned PDFs need it:" -ForegroundColor Yellow
    Write-Host '  winget install --id UB-Mannheim.TesseractOCR' -ForegroundColor Yellow
}

Write-Host "`nSetup complete. Start the app with:" -ForegroundColor Green
Write-Host '  powershell -ExecutionPolicy Bypass -File scripts\start.ps1' -ForegroundColor Green
