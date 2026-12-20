import io
import wave
import pytest
from film3d_contract import digest, viseme_frames_for_pcm

def test_native_viseme_rates():
    buf = io.BytesIO()
    with wave.open(buf, "wb") as out:
        out.setparams((1, 2, 24000, 0, "NONE", "not compressed"))
        out.writeframes(bytes(48000))
    pcm = buf.getvalue()
    spec = dict(schema=1, method="qa_fixture", audio_sha256=digest(pcm),
                mouthCues=[dict(start=0, end=.5, value="A"),
                           dict(start=.5, end=1, value="D")])
    for rate in (8, 24, 30):
        frames = viseme_frames_for_pcm(spec, pcm, rate, fps=rate)
        assert frames == ["A"] * (rate//2) + ["D"] * (rate//2)
    assert len(viseme_frames_for_pcm(spec, pcm, 8)) == 8
    with pytest.raises(ValueError):
        viseme_frames_for_pcm(spec, pcm, 8, fps=24)
    with pytest.raises(ValueError):
        viseme_frames_for_pcm(spec, pcm, 24, fps=True)
