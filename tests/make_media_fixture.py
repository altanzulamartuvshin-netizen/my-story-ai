"""Generate a clearly labelled synthetic motion/tonal test from the existing fictional EPUB."""
import argparse
import io
import json
import math
import struct
import subprocess
import wave
import zipfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
from studio_media import assemble, sha256


def run(book, directory):
    directory.mkdir(exist_ok=False, parents=True)
    src=directory/'inputs';src.mkdir();pages=[]
    with zipfile.ZipFile(book) as z:
        for i in range(13):
            stem=f'page-{i:02}'
            with Image.open(io.BytesIO(z.read(f'EPUB/image-{i:02}.jpg'))) as im:
                im.thumbnail((610,610));canvas=Image.new('RGB',(1280,720),'#152b2c')
                canvas.paste(im,((1280-im.width)//2,(720-im.height)//2))
            draw=ImageDraw.Draw(canvas)
            draw.rectangle((0,0,1280,40),fill='#132d36')
            draw.text((20,10),f'MY STORY AI | TECHNICAL TEST | {i+1:02}/13 | NO REAL NARRATION',fill='white',font=ImageFont.load_default(size=18))
            image=src/(stem+'.png');canvas.save(image)
            wav=src/(stem+'.wav');mp4=src/(stem+'.mp4')
            with wave.open(str(wav),'wb') as w:
                w.setparams((1,2,24000,0,'NONE','not compressed'))
                pcm=bytearray()
                for j in range(24000):
                    t=j/24000;envelope=max(0,1-abs(t-0.12)/0.12)
                    pcm+=struct.pack('<h',int(1500*envelope*math.sin(2*math.pi*(380+i*15)*t)))
                w.writeframes(pcm)
            subprocess.run(['ffmpeg','-nostdin','-v','error','-n','-loop','1','-i',str(image),'-vf',"zoompan=z='1+0.0007*on':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d=24:s=1280x720:fps=24",'-frames:v','24','-an','-c:v','libx264','-preset','veryfast','-threads','2','-pix_fmt','yuv420p',str(mp4)],check=True)
            image.unlink()
            pages.append({'page':i,'audio_sha256':sha256(wav),'video_sha256':sha256(mp4)})
    manifest={'schema':1,'mode':'SYNTHETIC_TEST','package_id':'animation','book_sha256':sha256(book),'pages':pages}
    (directory/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
    return assemble(book,src,manifest,directory/'output')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('book',type=Path);p.add_argument('directory',type=Path);a=p.parse_args();print(json.dumps(run(a.book,a.directory),indent=2))
