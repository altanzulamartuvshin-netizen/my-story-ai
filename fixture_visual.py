"""Procedural illustration fixtures. No generative model, likeness, or clinical/visual acceptance.
Style plates share one character, outfit, toy, pose and event. Only the finish changes.
"""
import io, math, random
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageChops

def _style_of(prompt, styles):
    if 'STYLE_A_CLEAR_2D' in prompt: return 'A'
    if 'STYLE_C_WARM_3D' in prompt: return 'C'
    if 'STYLE_B_SOFT_WATERCOLOR' in prompt: return 'B'
    return next((s for s,v in (styles or {}).items() if v and v in prompt),'B')

def _paper(size):
    rnd=random.Random(11)
    im=Image.new('RGB', size, '#f3e4cf')
    px=im.load()
    w,h=size
    for y in range(0,h,3):
        for x in range(0,w,3):
            v=236+rnd.randint(-14,10)
            col=(v, max(0,v-10), max(0,v-24))
            for dy in range(3):
                yy=y+dy
                if yy>=h: break
                for dx in range(3):
                    xx=x+dx
                    if xx<w: px[xx,yy]=col
    return im

def finish(im, style):
    if style=='A':
        edge=im.filter(ImageFilter.FIND_EDGES).convert('RGB')
        im=ImageEnhance.Sharpness(im).enhance(2.5)
        im=Image.blend(im, edge, 0.20)
        return ImageEnhance.Color(im).enhance(1.28)
    if style=='B':
        soft=Image.blend(im, _paper(im.size), 0.16).filter(ImageFilter.GaussianBlur(1.15))
        return ImageEnhance.Color(soft).enhance(0.84)
    grad=Image.new('L',(1,im.height))
    grad.putdata([int(188+46*math.sin(y/150.0)) for y in range(im.height)])
    grad=grad.resize(im.size)
    shaded=ImageChops.multiply(im, Image.merge('RGB',(grad,grad,grad)))
    return ImageEnhance.Contrast(shaded).enhance(1.18)

