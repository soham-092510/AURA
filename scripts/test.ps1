# Run AURA v0.1 Verification Suite (Backend + Frontend)
$ErrorActionPreference = "Stop"

.\.venv\Scripts\python.exe -m pytest -v
.\.venv\Scripts\python.exe -m ruff check aura_core services tests

Push-Location apps\web
npm run typecheck
npm run build
Pop-Location

Write-Output "All checks passed."
