"""Strict, local-only operator import / evidence review for fictional cast V2.

Accepts image-only OR complete ZIP; no extraction of arbitrary paths. Receipt
claims are not attestation. A failed criterion blocks benchmark acceptance;
no verdict ever allows customer data, identity certification or release.
"""
import argparse
import html
import json
import re
import stat
import tempfile
import zipfile
from pathlib import Path

import colab_cast_pilot as cp
import colab_free_pilot as base
import colab_pilot_import as legacy
from studio_media import local_file

REPORT='import-report.json'
REVIEW='review.json'
RECEIPT_KEYS={'schema','job_sha256','mode','models','diffusers','torch','dtype','gpu','gpu_total_mib',
              'peak_allocated_mib','elapsed_ms','artifacts','inputs'}


def read_archive(path):
    local_file(path,sum(cp.MAX_BYTES.values())+65536)
    with zipfile.ZipFile(path) as z:
        rows=z.infolist();names={x.filename for x in rows}
        if len(rows)!=len(names) or names not in (set(cp.IMAGE_NAMES),set(cp.VIDEO_NAMES)):
            raise ValueError('Archive must contain exactly the fixed stage assets')
        for x in rows:
            if (x.is_dir() or stat.S_IFMT(x.external_attr>>16) not in (0,stat.S_IFREG) or x.flag_bits&1 or
                x.compress_type!=zipfile.ZIP_STORED or not 0<x.file_size<=cp.MAX_BYTES[x.filename]):
                raise ValueError('Unsafe archive member')
        return {x.filename:z.read(x) for x in rows}


def validate_receipt(raw,models,artifacts,inputs,job_hash):
    d=json.loads(raw)
    if (not isinstance(d,dict) or set(d)!=RECEIPT_KEYS or type(d['schema']) is not int or d['schema']!=2 or
        d['mode']!='UNVERIFIED_GPU_RESEARCH' or d['job_sha256']!=job_hash or d['dtype']!='float16' or
        d['diffusers']!=base.DIFFUSERS_VERSION or not isinstance(d['models'],dict) or set(d['models'])!=set(models) or
        any(not isinstance(v,str) or not re.fullmatch('[a-f0-9]{40}',v) for v in d['models'].values()) or
        d['artifacts']!=artifacts or d['inputs']!=inputs):raise ValueError('Receipt or input binding mismatch')
    for k in ('gpu','torch'):
        if not isinstance(d[k],str) or not re.fullmatch(r'[A-Za-z0-9 ._+()/-]{1,100}',d[k]):raise ValueError('Invalid runtime')
    for k,lo,hi in (('gpu_total_mib',10240,200000),('peak_allocated_mib',1,200000),('elapsed_ms',1,24*3600*1000)):
        if type(d[k]) is not int or not lo<=d[k]<=hi:raise ValueError('Invalid measurement')
    if d['peak_allocated_mib']>d['gpu_total_mib']:raise ValueError('GPU memory mismatch')
    return d


def check_root(root):
    root=Path(root)
    if root.is_symlink() or not root.is_dir():raise ValueError('Prepared job required')
    m=cp.read_job(root);raw=cp.file_read(root/'job.json',cp.MAX_BYTES['job.json'])
    return root,m,raw


def review_state(root,stage,report):
    path=root/stage/REVIEW
    if not path.exists() and not path.is_symlink():return {'state':'REVIEW_REQUIRED','criteria':{}}
    raw=local_file(path,32768).read_bytes(); d=json.loads(raw)
    if not isinstance(d,dict) or set(d)!={'stage','report_sha256','criteria'} or d['stage']!=stage:
        raise ValueError('Invalid review')
    return validate_review(d,report,stage)


def validate_review(body,report,stage):
    required=cp.CRITERIA if stage=='image-preview' else cp.MOTION_CRITERIA
    if (not isinstance(body,dict) or set(body)!={'stage','report_sha256','criteria'} or body['stage']!=stage or
        body['report_sha256']!=base.sha(base.canonical(report)) or not isinstance(body['criteria'],dict) or
        set(body['criteria'])!=set(required)):raise ValueError('Review must bind exact report and every criterion')
    for k,v in body['criteria'].items():
        if (not isinstance(v,dict) or set(v)!={'pass','observation'} or type(v['pass']) is not bool or
            not isinstance(v['observation'],str) or not 3<=len(v['observation'].strip())<=400 or
            any(ord(ch)<32 for ch in v['observation'])):raise ValueError('Explicit observation required for every criterion')
    return {'state':'PASS_RESEARCH_ONLY' if all(v['pass'] for v in body['criteria'].values()) else 'FAILED_QUALITY',
            'criteria':body['criteria']}


