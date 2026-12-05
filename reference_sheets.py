"""Deterministic offline contact sheets from approved fictional illustrations.

No image generation model. Pixel guards cannot establish semantic legibility;
human review of the exact 511px wire sheet is a separate required record.
"""
import hashlib
import io
import math
import threading
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
import font_licenses
import providers
import visual_continuity as vc

SIZE=1024
MIN_PANEL_EDGE=128
MIN_FOCUS_EDGE=64
CACHE_LOCK=threading.RLock()


def sha(raw):return hashlib.sha256(raw).hexdigest()


def plan(panels,missing,*,max_slots=4):
    if not isinstance(panels,list) or len(panels)>80:vc.fail('bounded sheet panels required')
    result=[]
    for first in range(0,len(panels),2):
        group=panels[first:first+2];layout=[]
        for n,panel in enumerate(group):
            vc.fields(panel,'entity_ids asset_key source_sha256 source_size crop focus_box approval_scope')
            if (not vc.ids(panel['entity_ids']) or not isinstance(panel['source_sha256'],str) or not vc.HASH.fullmatch(panel['source_sha256'])
                    or not isinstance(panel['asset_key'],str) or not vc.IDENTIFIER.fullmatch(panel['asset_key'])):vc.fail('sheet source identity')
            dims=panel['source_size']
            if not isinstance(dims,list) or len(dims)!=2 or any(type(v) is not int or not 64<=v<=8192 for v in dims):vc.fail('source dimensions')
            crop=panel['crop']
            if not isinstance(crop,list) or len(crop)!=4 or any(type(v) is not int for v in crop) or not 0<=crop[0]<crop[2]<=dims[0] or not 0<=crop[1]<crop[3]<=dims[1]:vc.fail('explicit source crop')
            if panel['approval_scope'] not in ('OPERATOR_APPROVED_REFERENCE','HISTORICAL_OWNER_APPROVED_MASTER_ANGLE'):vc.fail('unapproved source may not be rendered')
            width=(SIZE-48)//len(group);left=16+n*width;available=(width-16, SIZE-88)
            scale=min(available[0]/(crop[2]-crop[0]),available[1]/(crop[3]-crop[1]))
            w,h=int((crop[2]-crop[0])*scale),int((crop[3]-crop[1])*scale)
            box=[left+(available[0]-w)//2,48+(available[1]-h)//2,left+(available[0]-w)//2+w,48+(available[1]-h)//2+h]
            wire=[int(v*511/SIZE) for v in box]
            blocks=[]
            if min(crop[2]-crop[0],crop[3]-crop[1])<128:blocks.append('INSUFFICIENT_SOURCE_DETAIL')
            if min(wire[2]-wire[0],wire[3]-wire[1])<MIN_PANEL_EDGE:blocks.append('PANEL_TOO_SMALL_AT_511')
            focus=panel['focus_box']
            if focus is not None:
                if not isinstance(focus,list) or len(focus)!=4 or any(type(v) is not int for v in focus) or not crop[0]<=focus[0]<focus[2]<=crop[2] or not crop[1]<=focus[1]<focus[3]<=crop[3]:vc.fail('focus must be inside source crop')
                if min(focus[2]-focus[0],focus[3]-focus[1])*scale*511/SIZE<MIN_FOCUS_EDGE:blocks.append('CRITICAL_DETAIL_TOO_SMALL_AT_511')
            layout.append(dict(panel,box=box,wire_box=wire,technical_blockers=blocks))
        spec={'version':1,'size':[SIZE,SIZE],'provider_size':[511,511],'panels':layout}
        result.append(spec|{'sheet_id':vc.digest(spec),'technical_blockers':sorted({b for p in layout for b in p['technical_blockers']})})
    blockers=['MISSING_APPROVED_REFERENCE:'+k for k in missing]
    if not panels:blockers.append('NO_APPROVED_REFERENCES')
    if len(result)>max_slots:blockers.append('REFERENCE_CAPACITY_EXCEEDED')
    if any(s['technical_blockers'] for s in result):blockers.append('REFERENCE_DETAIL_BLOCKED_AT_511')
    return {'sheets':result,'required_missing_entity_ids':missing,'slot_count':len(result),'max_slots':max_slots,
            'blockers':blockers,'semantic_legibility':'UNKNOWN_PENDING_EXACT_511_HUMAN_REVIEW',
            'generation_quality':'NOT_VALIDATED_WITH_REAL_GENERATION','generation_authorized':False}


def render(spec,read_source,cache):
    with CACHE_LOCK:return _render(spec,read_source,cache)


def _render(spec,read_source,cache):
    cache=Path(cache);cache.mkdir(parents=True,exist_ok=True)
    font_path=font_licenses.ROOT/'DejaVuSans.ttf'
    if not font_licenses.inspect(font_path):raise ValueError('Verified licensed sheet font required')
    font=ImageFont.truetype(str(font_path),18)
    sheet=Image.new('RGB',(SIZE,SIZE),'white');draw=ImageDraw.Draw(sheet)
    draw.text((16,12),'REFERENCE DETAILS ONLY / ONE STORY SCENE OUTPUT',font=font,fill='black')
    manifest=[]
    for panel in spec['panels']:
        raw=read_source(panel['asset_key'])
        if sha(raw)!=panel['source_sha256']:raise ValueError('Reference source SHA changed')
        with Image.open(io.BytesIO(raw)) as source:
            if list(source.size)!=panel['source_size'] or getattr(source,'n_frames',1)!=1:raise ValueError('Reference source dimensions changed')
            crop=source.convert('RGB').crop(panel['crop']);out=io.BytesIO();crop.save(out,'PNG')
            box=panel['box'];sheet.paste(crop.resize((box[2]-box[0],box[3]-box[1]),Image.Resampling.LANCZOS),box[:2])
        draw.text((box[0], min(SIZE-30,box[3]+6)),('/'.join(panel['entity_ids'])+' '+panel['asset_key'])[:70],font=font,fill='black')
        manifest.append(panel|{'crop_png_sha256':sha(out.getvalue())})
    out=io.BytesIO();sheet.save(out,'PNG');full=out.getvalue()
    path=cache/(spec['sheet_id']+'.png');wire_path=cache/(spec['sheet_id']+'-511.png')
    # Content-addressed cache: never overwrite a different existing file.
    def persist(target,raw):
        if target.exists():
            if target.is_symlink() or target.read_bytes()!=raw:raise ValueError('Reference sheet cache changed')
        else:
            with target.open('xb') as f:f.write(raw)
    persist(path,full);wire=providers.reference_png(path);persist(wire_path,wire)
    return spec|{'panels':manifest,'sheet_sha256':sha(full),'provider_wire_sha256':sha(wire),
        'font_license':font_licenses.inspect(font_path),'kind':'OFFLINE_DERIVED_REFERENCE_SHEET_NOT_NEW_AI_ART',
        'generation_quality':'UNKNOWN_NOT_TESTED','readback_status':'PENDING','file':path.name,'wire_file':wire_path.name}
