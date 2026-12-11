# Private server-side delivery for the fixed Naran demo

Requires the previously tested `eleven_turbo_batch.py`, its immutable story fixture,
Python 3.11+, FFmpeg and ffprobe. No new dependency, API call or browser recorder.
This is a fixed fictional vector-demo preview, NOT an AI likeness or a saleable book.

After an authorized Turbo batch finishes all 12 recordings and the operator has
checked the voice, run on the same private server/job directory:

```
python eleven_turbo_delivery.py --job-dir ./naran-turbo-private \
  --video /private/path/NARAN_120S_24FPS_DEMO.mp4 \
  --book /private/path/NARAN_120S_VIDEO_BOOK.html
```

Use the exact already-verified source assets; do not substitute customer photos,
another book or arbitrary MP4/HTML. Output `naran_delivery_preview.zip` contains
reader.html, narrated.html, narration.wav, movie.mp4, receipt.json. No existing
output is overwritten. The completed job ledger is checked; the media input bytes
are pinned by SHA-256. Existing music is ducked during narration with FFmpeg; video
is stream-copied and its bitstream SHA-256 is checked before and after. The exported
MP4 must contain 120 seconds at 24 fps (2880 frames), 1920x1080 H264 and 120-second
24 kHz mono AAC. The audio is synchronized to the existing 10-second scene schedule.
The narration and reader are generated from the same complete ledger. A standalone
HTML preview contains the WAV and page-follow behavior; browser runtime is untested.

This module does not start, authorize or retry any provider request. It cannot prove
provider authenticity or speech semantics from a local ledger. Commercial rights,
semantic verification and release flags always remain false. No production or paid
resource is created. The previous source movie and HTML are separate owner files.

## Verification

`python -m unittest discover -s tests -p 'test_eleven_turbo*.py' -v`

Observed 21 Python tests passing (14 prior batch tests, 7 delivery tests), including
actual local WebSocket test fixtures. Actual existing Naran 120-second video processed
using 12 synthetic sine-wave clips only: 3.489 seconds assembly, all frames decoded
without error, 13 book images preserved and 12 captions matched, audio embedded in
HTML exactly matches exported narration WAV. The actual Eleven v4 Turbo call is not
run: server API key, approved voice, credit ceiling and authorized backend are missing.