def import_bundle(root,archive):
    root,m,raw=check_root(root); data=read_archive(Path(archive))
    if data['job.json']!=raw:raise ValueError('Wrong prepared job')
    video='motion.mp4' in data; stage='video-preview' if video else 'image-preview'; dst=root/stage
    if dst.exists() or dst.is_symlink():raise FileExistsError('Existing stage is immutable, use a new job')
    hashes={k:base.sha(v) for k,v in data.items()}; job_hash=hashes['job.json']
    ir=validate_receipt(data['image-receipt.json'],cp.IMAGE_MODELS,{n:hashes[n] for n in cp.IMAGES},{},job_hash)
    for n in cp.IMAGES:legacy.image_check(data[n],m['image_size'])
    if len({hashes[n] for n in cp.IMAGES})!=len(cp.IMAGES):raise ValueError('Duplicate source or scene image')
    vr=None
    if video:
        # Video is allowed only after imported images have a recorded quality pass.
        prev=stage_report(root,'image-preview')
        if review_state(root,'image-preview',prev)['state']!='PASS_RESEARCH_ONLY' or any(prev['artifacts'][n]!=hashes[n] for n in cp.IMAGE_NAMES):
            raise ValueError('Video does not bind to previously reviewed exact image stage')
        vr=validate_receipt(data['video-receipt.json'],cp.VIDEO_MODELS,{'motion.mp4':hashes['motion.mp4']},
                            {n:hashes[n] for n in (*cp.SCENES,'image-receipt.json')},job_hash)
    with tempfile.TemporaryDirectory(prefix='.cast-pilot-',dir=root) as tmp:
        s=Path(tmp)/'stage';s.mkdir(mode=0o700)
        for n,content in data.items():
            with (s/n).open('xb') as f:f.write(content)
        media=legacy.validate_video(s/'motion.mp4',m) if video else None
        report={'schema':2,'job_id':m['job_id'],'stage':stage,'artifacts':hashes,'image_runtime':ir,'video_runtime':vr,'media':media,
                'state':'IMPORTED_RESEARCH_PREVIEW','identity_verified':False,'model_provenance_verified':False,
                'customer_data_allowed':False,'release_allowed':False}
        base.write_json(s/REPORT,report)
        if dst.exists() or dst.is_symlink():raise FileExistsError('Existing stage')
        s.rename(dst)
    return report


def stage_report(root,stage):
    root,m,raw=check_root(root)
    if stage not in ('image-preview','video-preview'):raise ValueError('Invalid preview stage')
    path=root/stage
    if path.is_symlink() or not path.is_dir():raise ValueError('Stage not imported')
    r=json.loads(local_file(path/REPORT,65536).read_bytes())
    names=cp.IMAGE_NAMES if stage=='image-preview' else cp.VIDEO_NAMES
    if (not isinstance(r,dict) or r.get('schema')!=2 or r.get('job_id')!=m['job_id'] or r.get('stage')!=stage or
        r.get('state')!='IMPORTED_RESEARCH_PREVIEW' or any(r.get(k) is not False for k in
        ('identity_verified','model_provenance_verified','customer_data_allowed','release_allowed')) or
        not isinstance(r.get('artifacts'),dict) or set(r['artifacts'])!=set(names) or r['artifacts']['job.json']!=base.sha(raw)):
        raise ValueError('Invalid stage report')
    if any(base.sha(cp.file_read(path/n,cp.MAX_BYTES[n]))!=r['artifacts'][n] for n in names):raise ValueError('Asset changed')
    if stage=='video-preview':
        prev=stage_report(root,'image-preview')
        if review_state(root,'image-preview',prev)['state']!='PASS_RESEARCH_ONLY' or any(prev['artifacts'][n]!=r['artifacts'][n] for n in cp.IMAGE_NAMES):raise ValueError('Source stage mismatch')
    return r


