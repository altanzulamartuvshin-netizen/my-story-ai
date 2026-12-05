from pathlib import Path
import os
import font_licenses
from reportlab.pdfgen import canvas
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.lib.units import mm
from PIL import Image

FONT='StoryBody'; BOLD='StoryHeading'
FONT_PATH=''  # path of the registered body font; print preflight uses it for license classification
def fonts():
    global FONT_PATH
    if FONT in pdfmetrics.getRegisteredFontNames(): return
    override=(os.getenv('STORY_FONT',''),os.getenv('STORY_BOLD_FONT',''))
    if any(override) and not all(override):raise RuntimeError('Both STORY_FONT and STORY_BOLD_FONT are required')
    bundled=(str(font_licenses.ROOT/'DejaVuSans.ttf'),str(font_licenses.ROOT/'DejaVuSans-Bold.ttf'))
    if not any(override) and not all(font_licenses.inspect(p) for p in bundled):raise RuntimeError('Bundled font or license integrity check failed')
    pairs=[override] if any(override) else [bundled]
    for a,b in pairs:
        if a and b and Path(a).is_file() and Path(b).is_file():
            pdfmetrics.registerFont(TTFont(FONT,a)); pdfmetrics.registerFont(TTFont(BOLD,b)); FONT_PATH=a; return
    raise RuntimeError('Set STORY_FONT and STORY_BOLD_FONT to local Cyrillic-capable TTF fonts.')

def font_paths():
    fonts()
    return [os.fsdecode(pdfmetrics.getFont(name).face.filename) for name in (FONT,BOLD)]

def wrap(text,font,size,width):
    lines=[]; line=''
    for word in text.split():
        if pdfmetrics.stringWidth(word,font,size)>width: raise ValueError('Overlong word in story')
        new=(line+' '+word).strip()
        if pdfmetrics.stringWidth(new,font,size)>width: lines.append(line); line=word
        else: line=new
    if line: lines.append(line)
    return lines

def text(c,t,y,font,size,width,limit):
    lines=wrap(t,font,size,width)
    while len(lines)>limit and size>15:
        size-=1; lines=wrap(t,font,size,width)
    if len(lines)>limit: raise ValueError('PDF text does not fit')
    c.setFillColor(HexColor('#254b4b')); c.setFont(font,size)
    for i,line in enumerate(lines): c.drawCentredString(297.64,y-i*size*1.28,line)

def render(plan,cover,scenes,out,mode):
    preview = mode == 'BOOK_PREVIEW'
    if len(scenes) not in ((2,) if preview else (9, 12)) or len(scenes) != len(plan['pages']): raise ValueError('Scene image and caption counts do not match')
    fonts(); w=h=210*mm
    c=canvas.Canvas(str(out),pagesize=(w,h),pageCompression=1); c.setTitle(plan['title']); c.setAuthor('MY STORY AI')
    for i,(img,caption) in enumerate([(cover,plan['title'])]+[(p,s['text']) for p,s in zip(scenes,plan['pages'])]):
        c.setFillColor(HexColor('#fff9ef')); c.rect(0,0,w,h,fill=1,stroke=0)
        c.setFillColor(HexColor('#547b74')); c.setFont(FONT,10); c.drawCentredString(w/2,h-23,'МИНИЙ ХҮҮХЭД — МИНИЙ ҮЛГЭР')
        with Image.open(img) as im:
            picture=ImageOps_fit(im, side=512 if preview else 1024)
            c.drawImage(ImageReader(picture),76,126,443,443,mask='auto')
        if preview:
            c.saveState()
            c.setFillColor(HexColor('#254b4b'))
            c.setFillAlpha(0.7)
            c.setFont(BOLD, 20)
            c.translate(w/2, h/2)
            c.rotate(30)
            c.drawCentredString(0, 0, 'УРЬДЧИЛСАН ХУВИЛБАР')
            c.restoreState()
        # image ends at 569, below header baseline 572
        text(c,caption,102,BOLD if i==0 else FONT,25 if i==0 else 19,w-75,3)
        c.setFont(FONT,9); c.setFillColor(HexColor('#65827c')); c.drawString(25,15,'DEMO FIXTURE — AI зураг биш' if mode=='DEMO_FIXTURE' else 'MY STORY AI — '+mode); c.drawRightString(w-25,15,f'{i+1} / {len(scenes)+1}'); c.showPage()
    c.save()
def ImageOps_fit(im, side=1024):
    from PIL import ImageOps
    return ImageOps.fit(im.convert('RGB'),(side,side),method=Image.Resampling.LANCZOS)
