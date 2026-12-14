# QWENLITE install (Windows): model + agent + port-scan helper.
# Usage:  powershell -ExecutionPolicy Bypass -File install.ps1   [-NoPull]
# Simple, boring, step-by-step. No registry, no scheduled tasks, no hidden autoruns.
param(
    [switch]$NoPull
)
$ErrorActionPreference = "Stop"

Write-Host ">> QWENLITE kuruluyor (Windows)..." -ForegroundColor Green

# 1) ollama var mi?
if (-not (Get-Command ollama -ErrorAction SilentlyContinue)) {
    Write-Host "!! ollama bulunamadi. Kur: https://ollama.com/download/windows  (kurduktan sonra bu scripti tekrar calistir)" -ForegroundColor Red
    exit 1
}
# ollama sunucusu ayakta mi?
try { Invoke-RestMethod http://localhost:11434/api/version -TimeoutSec 3 | Out-Null }
catch {
    Write-Host ">> ollama sunucusu baslatiliyor..."
    Start-Process -WindowStyle Hidden "ollama" -ArgumentList "serve"
    Start-Sleep -Seconds 3
}

# 2) model
if (-not $NoPull) {
    Write-Host ">> model indiriliyor (qwen3:8b, ~5GB)..." -ForegroundColor Green
    ollama pull qwen3:8b
    if ($LASTEXITCODE -ne 0) { Write-Host "!! model indirilemedi" -ForegroundColor Red; exit 1 }
}

# 3) ajan modelini olustur
Write-Host ">> qwen-lite modeli olusturuluyor..." -ForegroundColor Green
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
ollama create qwen-lite -f "$dir\Modelfile"
if ($LASTEXITCODE -ne 0) { Write-Host "!! model olusturulamadi" -ForegroundColor Red; exit 1 }

# 4) dosyalar
$ql = "$env:USERPROFILE\.qwenlite"
New-Item -ItemType Directory -Force -Path "$ql\bin", "$ql\tmp", "$ql\memory", "$ql\sessions" | Out-Null
Copy-Item "$dir\agent\qwenlite.py" "$ql\agent.py" -Force
Copy-Item "$dir\tools\ql-portscan.py" "$ql\bin\ql-portscan.py" -Force

# 5) launcher (qwen.cmd)
$pyExe = (Get-Command python -ErrorAction SilentlyContinue).Source
if (-not $pyExe) { $pyExe = (Get-Command python3 -ErrorAction SilentlyContinue).Source }
if (-not $pyExe) {
    Write-Host ">> Python bulunamadi. winget ile kuruluyor..." -ForegroundColor Green
    winget install -e --id Python.Python.3.12 --accept-source-agreements --accept-package-agreements
    $pyExe = "python"
}
@"
@echo off
"$pyExe" "%USERPROFILE%\.qwenlite\agent.py" %*
"@ | Out-File -FilePath "$ql\qwen.cmd" -Encoding ascii

# 6) PATH'e ekle (kullanici PATH'i; kalici)
$userPath = [Environment]::GetEnvironmentVariable("Path", "User")
if ($userPath -notlike "*$ql*") {
    [Environment]::SetEnvironmentVariable("Path", "$userPath;$ql", "User")
    Write-Host ">> PATH'e eklendi: $ql" -ForegroundColor Green
}

Write-Host ""
Write-Host ">> BITTI. Yeni bir terminal ac ve dene:" -ForegroundColor Green
Write-Host '   qwen "merhaba"' -ForegroundColor Yellow
