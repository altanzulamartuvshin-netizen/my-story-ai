"""Local-only, operator preview import for the isolated free Colab pilot.

Importing a bundle verifies its job binding, hashes and media structure. A
self-reported receipt is NOT attestation of model execution or identity;
customer assets, paid orders and release state are never touched.
"""
import argparse
import io
import html
import json
import os
import re
import shutil
import stat
import tempfile
import zipfile
from fractions import Fraction
from pathlib import Path

from PIL import Image
import colab_free_pilot as cp
from studio_media import command, local_file, probe, stream

REPORT_NAME = 'import-report.json'
RECEIPT_KEYS = {'schema','job_sha256','model','revision','diffusers','torch','dtype',
                'gpu','gpu_total_mib','peak_allocated_mib','elapsed_ms','artifacts','mode'}


def expected_job(root):
    if root.is_symlink() or not root.is_dir():
        raise ValueError('Local prepared pilot job required')
    raw=local_file(root/'job.json',cp.MAX_BYTES['job.json']).read_bytes()
    m=json.loads(raw)
    if not isinstance(m,dict) or raw!=cp.canonical(cp.job(m.get('job_id'))):
        raise ValueError('Invalid local pilot job')
    return raw,m


def read_zip(path):
    local_file(path,sum(cp.MAX_BYTES.values())+65536)
    with zipfile.ZipFile(path) as z:
        rows=z.infolist()
        if len(rows)!=len(cp.NAMES) or {x.filename for x in rows}!=set(cp.NAMES):
            raise ValueError('Unexpected or duplicate archive members')
        for x in rows:
            mode=x.external_attr>>16
            if (x.is_dir() or (stat.S_IFMT(mode) not in (0,stat.S_IFREG))
                or x.flag_bits&1 or x.compress_type!=zipfile.ZIP_STORED
                or not 0<x.file_size<=cp.MAX_BYTES[x.filename]):
                raise ValueError('Untrusted or oversized archive member')
        return {x.filename:z.read(x) for x in rows}


def validate_receipt(raw, model, artifacts, job_hash):
    d=json.loads(raw)
    if not isinstance(d,dict) or set(d)!=RECEIPT_KEYS:
        raise ValueError('Receipt schema mismatch')
    if (type(d['schema']) is not int or d['schema']!=1 or d['job_sha256']!=job_hash or
        d['model']!=model or d['mode']!='UNVERIFIED_GPU_PREVIEW' or d['dtype']!='float16' or
        d['diffusers']!=cp.DIFFUSERS_VERSION or not isinstance(d['revision'],str) or
        not re.fullmatch(r'[a-f0-9]{40}',d['revision']) or d['artifacts']!=artifacts):
        raise ValueError('Receipt binding or model mismatch')
    for key in ('gpu','torch'):
        if not isinstance(d[key],str) or not re.fullmatch(r'[A-Za-z0-9 ._+()/-]{1,100}',d[key]):
            raise ValueError('Invalid runtime identifier')
    for key,lo,hi in (('gpu_total_mib',10240,200000),('peak_allocated_mib',1,200000),('elapsed_ms',1,24*3600*1000)):
        if type(d[key]) is not int or not lo<=d[key]<=hi:
            raise ValueError('Invalid runtime measurement')
    if d['peak_allocated_mib']>d['gpu_total_mib']:
        raise ValueError('GPU measurement inconsistent')
    return d


def image_check(raw,size):
    with Image.open(io.BytesIO(raw)) as im:
        if im.format!='PNG' or im.size!=tuple(size) or im.mode!='RGB' or getattr(im,'n_frames',1)!=1:
            raise ValueError('Wrong PNG structure')
        im.verify()
    with Image.open(io.BytesIO(raw)) as im:
        im.load()
        if all(a==b for a,b in im.getextrema()):
            raise ValueError('Blank PNG')


def validate_video(path,m):
    info=probe(path,True); v=stream(info,'video')
    if (len(info['streams'])!=1 or v['codec_name']!='h264' or
        [int(v['width']),int(v['height'])]!=m['video_size'] or
        int(v['nb_read_frames'])!=m['video_frames'] or
        Fraction(v['avg_frame_rate'])!=m['video_fps']):
        raise ValueError('Unexpected silent MP4 geometry, cadence, frames or streams')
    raw=command(['ffmpeg','-nostdin','-v','error','-protocol_whitelist','file,pipe',
                 '-f','mov','-i',str(path),'-map','0:v:0','-an','-f','framemd5','pipe:1'])
    hashes=[line.rsplit(b',',1)[-1].strip() for line in raw.splitlines() if not line.startswith(b'#')]
    if len(hashes)!=m['video_frames'] or len(set(hashes))<2:
        raise ValueError('Clip is incomplete or contains no changing decoded frames')
    return {'video_frames':len(hashes),'distinct_frame_hashes':len(set(hashes)),
            'width':v['width'],'height':v['height'],'fps':m['video_fps']}


