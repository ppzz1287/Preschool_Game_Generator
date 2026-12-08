param([switch]$UiOnly,[switch]$SkipBrowserDownload)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 $pythonPath=Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
 if(-not (Test-Path -LiteralPath $pythonPath)){
  Write-Host 'Creating Python 3.13 environment...'
  & py -3.13 -m venv .venv
  if($LASTEXITCODE -ne 0){throw 'Install Python 3.13 and its py launcher first.'}
 }
 & $pythonPath -m pip install -r requirements.lock.txt
 if($LASTEXITCODE -ne 0){throw 'Python dependency installation failed.'}
 & npm.cmd ci
 if($LASTEXITCODE -ne 0){throw 'Node dependency installation failed. Install Node.js first.'}
 if(-not $SkipBrowserDownload){
  & npx.cmd playwright install chromium
  if($LASTEXITCODE -ne 0){throw 'Browser download failed. Retry: npx playwright install chromium'}
 }
 $checkArgs=@('scripts/doctor.py')
 if($UiOnly){$checkArgs+='--ui-only'}
 & $pythonPath @checkArgs
 if($LASTEXITCODE -ne 0){throw 'Dependencies were installed, but readiness checks found missing items; see output above.'}
 Write-Host 'Setup complete. Run ./start.ps1 to start the local generator.'
} finally {Pop-Location}
