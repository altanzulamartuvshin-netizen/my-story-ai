"""Private five-second shot only. Mux the corresponding mix and check decoded A/V."""
import json
import sys
import subprocess as sp
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from PIL import Image
from film24_alignment import estimate
from film24_dialogue import assemble
from film24_export import sha
from film24_timing import inspect


def inputs(root):
    def read(name):
        return json.loads((root/name).read_bytes())
    plan=read('plan.json')
    motion,pcm,receipt=assemble(plan,read('draft_lines.json'),root/'voices')
    binding=read('mix.json')
    if binding['pcm']!=receipt['pcm_sha256'] or binding['mix']!=sha(root/'mix.f32'):
        raise ValueError('source mix changed')
    if len(motion)*16000!=(root/'mix.f32').stat().st_size:
        raise ValueError('source length')
    if binding['sub']!=sha(root/'mn.ass'):
        raise ValueError('subtitles changed')
    shot=plan['shots'][1]
    start=plan['shots'][0]['frames']
    if (shot['action'],shot['frames'],len(shot['lines']))!=('want',120,1):
        raise ValueError('wrong shot')
    voice=shot['lines'][0]
    if start!=96 or (voice['role'],voice['id'],voice['start'],voice['end'])!=('girl',1,14,94):
        raise ValueError('wrong voice')
    if not any(row.startswith("Dialogue: 0,0:00:05.42,0:00:07.17,Default,") and
               row.endswith(',,Мөнхнаран: '+voice['text'])
               for row in (root/'mn.ass').read_text(encoding='utf-8').splitlines()):
        raise ValueError('shot subtitle mismatch')
    return start,voice,np.frombuffer(pcm,dtype='<i2')[(start+voice['start'])*1000:
                    (start+voice['end'])*1000].astype(float)/32768


def validate_frames(folder):
    hashes=set()
    size=None
    for i in range(1,121):
        image=folder/f'{i:04d}.png'
        if image.is_symlink() or not image.is_file():
            raise ValueError(f'missing local frame {i}')
        with Image.open(image) as im:
            if im.format!='PNG' or im.mode!='RGB' or im.size not in [(960,540),(1920,1080)]:
                raise ValueError('invalid frame type')
            if size and im.size!=size:
                raise ValueError('mixed resolutions')
            size=im.size
            im.verify()
        digest=sha(image)
        if digest in hashes:
            raise ValueError('repeated image')
        hashes.add(digest)
    if (folder/'0121.png').exists():
        raise ValueError('extra frame')
    return size


def subtitle(text):
    if any(c in text for c in '\r\n<>\\{}'):
        raise ValueError('unexpected subtitle markup')
    return '1\n00:00:01,420 --> 00:00:03,170\nМөнхнаран: '+text+'\n\n'


def export(root,folder,dest):
    if dest.suffix!='.mp4' or dest.exists() or dest.is_symlink():
        raise ValueError('new .mp4 only')
    start,line,pcm=inputs(root)
    size=validate_frames(folder)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        clip=Path(tmp)/'draft.mp4'
        sub=Path(tmp)/'mn.srt'
        sub.write_text(subtitle(line['text']),encoding='utf-8')
        sp.run(['ffmpeg','-n','-nostdin','-loglevel','error','-framerate','24','-start_number','1',
            '-i',str(folder/'%04d.png'),'-f','f32le','-ar','48000','-ac','2','-ss',str(start/24),
            '-t','5','-i',str(root/'mix.f32'),'-i',str(sub),'-map','0:v','-map','1:a','-map','2:s',
            '-c:v','libx264','-threads','5','-crf','15','-pix_fmt','yuv420p','-c:a','aac','-b:a','192k',
            '-c:s','mov_text','-metadata:s:s:0','language=mon','-metadata:s:a:0','language=mon',
            '-movflags','+faststart',str(clip)],check=True)
        audio,subs=inspect(clip,120)
        sp.run(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(clip),'-map','0:v','-f','null','-'],check=True)
        decoded=sp.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(clip),
                            '-map','0:a','-ar','24000','-ac','1','-f','f32le','-'])
        v=estimate(pcm,np.frombuffer(decoded,dtype='<f4'),line['start']*1000)
        if v['review']:
            raise ValueError('audio alignment requires review')
        # Same filesystem, exclusive creation. Never replace an older version.
        dest.hardlink_to(clip)
    return dict(sha256=sha(dest),size=size,frames=120,fps=24,audio_packets=len(audio),
                subtitle_packets=len(subs),waveform=v,release_allowed=False,needs_human_review=True)


if __name__=='__main__':
    print(json.dumps(export(*map(Path,sys.argv[1:]))))
