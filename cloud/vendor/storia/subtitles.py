"""MIT ShevonRuzen, subtitle_builder.py, adapted to standard library."""
from pathlib import Path
from typing import NamedTuple


class SubtitleCue(NamedTuple):
    start: float
    end: float
    text: str


class SubtitleBuilder:
    def export_srt(self, cues: list[SubtitleCue], output_path: Path) -> Path:
        """Export subtitle cues to SubRip (.srt) format."""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        lines: list[str] = []
        for idx, cue in enumerate(cues, start=1):
            start_srt = self._format_timestamp_srt(cue.start)
            end_srt = self._format_timestamp_srt(cue.end)
            lines.append(f"{idx}\n{start_srt} --> {end_srt}\n{cue.text}\n")

        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    def export_vtt(self, cues: list[SubtitleCue], output_path: Path) -> Path:
        """Export subtitle cues to WebVTT (.vtt) format for web players."""
        output_path.parent.mkdir(parents=True, exist_ok=True)

        lines: list[str] = ["WEBVTT", ""]
        for idx, cue in enumerate(cues, start=1):
            start_vtt = self._format_timestamp_vtt(cue.start)
            end_vtt = self._format_timestamp_vtt(cue.end)
            lines.append(f"{idx}\n{start_vtt} --> {end_vtt}\n{cue.text}\n")

        output_path.write_text("\n".join(lines), encoding="utf-8")
        return output_path

    @staticmethod
    def _format_timestamp_srt(seconds: float) -> str:
        """Format seconds to HH:MM:SS,mmm (SRT style)."""
        seconds, millis = divmod(round(seconds * 1000), 1000)
        hours, rem = divmod(seconds, 3600)
        minutes, secs = divmod(rem, 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"

    @staticmethod
    def _format_timestamp_vtt(seconds: float) -> str:
        """Format seconds to HH:MM:SS.mmm (VTT style)."""
        seconds, millis = divmod(round(seconds * 1000), 1000)
        hours, rem = divmod(seconds, 3600)
        minutes, secs = divmod(rem, 60)
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"