def art(prompt,styles):
    style=_style_of(prompt, styles)
    im=Image.new('RGB',(1024,1024),'#f7e7d0');d=ImageDraw.Draw(im)
    wall,window,wood,teal='#f7e7d0','#d5ebe3','#e2b184','#2f7f86'
    p=prompt.lower();master='master portrait' in p;angle='three-quarter view' in p or '45-degree' in p
    scenes=['child begins favorite activity','child pauses near difficult object','child names a feeling','caregiver sits nearby','child asks caregiver','child and caregiver try','child tries again','caregiver offers a choice','child smiles gently','child takes a quiet pause','child stands and reaches','child shows the result']
    idx=next((i+1 for i,x in enumerate(scenes) if x in p),0)
    cover='cozy setting' in p
    if master or angle:
        d.ellipse((260,130,764,634),fill=window);d.ellipse((330,840,694,910),fill='#dfcbb4')
    else:
        d.rectangle((0,0,1024,700),fill=wall);d.rectangle((0,700,1024,1024),fill='#e8c7a4')
        d.rounded_rectangle((720,88,960,388),24,fill='#b58d65');d.rounded_rectangle((739,107,941,369),15,fill=window);d.line((840,108,840,368),fill='#fff7df',width=9);d.line((740,240,940,240),fill='#fff7df',width=9)
        d.ellipse((60,835,960,1000),fill='#d1a681');d.rounded_rectangle((64,95,342,222),18,fill='#fff7e7');d.rectangle((88,120,318,194),fill='#e8cda0');d.ellipse((120,130,171,181),fill='#e6a457');d.polygon([(186,181),(227,126),(282,181)],fill='#7faca2')
    def person(x,y,s,adult=False,emotion='smile',reach=False,raise_hand=False,turn=False,coat_override=None):
        def box(a,b,c,e):return (int(x+a*s),int(y+b*s),int(x+c*s),int(y+e*s))
        def ell(a,b,c,e,fill):d.ellipse(box(a,b,c,e),fill=fill)
        def rnd(a,b,c,e,r,fill):d.rounded_rectangle(box(a,b,c,e),radius=max(1,int(r*s)),fill=fill)
        skin='#f2c49f';hair='#473934';coat=coat_override or ('#9a6d8f' if adult else teal);pants='#546d73' if adult else '#344c65'
        ell(-118,320,118,351,'#c2a58e')
        rnd(-84,170,-12,322,24,pants);rnd(12,170,84,322,24,pants);rnd(-91,297,-12,333,14,'#725143');rnd(12,297,91,333,14,'#725143')
        rnd(-112,72,112,235,40,coat)
        rnd(-142,90,-90,215,25,coat);ell(-144,194,-90,243,skin)
        if reach or raise_hand:
            endx=175;endy=48 if raise_hand else 160
            d.line([(int(x+95*s),int(y+112*s)),(int(x+endx*s),int(y+endy*s))],fill=coat,width=max(1,int(46*s)));ell(endx-25,endy-25,endx+25,endy+25,skin)
        else:rnd(90,90,142,215,25,coat);ell(90,194,144,243,skin)
        ell(-146,-163,146,116,hair);ell(-119,-116,119,105,skin)
        d.pieslice(box(-124,-161,124,72),180,360,fill=hair);ell(-118,-70,-96,24,hair);ell(95,-70,117,24,hair)
        # Same curls on every style. Finish, not identity, is what changes.
        for cx,cy,r in ((-78,-132,22),(-30,-158,20),(28,-158,20),(76,-132,22),(-108,-88,16),(104,-88,16)):
            ell(cx-r,cy-r,cx+r,cy+r,hair)
        shift=19 if turn else 0
        for eye in (-44,44):ell(eye+shift-9,-7,eye+shift+9,13,'#413833')
        ell(-85,28,-56,44,'#e6a48f');ell(56,28,85,44,'#e6a48f')
        if emotion=='sad':d.arc(box(-28,36,28,78),190,350,fill='#9a5546',width=max(2,int(5*s)))
        elif emotion=='talk':ell(-15,33,15,58,'#925346')
        elif emotion=='thoughtful':d.line((int(x-19*s),int(y+46*s),int(x+19*s),int(y+46*s)),fill='#9a5546',width=max(2,int(4*s)))
        else:d.arc(box(-30,12,30,65),5,175,fill='#9a5546',width=max(2,int(5*s)))
        if not adult:rnd(-102,91,102,127,14,'#efbd55');rnd(49,111,86,190,10,'#efbd55')
    if master or angle:
        person(512,390,1.29,turn=angle,reach=angle)
    else:
        emotion={2:'sad',3:'talk',5:'talk',7:'thoughtful',8:'thoughtful'}.get(idx,'smile')
        with_adult=cover or idx in (4,5,6,8,9,12)
        cx=315 if with_adult else 440;cy={3:394,10:495,11:405}.get(idx,431)
        person(cx,cy,1.05,emotion=emotion,reach=idx in (1,5,6,7,9,11,12),raise_hand=idx in (3,12))
        if with_adult:person(733,345,1.25,adult=True,emotion='talk' if idx in (4,8) else 'smile',reach=idx in (6,8),turn=True)
        if idx in (0,1,2,5,6,7,9,11,12):
            d.rounded_rectangle((124,720,900,795),28,fill=wood);d.rounded_rectangle((150,785,188,950),9,fill='#b88964');d.rounded_rectangle((836,785,874,950),9,fill='#b88964')
            if 'усны сав' in prompt or 'цэцэг' in prompt:
                d.polygon([(500,700),(555,700),(545,756),(512,756)],fill='#ba765b');d.line((528,702,528,640),fill='#65906d',width=12);d.ellipse((488,610,562,670),fill='#e9aa54');d.ellipse((513,630,540,656),fill='#fff0b6');d.rounded_rectangle((625,691,705,751),16,fill='#86afb0');d.arc((690,680,750,748),250,110,fill='#65989c',width=12)
            elif 'тоглоом' in prompt:
                for j in range(4):
                    xx=510+j*54;yy=690+(j%2)*18;d.rounded_rectangle((xx,yy,xx+46,yy+46),8,fill=['#d67d6e','#8bb2a6','#e6ba66','#9c95c2'][j]);d.ellipse((xx+15,yy-9,xx+32,yy+8),fill=['#d67d6e','#8bb2a6','#e6ba66','#9c95c2'][j])
            else:
                d.polygon([(440,684),(650,669),(709,748),(487,764)],fill='#fff9ef');d.line((510,728,545,696,595,723),fill='#87a99a',width=8)
                if idx!=2:d.line((655,714,716,672),fill='#d27d61',width=13);d.polygon([(716,672),(724,660),(730,677)],fill='#bd9871')
                else:d.line((647,733,676,714),fill='#d27d61',width=13);d.line((693,702,720,685),fill='#d27d61',width=13)
        elif idx==8:
            d.rounded_rectangle((405,753,620,865),18,fill='#d4b58e');d.rounded_rectangle((450,721,575,760),16,fill='#f9e5c7')
        # Optional generic supporting character on the single planned scene only.
        if 'cast_pilot_' in p:
            import re
            match=re.search(r'cast_pilot_([a-z]+)\b',p)
            role=match.group(1) if match else ''
            if role in ('cat','dog','rabbit'):
                fur='#ad805f'; x,y=130,870
                d.ellipse((x-42,y-12,x+55,y+65),fill=fur)
                if role=='rabbit':
                    d.ellipse((x-32,y-85,x-9,y-20),fill=fur);d.ellipse((x+6,y-85,x+28,y-20),fill=fur)
                elif role=='cat':
                    d.polygon([(x-38,y-18),(x-31,y-61),(x-2,y-35)],fill=fur);d.polygon([(x+5,y-35),(x+35,y-61),(x+40,y-18)],fill=fur)
                else:
                    d.ellipse((x-58,y-43,x-20,y+14),fill='#886049');d.ellipse((x+20,y-43,x+58,y+14),fill='#886049')
                d.ellipse((x-39,y-43,x+39,y+22),fill=fur)
                for ex in (-16,16):d.ellipse((x+ex-4,y-18,x+ex+4,y-10),fill='#493329')
                d.ellipse((x-5,y-4,x+5,y+5),fill='#493329')
            elif role in ('mother','father','sister','brother','grandmother','grandfather','friend'):
                person(106,742,.44,adult=role in ('mother','father','grandmother','grandfather'),coat_override='#b47642',turn=True)
    im=finish(im, style)
    b=io.BytesIO();im.save(b,'PNG');return b.getvalue()
