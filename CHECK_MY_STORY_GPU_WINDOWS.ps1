# Read-only hardware inventory; no downloads, credentials or private files.
$ErrorActionPreference='Continue'
Write-Host 'My Story AI: local hardware preflight (no inference, no network calls)'
$gpu = Get-Command nvidia-smi -ErrorAction SilentlyContinue
if ($gpu) {
 & $gpu.Source --query-gpu=name,memory.total,memory.free --format=csv,noheader,nounits
} else {
 Write-Host 'NVIDIA CUDA GPU not detected via nvidia-smi.'
 Get-CimInstance Win32_VideoController | Select-Object Name | Format-Table -AutoSize
 Write-Host 'Windows WMI does not reliably report VRAM above 4 GB. Check Task Manager > Performance > GPU > Dedicated GPU memory.'
}
foreach ($name in @('python','ollama','ffmpeg','ffprobe','git')) {
  $tool = Get-Command $name -ErrorAction SilentlyContinue
  Write-Host "$name installed: $([bool]$tool)"
}
Write-Host 'For full readiness after configuring local models, run: python private_story_preflight.py --check-local-ollama'
Write-Host 'No actual generation or credit usage occurred. Do not send credentials, personal photos or model storage paths with the report.'
