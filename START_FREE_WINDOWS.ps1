param([switch]$Pilot,[switch]$WithGemini,[string]$SyntheticReference="",[ValidateRange(12,40)][int]$ImageLimit=12)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.venv\Scripts\python.exe')) { py -3 -m venv .venv; if ($LASTEXITCODE -ne 0) {throw 'Python setup failed'} }
& .\.venv\Scripts\python.exe -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {throw 'Dependencies failed'}
Write-Host 'Verify Cloudflare Workers FREE (not Paid). If WithGemini, also verify Gemini project FREE (billing disabled). No payment method upgrade.'
if ((Read-Host 'Type FREE to attest you verified the selected free account dashboards') -cne 'FREE') {throw 'Free plans not confirmed'}
$env:CLOUDFLARE_ACCOUNT_ID=Read-Host 'Cloudflare Account ID'
function Set-SecretEnv($name,$prompt) {
  $secret=Read-Host $prompt -AsSecureString
  $ptr=[Runtime.InteropServices.Marshal]::SecureStringToBSTR($secret)
  try { [Environment]::SetEnvironmentVariable($name,[Runtime.InteropServices.Marshal]::PtrToStringBSTR($ptr),'Process') }
  finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($ptr) }
}
try {
 Set-SecretEnv 'CLOUDFLARE_API_TOKEN' 'Cloudflare Workers AI token'
 $mode='FREE_CLOUD_TEMPLATE'
 Remove-Item Env:GEMINI_API_KEY -ErrorAction SilentlyContinue
 if ($WithGemini) { Set-SecretEnv 'GEMINI_API_KEY' 'Gemini API key'; $mode='FREE_CLOUD' }
 $env:STORY_ENABLE_AI='1';$env:STORY_FREE_PLANS_CONFIRMED='1';$env:STORY_CLOUD_PRIVACY_REVIEWED='0'
 $env:STORY_IMAGE_LIMIT=[string]$ImageLimit;$env:STORY_TEXT_LIMIT='1'
 # No billing automation. No real child photo in this cloud pilot.
 if ($Pilot) { if ($SyntheticReference) { & .\.venv\Scripts\python.exe quality_pilot.py --mode $mode --synthetic-reference $SyntheticReference } else {throw "Specify -SyntheticReference with a fictional image"} }
 else { & .\.venv\Scripts\python.exe server.py --open-browser }
} finally {
 Remove-Item Env:CLOUDFLARE_API_TOKEN,Env:GEMINI_API_KEY,Env:CLOUDFLARE_ACCOUNT_ID,Env:STORY_FREE_PLANS_CONFIRMED,Env:STORY_ENABLE_AI -ErrorAction SilentlyContinue
}
