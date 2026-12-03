param([ValidateRange(15,40)][int]$ImageLimit=16,[ValidateRange(1,5)][int]$TextLimit=1)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) { py -3 -m venv .venv; if ($LASTEXITCODE -ne 0) {throw 'Python setup failed'} }
& .\.venv\Scripts\python.exe -m pip install -r requirements.lock
if ($LASTEXITCODE -ne 0) {throw 'Dependencies failed'}
Write-Host 'Adult synthetic-only pilot. Verify Workers FREE (NOT Paid), remaining daily neurons, model terms and no AI Gateway billing in your own dashboard. Do not upgrade.'
if ((Read-Host 'Type VERIFIED-FREE to confirm the above checks') -cne 'VERIFIED-FREE') {throw 'Free account checks not confirmed'}
$names=@('CLOUDFLARE_ACCOUNT_ID','CLOUDFLARE_API_TOKEN','STORY_ENABLE_AI','STORY_FREE_PLANS_CONFIRMED','STORY_IMAGE_LIMIT','STORY_TEXT_LIMIT','STORY_CLOUD_PRIVACY_REVIEWED')
$previous=@{};foreach($name in $names){$previous[$name]=[Environment]::GetEnvironmentVariable($name,'Process')}
try {
 $env:CLOUDFLARE_ACCOUNT_ID=Read-Host 'Cloudflare Account ID'
 if ($env:CLOUDFLARE_ACCOUNT_ID -notmatch '^[a-fA-F0-9]{32}$') {throw 'Invalid account ID'}
 $secret=Read-Host 'Cloudflare Workers AI API token (hidden)' -AsSecureString
 $ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
 try { $env:CLOUDFLARE_API_TOKEN=[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr) } finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr);$secret.Dispose() }
 if (-not $env:CLOUDFLARE_API_TOKEN) {throw 'Missing token'}
 $env:STORY_ENABLE_AI='1';$env:STORY_FREE_PLANS_CONFIRMED='1';$env:STORY_CLOUD_PRIVACY_REVIEWED='0';$env:STORY_IMAGE_LIMIT=[string]$ImageLimit;$env:STORY_TEXT_LIMIT=[string]$TextLimit
 & .\.venv\Scripts\python.exe studio.py --open-browser
 if ($LASTEXITCODE -ne 0) {throw 'Studio exited with error'}
} finally { foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$previous[$name],'Process')} }
