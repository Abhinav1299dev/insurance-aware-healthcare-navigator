# Start the app on Windows.
#   powershell -ExecutionPolicy Bypass -File scripts\start.ps1          one server at http://localhost:8000 (for demos)
#   powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Dev     API with auto-reload + Vite dev server at http://localhost:5173
param([switch]$Dev, [int]$Port = 8000)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$venvPy = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $venvPy)) { throw 'Run scripts\setup.ps1 first (no .venv found).' }

if ($Dev) {
    # API in its own window (auto-reloads on code changes), Vite here.
    $api = "Set-Location '$root\backend'; & '$venvPy' -m uvicorn app.main:app --port $Port --reload"
    Start-Process powershell -ArgumentList '-NoExit', '-Command', $api | Out-Null
    Write-Host "API starting in a new window on http://localhost:$Port" -ForegroundColor Cyan
    Set-Location (Join-Path $root 'frontend')
    Write-Host 'Open http://localhost:5173 once Vite is ready.' -ForegroundColor Green
    npm run dev
    exit
}

if (-not (Test-Path (Join-Path $root 'frontend\dist\index.html'))) {
    Write-Host 'Building the frontend first...' -ForegroundColor Cyan
    Push-Location (Join-Path $root 'frontend'); npm run build; Pop-Location
}

Set-Location (Join-Path $root 'backend')
Write-Host "`nCareNavigator: open http://localhost:$Port  (Ctrl+C to stop)" -ForegroundColor Green
Write-Host 'The first start trains the ranking model and takes about 20 seconds.' -ForegroundColor DarkGray
& $venvPy -m uvicorn app.main:app --port $Port
