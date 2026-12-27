# Start AURA v0.1 Backend + Frontend (Windows PowerShell)
$ErrorActionPreference = "Stop"

Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PWD'; .\.venv\Scripts\python.exe -m uvicorn services.api.main:app --host 127.0.0.1 --port 8000 --reload"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$PWD\apps\web'; npm run dev"

Write-Output "AURA API: http://127.0.0.1:8000 (docs: /docs)"
Write-Output "AURA Web: http://127.0.0.1:5173"