def import_bundle(root,archive):
    root,archive=Path(root),Path(archive)
    local,m=expected_job(root)
    dst=root/'preview'
    if dst.exists() or dst.is_symlink():raise FileExistsError('Preview already imported; reconcile before replacing')
    data=read_zip(archive)
    if local!=data['job.json']:raise ValueError('Bundle is not bound to this prepared job')
    digests={k:cp.sha(v) for k,v in data.items()}
    ir=validate_receipt(data['image-receipt.json'],cp.IMAGE_MODEL,
                        {n:digests[n] for n in ('reference.png','scene.png')},digests['job.json'])
    vr=validate_receipt(data['video-receipt.json'],cp.VIDEO_MODEL,
                        {n:digests[n] for n in ('scene.png','motion.mp4')},digests['job.json'])
    for n in ('reference.png','scene.png'):image_check(data[n],m['image_size'])
    if digests['reference.png']==digests['scene.png']:raise ValueError('Edit identical to reference')
    with tempfile.TemporaryDirectory(prefix='.colab-pilot-',dir=root) as tmp:
        stage=Path(tmp)/'preview';stage.mkdir(mode=0o700)
        for name,body in data.items():
            with (stage/name).open('xb') as f:f.write(body)
        media=validate_video(stage/'motion.mp4',m)
        result={'schema':1,'job_id':m['job_id'],'state':'IMPORTED_OPERATOR_PREVIEW',
                'artifacts':digests,'image_runtime':{k:ir[k] for k in ir if k!='artifacts'},
                'video_runtime':{k:vr[k] for k in vr if k!='artifacts'},'media':media,
                'model_provenance_verified':False,'identity_verified':False,
                'customer_data_allowed':False,'release_allowed':False}
        cp.write_json(stage/REPORT_NAME,result)
        if dst.exists() or dst.is_symlink():raise FileExistsError('Preview already imported')
        stage.rename(dst)
    return result


def preview_report(root):
    root=Path(root)
    local,m=expected_job(root)
    preview=root/'preview'
    if preview.is_symlink() or not preview.is_dir():raise ValueError('No imported preview')
    raw=local_file(preview/REPORT_NAME,65536).read_bytes()
    r=json.loads(raw)
    if (not isinstance(r,dict) or r.get('job_id')!=m['job_id']
        or r.get('state')!='IMPORTED_OPERATOR_PREVIEW' or r.get('schema')!=1
        or any(r.get(k) is not False for k in ('model_provenance_verified','identity_verified','customer_data_allowed','release_allowed'))
        or not isinstance(r.get('artifacts'),dict) or set(r['artifacts'])!=set(cp.NAMES)
        or r['artifacts']['job.json']!=cp.sha(local)):
        raise ValueError('Invalid preview report')
    for n in cp.NAMES:
        if cp.file_sha(local_file(preview/n,cp.MAX_BYTES[n]))!=r['artifacts'][n]:
            raise ValueError('Preview asset changed')
    return r


def preview_asset(root,name):
    if name not in ('reference.png','scene.png','motion.mp4'):
        raise ValueError('Unknown pilot asset')
    r=preview_report(root)
    raw=local_file(Path(root)/'preview'/name,cp.MAX_BYTES[name]).read_bytes()
    if cp.sha(raw)!=r['artifacts'][name]:
        raise ValueError('Preview asset changed')
    return raw


def comparison_html(root):
    r=preview_report(root);pid=r['job_id']; prefix='/api/admin/colab-pilot/'+pid
    gpu=html.escape(str(r['image_runtime']['gpu']))
    frames=int(r['media']['video_frames'])
    return (f'<!doctype html><html lang="mn"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>My Story AI · Colab GPU pilot</title><link rel="stylesheet" href="/studio.css"></head>'
            '<body><main class="colab-pilot-preview"><h1>Colab · Зохиомол дүрийн GPU туршилт</h1>'
            '<p>Зөвхөн операторын урьдчилсан үр дүн. Хүүхдийн зураг биш. Үйлдвэрлэлийн гаргалт хаалттай.</p>'
            f'<p>Тайлагнасан GPU: {gpu} · шалгасан кадр: {frames} · дуугүй</p>'
            '<section><h2>Эх дүр ба зассан кадр</h2><div class="colab-pilot-images">'
            f'<figure><img src="{prefix}/reference.png" width="384" height="224" alt="Эх зохиомол дүр"><figcaption>Эх дүр</figcaption></figure>'
            f'<figure><img src="{prefix}/scene.png" width="384" height="224" alt="Зассан дүр"><figcaption>Зассан дүр</figcaption></figure></div></section>'
            f'<section><h2>Хөдөлгөөний үр дүн</h2><video controls playsinline width="384" height="224" src="{prefix}/motion.mp4"></video>'
            '<p>Дүрийн тогтвортой байдал, бодит хөдөлгөөн, агуулга, lip-sync нь баталгаажаагүй.</p></section>'
            f'<p><a href="{prefix}/report.json">Техникийн тайлан</a></p></main></body></html>').encode('utf8')

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('root',type=Path,help='Local prepared fictional pilot job')
    p.add_argument('archive',type=Path,help='Colab-produced ZIP, no customer data')
    a=p.parse_args()
    print(json.dumps(import_bundle(a.root,a.archive),indent=2))


if __name__=='__main__':main()
