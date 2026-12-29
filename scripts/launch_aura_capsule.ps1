# Launch AURA Capsule (native always-on-top floating desktop overlay)
$ErrorActionPreference = "SilentlyContinue"
$repoRoot = Split-Path -Parent $PSScriptRoot
$py = Join-Path $repoRoot ".venv\Scripts\python.exe"

# Ensure backend on 127.0.0.1:8010 is running
$healthy = $false
try {
    $h = Invoke-RestMethod -Uri "http://127.0.0.1:8010/api/v1/health" -TimeoutSec 2
    if ($h.status -eq "ok") { $healthy = $true }
} catch {}

if (-not $healthy) {
    $env:TEMP = "D:\caches\tmp"
    $env:TMP = "D:\caches\tmp"
    Start-Process -FilePath $py -ArgumentList "-m","uvicorn","services.api.main:app","--host","127.0.0.1","--port","8010" -WorkingDirectory $repoRoot -WindowStyle Hidden
    Start-Sleep -Seconds 2
}

Start-Process -FilePath $py -ArgumentList (Join-Path $repoRoot "apps\desktop\aura_capsule.py") -WorkingDirectory $repoRoot
Write-Host "AURA Capsule launched (top-right floating bar). Press Ctrl+Shift+Space to toggle, Esc x2 to stop."
