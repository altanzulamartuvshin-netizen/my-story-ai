# MY STORY AI - Eleven v4 Turbo private operator preview

The fixed 12 captions are extracted from the existing private Hugging Face cartoon.mjs blob 582e1012a4b23f7fba0a2f3ce257abe2824593cd. No child photos or customer input. The server is NOT deployed, and no real ElevenLabs generation is verified. This is not a production service or commercial-rights approval.

## Server command (run only on an existing authorized private Python server)

Python 3.11+; tested Python 3.13.5, websockets 16.0; FFmpeg must be available. Use a dedicated Python environment and install the pinned requirements-eleven-turbo.txt after reviewing it. Configure ELEVENLABS_API_KEY through the server's existing secret mechanism. Never paste it into a browser, chat, source file or Git. Use an explicitly approved voice ID and confirm the account's credits and commercial rights before any paid call.

```
python eleven_turbo_batch.py plan
```

Plan has no network or spend. The 12 captions contain exactly 414 Unicode code points. The local ceiling bounds text sent, not the actual provider credit charge. Do not execute until the full cap is authorized and the server key and voice are verified. Example after approval (the voice environment variable is operator-supplied):

```
python eleven_turbo_batch.py execute --job-dir ./naran-turbo-private --voice-id "$APPROVED_ELEVEN_VOICE_ID" --approve-input-characters 414 --through-scene 1
python eleven_turbo_batch.py status --job-dir ./naran-turbo-private
python eleven_turbo_batch.py export-scene --job-dir ./naran-turbo-private --scene 1
```

Listen to the exported private scene-01.wav. Only if the actual voice and Mongolian pronunciation are acceptable, explicitly attest to that exact recording using its `audition_sha256` from `status`:

```
python eleven_turbo_batch.py approve-audition --job-dir ./naran-turbo-private --audition-sha "$LISTENED_SCENE_01_SHA256"
```

The export and approval cannot trigger another paid request. Approval is bound to the first WAV hash and the immutable job identity (model, story, voice and authorized character ceiling). Without that approval, a request through scenes 2–12 is rejected before any provider call. The default execution limit is now scene 1. The remaining scenes can be requested with the same execute command and --through-scene 12, after the one-time approval. Same private job directory and immutable voice/cap. The attestation records operator approval; it does not independently verify speech semantics, rights or release eligibility. The paid attempt is durably reserved before connecting; an uncertain or failed request blocks further calls for operator reconciliation. Never delete the database merely to retry a charged or uncertain request. Separate jobs are separate authorizations; this is a per-job character guard, not a workspace-wide billing limit.

When all 12 scenes succeed, eleven_turbo_preview.zip contains 12 mono PCM16 24 kHz WAVs, merged 120s narration WAV and receipt. eleven_turbo_preview.msturbo is the one-file import for the existing private Video First narration page. File hashes check integrity, not provider authenticity. The browser has no direct provider API call or secret. The old public TTS path is removed from the active narration page, retained in previous commits for rollback. No release or commercial flags are set. The rendered 2D demonstration is not the final AI illustration style.

## Verification

From this directory, python -m unittest discover -s tests -p 'test_eleven_turbo_batch.py' -v. From web/, node --test *.test.mjs. The test-fixture.msturbo bundled for JavaScript tests is a synthetic sine-wave fixture ONLY, NOT ElevenLabs speech. Python integration tests use a real local WebSocket server with a dummy key and test audio; the provider is simulated. Browser DOM/media runtime, real provider call, live deployment and listening review are not covered. The existing source subset is verified against the remote blob IDs, not a full repository checkout. No new paid API use.

Official API model and protocol: https://elevenlabs.io/docs/overview/models/ ; https://elevenlabs.io/docs/eleven-api/guides/how-to/websockets/realtime-tdd .
