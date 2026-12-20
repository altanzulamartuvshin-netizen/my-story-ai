# Private audio processor

Build on Linux amd64 with docker build -f Dockerfile.audio -t story-audio:v6 .
Use a private network behind HTTPS and an authenticated studio backend. Supply STORY_AUDIO_TOKEN (random, at least 32 characters) via server secret injection. Do not put this token in browser code. Limit request size to 2.1 MB and apply a read timeout and rate limit at the proxy. Port 8791. No public storage, voice provider, billing or automatic publication.

POST /v6/audio with Authorization Bearer and JSON. Use {"op":"text","text":"Би 2 туулай харлаа."} before final dialogue review. For prepare, send op=prepare and wav=base64 of 24 kHz mono PCM16 WAV (0.4–30 seconds). Listen to the returned WAV before approving it. Target -18 LUFS, capped gain and sample peaks. For op=cues send the exact approved WAV. Store spec under the string film line ID. Gaps mean X. VAD uses a 16 kHz copy. Short or unclear speech may require manual cues. The server does not determine identity or grant approval.

Run python audio_smoke.py spoken.wav with STORY_AUDIO_TOKEN and STORY_AUDIO_URL set. Use HTTPS off host. For a co-located renderer with the same audio dependencies, film3d_full_audio.compile_with_v6 returns receipt, mixed WAV and the complete cue map. Existing private preview gates remain. Disable routing and revert to manual cues for rollback.

MIT upstream notices remain in the image. Keep them when distributing. Oron text only, no TTS weights.
- https://github.com/btseee/oron-tts/tree/494c3940518cf2246fec5833b45da1a78acd7f03
- https://github.com/DanielSWolf/rhubarb-lip-sync/releases/tag/v1.14.0
- https://github.com/snakers4/silero-vad
- https://github.com/csteinmetz1/pyloudnorm
