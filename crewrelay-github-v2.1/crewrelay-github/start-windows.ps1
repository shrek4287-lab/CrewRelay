$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
if (-not (Test-Path .venv\Scripts\python.exe)) { py -m venv .venv; if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE } }
& .venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
Write-Host "Open http://127.0.0.1:8000 in your browser. Press Ctrl+C to stop."
& .venv\Scripts\python.exe -m uvicorn launch:app --env-file .env --host 127.0.0.1 --port 8000