def record_review(root,body):
    root=Path(root);stage=body.get('stage') if isinstance(body,dict) else None
    report=stage_report(root,stage); result=validate_review(body,report,stage)
    base.write_json(root/stage/REVIEW,body)  # immutable first review; new job for retry
    return result


def asset(root,stage,name):
    if name not in (*cp.IMAGES,'motion.mp4') or name=='motion.mp4' and stage!='video-preview':raise ValueError('Invalid asset')
    r=stage_report(root,stage);raw=cp.file_read(Path(root)/stage/name,cp.MAX_BYTES[name])
    if base.sha(raw)!=r['artifacts'][name]:raise ValueError('Changed asset')
    return raw


def report_view(root,stage):
    report=stage_report(root,stage);return report|{'review':review_state(Path(root),stage,report),'review_binding':base.sha(base.canonical(report))}


def comparison_html(root,stage):
    r=report_view(root,stage);prefix='/api/admin/colab-cast-pilot/'+r['job_id']+'/'+stage
    labels={'rabbit.png':'Эх дүр — туулай','fox.png':'Эх дүр — үнэг','before.png':'Өгөхөөс өмнө','after.png':'Өгсний дараа'}
    figs=''.join(f'<figure><img src="{prefix}/{name}" alt="{label}"><figcaption>{label}</figcaption></figure>' for name,label in labels.items())
    criteria=cp.CRITERIA if stage=='image-preview' else cp.MOTION_CRITERIA
    rows=''.join('<li>'+html.escape(label)+': '+('Тэнцсэн — ' if r['review']['criteria'].get(k,{}).get('pass') is True else 'Тэнцээгүй — ' if r['review']['criteria'].get(k,{}).get('pass') is False else '')+html.escape(str(r['review']['criteria'].get(k,{}).get('observation','Шалгаагүй')))+ '</li>' for k,label in criteria.items())
    if r['review']['state']=='REVIEW_REQUIRED':
        fields=''.join(f'<fieldset data-criterion="{k}"><legend>{html.escape(label)}</legend><label>Үнэлгээ<select required><option value="">Сонгоно уу</option><option value="pass">Тэнцсэн</option><option value="fail">Тэнцээгүй</option></select></label><label>Харагдсан нотолгоо<textarea required minlength="3" maxlength="400" rows="2"></textarea></label></fieldset>' for k,label in criteria.items())
        rows=f'<form id="cast-pilot-review" data-stage="{stage}" data-binding="{r["review_binding"]}">{fields}<p>Энэ зөвхөн судалгааны үнэлгээ. Буруу үнэлгээ гарвал шинэ туршилтын ID ашиглана.</p><button type="submit">Үнэлгээ хадгалах</button><p id="cast-pilot-status" role="status"></p></form><script src="/colab-cast-review.js" defer></script>'
    else:rows='<ul>'+rows+'</ul>'
    video=f'<h2>Үйлдлийн хөдөлгөөн</h2><video controls playsinline src="{prefix}/motion.mp4"></video>' if stage=='video-preview' else ''
    return (f'<!doctype html><html lang="mn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>My Story AI · Дүрийн туршилт</title><link rel="stylesheet" href="/studio.css"></head>'
            f'<body><main class="colab-pilot-preview"><h1>Хоёр дүр ба үйлдлийн туршилт</h1><p>Зөвхөн зохиомол дүр. Үйлдвэрлэл, бодит зураг, лиценз, lip-sync баталгаажаагүй.</p><p>Тайлагнасан GPU: {html.escape(r["image_runtime"]["gpu"])}</p>'
            f'<section><h2>Эх дүр ба үйл явдлын кадр</h2><div class="colab-pilot-images">{figs}</div></section><section>{video}<h2>Чанарын хяналт: {r["review"]["state"]}</h2>{rows}</section>'
            f'<p><a href="{prefix}/report.json">Техникийн тайлан</a></p></main></body></html>').encode()


def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='action',required=True)
    for name in ('import','review','report'):
        a=s.add_parser(name);a.add_argument('root',type=Path)
        if name=='import':a.add_argument('archive',type=Path)
        elif name=='review':a.add_argument('review',type=Path)
        else:a.add_argument('stage',choices=['image-preview','video-preview'])
    a=p.parse_args()
    result=import_bundle(a.root,a.archive) if a.action=='import' else record_review(a.root,json.loads(local_file(a.review,32768).read_bytes())) if a.action=='review' else report_view(a.root,a.stage)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
