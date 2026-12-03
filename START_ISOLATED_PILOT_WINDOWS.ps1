# Local synthetic-only preview. Never touches the owner's existing data directory.
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$names=@('STORY_DATA_DIR','STORY_BIND','STORY_ENABLE_AI','STORY_FREE_PLANS_CONFIRMED','STORY_PAYMENT_SANDBOX','STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED','STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED','STORY_CLOUD_PRIVACY_REVIEWED','STORY_PREVIEW','STORY_PREVIEW_ADMIN_PASSWORD','STORY_BANK_INSTRUCTIONS')
$old=@{};foreach($name in $names){$old[$name]=[Environment]::GetEnvironmentVariable($name,'Process')}
try {
 $env:STORY_DATA_DIR=Join-Path $PSScriptRoot 'isolated_pilot_data'
 $env:STORY_BIND='127.0.0.1';$env:STORY_ENABLE_AI='0';$env:STORY_FREE_PLANS_CONFIRMED='0';$env:STORY_PAYMENT_SANDBOX='0';$env:STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED='0';$env:STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED='0';$env:STORY_CLOUD_PRIVACY_REVIEWED='0';$env:STORY_PREVIEW='0';$env:STORY_PREVIEW_ADMIN_PASSWORD='';$env:STORY_BANK_INSTRUCTIONS=''
 if (-not (Test-Path '.venv\Scripts\python.exe')) {py -3 -m venv .venv; if ($LASTEXITCODE -ne 0) {throw 'Python setup failed'}}
 & .\.venv\Scripts\python.exe -m pip install -r requirements.lock
 if ($LASTEXITCODE -ne 0) {throw 'Dependencies failed'}
 Write-Host 'Synthetic-only local pilot. No live AI, payment, or public deployment. Use fictional profiles only.'
 & .\.venv\Scripts\python.exe studio.py --bind 127.0.0.1 --port 8770 --open-browser
 if ($LASTEXITCODE -ne 0) {throw 'Studio exited with error; check whether another instance is running'}
} finally {foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$old[$name],'Process')}}
