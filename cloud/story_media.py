"""Offline assembly for trusted local assets. No model downloads or placeholder video."""
import subprocess
from html import escape
from pathlib import Path
from vendor.storia.subtitles import SubtitleBuilder, SubtitleCue


def captions(book, timings, directory):
    pages = book["pages"]
    if len(pages) != 12 or len(timings) != len(pages):
        raise ValueError("PAGE_COUNT")
    cues = []
    previous = 0
    for page, (start, end) in zip(pages, timings):
        if not previous <= start < end <= 86400 or round(end*1000) <= round(start*1000):
            raise ValueError("INVALID_TIMING")
        cues.append(SubtitleCue(start, end, escape(" ".join(page["narration"].split()))))
        previous = end
    builder = SubtitleBuilder()
    return (builder.export_srt(cues, directory / "story.srt"),
            builder.export_vtt(cues, directory / "story.vtt"))


def assemble(directory: Path):
    """Mux supplied video and ElevenLabs track in an isolated job directory."""
    subprocess.run(["ffmpeg", "-nostdin", "-v", "error", "-n",
                    "-i", "video.mp4", "-i", "voice.mp3", "-i", "story.srt",
                    "-map", "0:v:0", "-map", "1:a:0", "-map", "2:s:0",
                    "-c:v", "copy", "-c:a", "aac", "-ar", "48000",
                    "-c:s", "mov_text", "-movflags", "+faststart", "book.mp4"],
                   cwd=directory, check=True, timeout=180)
    return directory / "book.mp4"
