param([int]$Port=8772,[ValidateSet('codex','deepseek')][string]$ModelProvider='codex',[switch]$NoBrowser)
$ErrorActionPreference='Stop'
$pythonPath=Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if(-not (Test-Path -LiteralPath $pythonPath)){throw 'Create .venv and install requirements.txt first; see README.md'}
$configPath=Join-Path $PSScriptRoot 'local-config.ps1'
if(Test-Path -LiteralPath $configPath){. $configPath}
$env:SHIJIE_MODEL_PROVIDER=$ModelProvider
if(-not $env:SHIJIE_NODE){$env:SHIJIE_NODE=(Get-Command node -ErrorAction Stop).Source}
if(-not $env:SHIJIE_NODE_MODULES){$env:SHIJIE_NODE_MODULES=Join-Path $PSScriptRoot 'node_modules'}
if(Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue){throw "Port $Port is occupied. Use -Port 8872."}
Push-Location (Join-Path $PSScriptRoot 'src')
try {
 if(-not $NoBrowser){Start-Process "http://127.0.0.1:$Port/teacher"}
 & $pythonPath -m teacher_studio.server --port $Port
} finally {Pop-Location}
