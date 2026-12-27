# AURA v0.1 Setup Script (Windows PowerShell)
$ErrorActionPreference = "Stop"

$env:PIP_CACHE_DIR = if ($env:PIP_CACHE_DIR) { $env:PIP_CACHE_DIR } else { "D:\caches\pip" }
$env:npm_config_cache = if ($env:npm_config_cache) { $env:npm_config_cache } else { "D:\caches\npm" }

if (-not (Test-Path ".venv")) {
    python -m venv .venv
}

.\.venv\Scripts\python.exe -m pip install --upgrade pip -q
.\.venv\Scripts\pip.exe install -e ".[dev]"

Push-Location apps\web
npm install --no-audit --no-fund
Pop-Location

if (-not (Test-Path ".env")) {
    Copy-Item .env.example .env
}

Write-Output "AURA v0.1 setup complete."
