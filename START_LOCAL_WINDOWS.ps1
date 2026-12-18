param([ValidateSet('LOCAL_QWEN','LOCAL_FLUX')][string]$Mode='LOCAL_FLUX',[switch]$Pilot,[switch]$Studio,[switch]$PrivatePhoto,[string]$SyntheticReference="",[ValidateRange(12,40)][int]$ImageLimit=16)
$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
Write-Host 'Use an existing Python environment with CUDA PyTorch, current compatible diffusers and base requirements installed. No automatic model download.'
$python=Read-Host 'Full path to Python executable in your local GPU environment'
if (-not (Test-Path $python -PathType Leaf)) {throw 'Python not found'}
$model=Read-Host 'Full path to downloaded model snapshot directory'
if (-not (Test-Path (Join-Path $model 'model_index.json'))) {throw 'Model snapshot missing'}
if ($PrivatePhoto -and (-not $Studio -or $Mode -ne 'LOCAL_QWEN' -or $Pilot)) {throw 'Real-photo option is only for the integrated offline Qwen Studio'}
if ($PrivatePhoto -and $ImageLimit -lt 16) {throw 'Photo mode needs at least 16 image attempts; verify local resources'}
$env:STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED='0';$env:STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED='0';$env:STORY_PRIVATE_CAST_LOCAL_CONFIRMED='0';$env:STORY_PRIVATE_STORY_TEXT_CONFIRMED='0';$env:STORY_PRIVATE_ELEVEN_TEXT_CONFIRMED='0';$env:STORY_PRIVATE_WAN_OFFLINE_CONFIRMED='0'
if ($PrivatePhoto) {
 $dataDir=Read-Host 'Existing owner-only encrypted local data directory (not cloud-synced)'
 if (-not (Test-Path $dataDir -PathType Container)) {throw 'Protected directory not found'}
 Write-Host 'Confirm exact licensed Qwen model snapshot, offline processing, encrypted volume and restricted OS ACL, consent and retention/deletion policy. No real photos in automatic tests. Unencrypted backup disabled.'
 if ((Read-Host 'Type VERIFIED-PRIVATE only after all checks') -cne 'VERIFIED-PRIVATE') {throw 'Privacy checks not confirmed'}
 $env:STORY_DATA_DIR=(Resolve-Path $dataDir).Path;$env:STORY_PRIVATE_PHOTO_STORAGE_CONFIRMED='1';$env:STORY_LOCAL_CHILD_PHOTO_RIGHTS_CONFIRMED='1';$env:STORY_PRIVATE_CAST_LOCAL_CONFIRMED='1'
 $env:STORY_BIND='127.0.0.1';$env:STORY_PREVIEW='0'; Write-Host 'Private photo story: /private-photo-cast in Studio. Legacy photo-book generation remains disabled.'
 Write-Host 'Optional story generation: install qwen3:4b in a trusted local-only Ollama server (127.0.0.1:11434); confirm offline configuration, no remote models, no external telemetry or prompt logging outside protected storage.'
 if ((Read-Host 'Type VERIFIED-LOCAL-TEXT only after these checks, or Enter to leave story text disabled') -ceq 'VERIFIED-LOCAL-TEXT') { $env:STORY_PRIVATE_STORY_TEXT_CONFIRMED='1' }
 Write-Host 'Optional ElevenLabs: use a protected existing ELEVENLABS_API_KEY environment variable, FFmpeg, and verified existing credits. Only exact approved spoken text is sent; per-story consent and speaker audition required. No key in source or prompts.'
 if ($env:ELEVENLABS_API_KEY -and (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
   if ((Read-Host 'Type VERIFIED-ELEVEN-TEXT to enable opt-in audio, or Enter to leave disabled') -ceq 'VERIFIED-ELEVEN-TEXT') {
     $chars=Read-Host 'Verified total input-character ceiling (check model credit cost and account spending cap; no overage)'
     if ($chars -notmatch '^[0-9]{1,7}$' -or [int]$chars -lt 1 -or [int]$chars -gt 1000000) {throw 'A valid existing-credit ceiling is required'}
     $env:STORY_PRIVATE_ELEVEN_CHAR_CEILING=$chars;$env:STORY_PRIVATE_ELEVEN_TEXT_CONFIRMED='1'
   }
 }
 Write-Host 'Optional motion: preinstall reviewed Wan2.2 TI2V-5B repository, checkpoint, Python environment, protected operator receipt and offline GPU. Configure STORY_PRIVATE_WAN_REPO, REVISION, PYTHON, WEIGHTS, RECEIPT (each prefixed STORY_PRIVATE_WAN_) before launch. Network-isolate Wan inference; no images leave this PC.'
 if ($env:STORY_PRIVATE_WAN_REPO -and $env:STORY_PRIVATE_WAN_REVISION -and $env:STORY_PRIVATE_WAN_PYTHON -and $env:STORY_PRIVATE_WAN_WEIGHTS -and $env:STORY_PRIVATE_WAN_RECEIPT) {
   if ((Read-Host 'Type VERIFIED-WAN-OFFLINE after local GPU, pinned repo, weights, privacy and compute checks, or Enter to leave disabled') -ceq 'VERIFIED-WAN-OFFLINE') {$env:STORY_PRIVATE_WAN_OFFLINE_CONFIRMED='1'}
 }

}
$env:STORY_ENABLE_AI='1';$env:STORY_FREE_PLANS_CONFIRMED='0';$env:STORY_IMAGE_LIMIT=[string]$ImageLimit;$env:STORY_TEXT_LIMIT='1'; if ($PrivatePhoto -and $env:STORY_PRIVATE_STORY_TEXT_CONFIRMED -eq '1') { $env:STORY_TEXT_LIMIT='5' }
$env:HF_HUB_OFFLINE='1';$env:TRANSFORMERS_OFFLINE='1'
Remove-Item Env:STORY_QWEN_MODEL_DIR,Env:STORY_FLUX_MODEL_DIR -ErrorAction SilentlyContinue
if ($Mode -eq 'LOCAL_QWEN') {$env:STORY_QWEN_MODEL_DIR=$model} else {$env:STORY_FLUX_MODEL_DIR=$model}
if ($Pilot) { if (-not $SyntheticReference) {throw "Specify -SyntheticReference with a fictional image"}; & $python quality_pilot.py --mode $Mode --synthetic-reference $SyntheticReference } elseif ($Studio) { & $python studio.py --open-browser } else { & $python server.py --open-browser }
