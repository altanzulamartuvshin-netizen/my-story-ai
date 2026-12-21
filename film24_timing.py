"""Audit packet timestamps even when two exports have identical stream hashes."""
from fractions import Fraction
from pathlib import Path
import json
import subprocess


def timeline(probe, frames):
    streams = probe['streams']
    if [s['codec_name'] for s in streams] != ['h264','aac','mov_text']:
        raise ValueError('expected exactly video, audio, subtitles')
    if type(frames) is not int or not 0 < frames <= 24*360:
        raise ValueError('invalid frame count')
    clocks = [Fraction(s['time_base']) for s in streams]
    tracks = [[], [], []]
    for packet in probe['packets']:
        i = packet['stream_index']
        if i not in (0,1,2):
            raise ValueError('unexpected stream')
        units = clocks[i]
        pts = int(packet['pts'])*units
        duration = int(packet['duration'])*units
        if duration <= 0:
            raise ValueError('nonpositive packet duration')
        tracks[i].append((pts,duration))
    # B frames may arrive out of presentation order.
    video, audio, subtitles = tracks
    if len(video)!=frames or any(start != Fraction(i,24) or length != Fraction(1,24)
        for i,(start,length) in enumerate(sorted(video))):
        raise ValueError('missing, repeated or off-grid video frame')
    if not audio or not subtitles:
        raise ValueError('empty track')
    if audio[0][0] > 0 or audio[0][0] < Fraction(-2048,48000):
        raise ValueError('unexpected AAC priming')
    for a,b in zip(audio,audio[1:]):
        if a[0]+a[1]!=b[0]:
            raise ValueError('audio gap or overlap')
    if abs(sum(audio[-1])-Fraction(frames,24))>Fraction(1,48000):
        raise ValueError('audio end mismatch')
    if any(t<0 or t+d>Fraction(frames,24) for t,d in subtitles):
        raise ValueError('subtitle outside movie')
    if any(sum(a)>b[0] for a,b in zip(subtitles,subtitles[1:])):
        raise ValueError('overlapping subtitle packets')
    return audio, subtitles


def inspect(path,frames):
    cmd=['ffprobe','-v','error','-of','json','-show_entries',
         'stream=codec_name,time_base:packet=stream_index,pts,duration',str(path)]
    return timeline(json.loads(subprocess.check_output(cmd)),frames)


def check_pair(base,patch,frames):
    source=inspect(base,frames)
    if source!=inspect(patch,frames):
        raise ValueError('audio or subtitle timing changed')
    return dict(video_frames=frames,audio_packets=len(source[0]),
                subtitle_packets=len(source[1]),fps=24,release_allowed=False)


if __name__=='__main__':
    import sys
    print(json.dumps(check_pair(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]))))
