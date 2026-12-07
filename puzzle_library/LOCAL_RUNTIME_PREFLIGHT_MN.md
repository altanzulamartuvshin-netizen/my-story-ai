# Local runtime preflight

Ollama /api/tags and ComfyUI /object_info are checked on loopback before requests and usage reservations. No automatic model downloads, fallback or inference in preflight. A configuration probe does not establish real inference or quality.

From the repository root:

```bash
python -m unittest puzzle_library.test_local_runtime_preflight -v
python -m puzzle_library.local_runtime_preflight --manifest /private/msai-api-manifest.json
```

Use reviewed API exports only. Missing service, schema or weights: BLOCKED. Existing W08/W09 and owner approval gates remain. Real GPU, installed weight hash verification, browser E2E, multi-character and full-book release are not verified. This commit recovers the four exact source blobs from the interrupted previous operation; no new model call.
