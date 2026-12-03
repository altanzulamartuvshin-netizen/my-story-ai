# Owner must verify an approved free Cloudflare account and quota first.
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$names=@('STORY_DATA_DIR','STORY_BIND','STORY_PAYMENT_SANDBOX','STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED','STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED','STORY_PREVIEW','STORY_PREVIEW_ADMIN_PASSWORD','STORY_BANK_INSTRUCTIONS')
$old=@{};foreach($name in $names){$old[$name]=[Environment]::GetEnvironmentVariable($name,'Process')}
try {
 $env:STORY_DATA_DIR=Join-Path $PSScriptRoot 'isolated_live_synthetic_data';$env:STORY_BIND='127.0.0.1';$env:STORY_PAYMENT_SANDBOX='0';$env:STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED='0';$env:STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED='0';$env:STORY_PREVIEW='0';$env:STORY_PREVIEW_ADMIN_PASSWORD='';$env:STORY_BANK_INSTRUCTIONS=''
 # Existing launcher performs explicit free-account attestation and hidden token input.
 & .\START_LIVE_BOOK_WINDOWS.ps1 -ImageLimit 16 -TextLimit 1
} finally {foreach($name in $names){[Environment]::SetEnvironmentVariable($name,$old[$name],'Process')}}
