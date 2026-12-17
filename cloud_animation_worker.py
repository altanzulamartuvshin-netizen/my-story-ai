"""Private operator bridge from one authorized D1 sandbox order to a server MP4.
No customer checkout, image upload, public delivery, or provider fallback.
The D1 REST adapter is for a dedicated test database, not a production customer API.
"""
import argparse
import fcntl
import json
import os
import re
import signal
import subprocess
import sys
import time
import urllib.request
import uuid
from pathlib import Path

from studio_animation import plan, raw, digest, save
from studio_media import sha256, local_file, validate_inputs, MAX_CLIP, MAX_BOOK, RATE, PAGES
from pricing_catalog import order_price


class QueueUncertain(RuntimeError):
    """A remote mutation or lease outcome is unknown; never blindly retry."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise QueueUncertain('D1 redirect refused')


class D1Query:
    def __init__(self, account, database, token):
        if not re.fullmatch('[a-f0-9]{32}', account or '') or not re.fullmatch('[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}', database or '') or not re.fullmatch(r'[A-Za-z0-9_.~+/=-]{20,512}',token or ''):
            raise ValueError('Invalid D1 configuration')
        self.url=f'https://api.cloudflare.com/client/v4/accounts/{account}/d1/database/{database}/query'
        self.token=token
        self.opener=urllib.request.build_opener(urllib.request.ProxyHandler({}),NoRedirect())
    def __call__(self, sql, args):
        body=json.dumps({'sql':sql,'params':[str(x) for x in args]}).encode('utf8')
        req=urllib.request.Request(self.url,body,{'Authorization':'Bearer '+self.token,'Content-Type':'application/json'},method='POST')
        try:
            with self.opener.open(req,timeout=20) as resp: data=resp.read(1048577)
            if len(data)>1048576: raise ValueError('oversize')
            value=json.loads(data)
            if value['success'] is not True or value.get('errors') or len(value['result'])!=1 or value['result'][0]['success'] is not True:raise ValueError('unsuccessful query')
            rows=value['result'][0]['results']
            if not isinstance(rows,list) or len(rows)>1 or any(not isinstance(row,dict) for row in rows):raise ValueError('unexpected response')
            return rows
        except Exception:
            raise QueueUncertain('D1 query outcome uncertain; reconcile before retry') from None


def canonical(value):
    return json.dumps(value,sort_keys=True,ensure_ascii=False).encode('utf8')


def checked_result(job, manifest, result):
    if not isinstance(result,dict) or result.get('release_allowed') is not False or result.get('quality_review_required') is not True or result.get('package_id')!='animation' or result.get('mode')!=manifest['mode'] or result.get('book_sha256')!=manifest['book_sha256'] or result.get('pages')!=13:
        raise ValueError('Animation receipt mismatch')
    renderer=result.get('renderer_id')
    if not isinstance(renderer,str) or result.get('identity')!=digest(canonical([manifest,renderer])):
        raise ValueError('Animation input identity mismatch')
    artifacts=result.get('artifacts')
    if not isinstance(artifacts,dict) or set(artifacts)!={'animation.mp4','narration.mp3'}:raise ValueError('Incomplete delivery')
    for name,limit in [('animation.mp4',MAX_CLIP*13),('narration.mp3',MAX_BOOK)]:
        if sha256(local_file(job/'delivery'/name,limit))!=artifacts[name]:raise ValueError('Delivery hash mismatch')
    # Bind the exact result returned by the existing renderer to its persistent state.
    persisted=json.loads(raw(job/'state.json',65536))
    if persisted.get('result')!=result or persisted.get('identity')!=result['identity']:raise ValueError('Renderer state mismatch')
    return result


def checked_audio_result(job, manifest, result, timeline, samples):
    delivery = job/'delivery'
    if delivery.is_symlink() or not delivery.is_dir():
        raise ValueError('Private audio delivery required')
    if (not isinstance(result, dict) or result.get('release_allowed') is not False
            or result.get('package_id') != 'audio' or result.get('mode') != manifest['mode']
            or result.get('book_sha256') != manifest['book_sha256'] or result.get('pages') != PAGES
            or result.get('audio_samples') != samples or result.get('sample_rate') != RATE
            or result.get('audio_duration_s') != samples/RATE or result.get('timeline') != timeline):
        raise ValueError('Audio receipt mismatch')
    artifacts = result.get('artifacts')
    if not isinstance(artifacts, dict) or set(artifacts) != {'narration.mp3'}:
        raise ValueError('Incomplete audio delivery')
    if sha256(local_file(delivery/'book.epub', MAX_BOOK)) != manifest['book_sha256']:
        raise ValueError('Delivered book changed')
    if sha256(local_file(delivery/'narration.mp3', MAX_BOOK)) != artifacts['narration.mp3']:
        raise ValueError('Delivered narration changed')
    if json.loads(raw(delivery/'receipt.json', 65536)) != result:
        raise ValueError('Stored audio receipt mismatch')
    return result


def execute_order(*,query,order_id,worker_id,book,source,manifest,job,render,clock=lambda:int(time.time()*1000),lease_ms=3720000,package_id='animation'):
    if any(not re.fullmatch('[a-f0-9]{32}',v or '') for v in (order_id,worker_id)) or type(lease_ms) is not int or not 60000<=lease_ms<=3720000:
        raise ValueError('Invalid worker or lease')
    if package_id == 'animation':
        plan(book,source,manifest)
        verify = lambda job, result: checked_result(job, manifest, result)
    elif package_id == 'audio' and isinstance(manifest, dict) and manifest.get('package_id') == 'audio':
        _, timeline, _, _, samples, _ = validate_inputs(book,source,manifest)
        verify = lambda job, result: checked_audio_result(job, manifest, result, timeline, samples)
    else:
        raise ValueError('Unsupported order package')
    job=Path(job);job.mkdir(mode=0o700,exist_ok=True)
    if job.is_symlink() or job.stat().st_uid!=os.getuid() or job.stat().st_mode & 0o077:raise ValueError('Private operator job required')
    fd=os.open(job/'queue.lock',os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    try:
        fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        path=job/'cloud-receipt.json';manifest_hash=digest(canonical(manifest))
        rows=query('SELECT id,package_id,catalog_version,price_mnt,state,manifest_sha256 FROM cloud_test_orders WHERE id=?',[order_id])
        if not rows or rows[0]['package_id']!=package_id:
            return {'state':'NOT_CLAIMED','release_allowed':False}
        version=rows[0]['catalog_version']
        try: price=order_price(package_id,version)
        except ValueError: return {'state':'NOT_CLAIMED','release_allowed':False}
        if rows[0]['price_mnt']!=price:
            return {'state':'NOT_CLAIMED','release_allowed':False}
        if rows[0]['state']=='ASSEMBLED_TEST':
            receipt=json.loads(raw(path,65536))
            if receipt.get('order_id')!=order_id or receipt.get('input_manifest_sha256')!=manifest_hash or sha256(path)!=rows[0]['manifest_sha256']:raise ValueError('Stored order receipt mismatch')
            if 'catalog_version' in receipt and (receipt['catalog_version']!=version or receipt.get('price_mnt')!=price):raise ValueError('Order price snapshot mismatch')
            verify(job,receipt['result'])
            return {'state':'ASSEMBLED_TEST','release_allowed':False,'reused':True}
        if not rows or rows[0]['package_id']!=package_id or rows[0]['state']!='QUEUED':
            return {'state':'NOT_CLAIMED','release_allowed':False}
        if path.exists() or (job/'state.json').exists() or (job/'delivery').exists():raise QueueUncertain('Existing render state must be reconciled')
        token=uuid.uuid4().hex;now=clock();expiry=now+lease_ms
        claim=query("""UPDATE cloud_test_orders SET state='RUNNING',worker_id=?,claim_token=?,lease_until=?,updated=?
            WHERE id=? AND package_id=? AND catalog_version=? AND price_mnt=? AND state='QUEUED' AND authorized_by IS NOT NULL
            RETURNING id,worker_id,claim_token,lease_until""",[worker_id,token,expiry,now,order_id,package_id,version,price])
        if not claim:return {'state':'NOT_CLAIMED','release_allowed':False}
        if claim[0]!={'id':order_id,'worker_id':worker_id,'claim_token':token,'lease_until':expiry}:raise QueueUncertain('Claim confirmation mismatch')
        try:
            if clock()>=expiry:raise QueueUncertain('Lease expired before render')
            result=verify(job,render(book,source,manifest,job))
            receipt={'schema':1,'order_id':order_id,'input_manifest_sha256':manifest_hash,'catalog_version':version,'price_mnt':price,'result':result,'release_allowed':False}
            save(path,receipt);h=sha256(path)
        except Exception:
            # No automatic requeue after a potentially costly or incomplete render.
            query("""UPDATE cloud_test_orders SET state='INTERRUPTED',worker_id=NULL,claim_token=NULL,lease_until=NULL,updated=?
                WHERE id=? AND state='RUNNING' AND worker_id=? AND claim_token=? RETURNING id""",[clock(),order_id,worker_id,token])
            raise
        now=clock()
        completed=query("""UPDATE cloud_test_orders SET state='ASSEMBLED_TEST',manifest_sha256=?,worker_id=NULL,claim_token=NULL,lease_until=NULL,updated=?
            WHERE id=? AND package_id=? AND catalog_version=? AND price_mnt=? AND state='RUNNING' AND worker_id=? AND claim_token=? AND lease_until>? RETURNING id,manifest_sha256""",[h,now,order_id,package_id,version,price,worker_id,token,now])
        if completed!=[{'id':order_id,'manifest_sha256':h}]:raise QueueUncertain('Completion unconfirmed; reconcile receipt and queue')
        return {'state':'ASSEMBLED_TEST','release_allowed':False,'reused':False}
    finally:os.close(fd)



def renderer_command(a, book, source, snapshot, job):
    wan = [a.wan_repo, a.wan_revision, a.python, a.weights, a.weights_receipt]
    ltx = [a.ltx_snapshot, a.ltx_receipt]
    if all(ltx) and not any(wan):
        script = 'studio_ltx.py'
        flags = ['--snapshot', str(a.ltx_snapshot.resolve()), '--receipt', str(a.ltx_receipt.resolve())]
    elif all(wan) and not any(ltx):
        script = 'studio_animation.py'
        flags = ['--wan-repo', str(a.wan_repo.resolve()), '--wan-revision', a.wan_revision,
                 '--python', str(a.python.resolve()), '--weights', str(a.weights.resolve()),
                 '--weights-receipt', str(a.weights_receipt.resolve())]
    else:
        raise ValueError('Select exactly one complete private renderer')
    return [sys.executable, str(Path(__file__).with_name(script).resolve()), str(book.resolve()),
            str(source.resolve()), str(snapshot.resolve()), str(job.resolve()), '--execute', *flags]

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('order_id');p.add_argument('worker_id');p.add_argument('book',type=Path);p.add_argument('source',type=Path);p.add_argument('manifest',type=Path);p.add_argument('job',type=Path)
    p.add_argument('--execute',action='store_true');p.add_argument('--wan-repo',type=Path);p.add_argument('--wan-revision');p.add_argument('--python',type=Path);p.add_argument('--weights',type=Path);p.add_argument('--weights-receipt',type=Path);p.add_argument('--timeout',type=int,default=3600)
    p.add_argument('--ltx-snapshot',type=Path);p.add_argument('--ltx-receipt',type=Path)
    a=p.parse_args();m=json.loads(raw(a.manifest,65536));rows=plan(a.book,a.source,m)
    if not a.execute:
        print(json.dumps({'state':'PLAN_ONLY','scenes':len(rows),'release_allowed':False}));return
    if m['mode']!='OPERATOR_PREVIEW_ONLY' or os.environ.get('STORY_ANIMATION_FREE_COMPUTE_CONFIRMED')!='1' or os.environ.get('STORY_D1_SANDBOX_CONFIRMED')!='1' or not 60<=a.timeout<=3600:
        raise SystemExit('Private test database, approved compute and pinned renderer required')
    renderer_command(a,a.book,a.source,a.manifest,a.job)
    if a.ltx_snapshot:
        from studio_ltx import validate_snapshot, check_runtime
        validate_snapshot(a.ltx_snapshot,a.ltx_receipt);check_runtime()
    query=D1Query(os.environ.get('STORY_CF_ACCOUNT'),os.environ.get('STORY_D1_DATABASE'),os.environ.get('STORY_D1_TOKEN'))
    def render(book,source,manifest,job):
        # Only the pinned local script and operator-supplied paths; no queue-supplied command.
        snapshot=job/'cloud-input.json';save(snapshot,manifest)
        command=renderer_command(a,book,source,snapshot,job)
        allowed={'PATH','HOME','LANG','LC_ALL','CUDA_VISIBLE_DEVICES','LD_LIBRARY_PATH','HF_HOME','XDG_CACHE_HOME','TMPDIR','STORY_ANIMATION_FREE_COMPUTE_CONFIRMED'}
        env={k:v for k,v in os.environ.items() if k in allowed}
        with subprocess.Popen(command,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,start_new_session=True,env=env) as proc:
            try: out,_=proc.communicate(timeout=a.timeout)
            except subprocess.TimeoutExpired:
                os.killpg(proc.pid,signal.SIGKILL);proc.communicate();raise QueueUncertain('Renderer timeout; do not retry') from None
            if proc.returncode or len(out)>65536:raise RuntimeError('Renderer failed')
            return json.loads(out)
    try: print(json.dumps(execute_order(query=query,order_id=a.order_id,worker_id=a.worker_id,book=a.book,source=a.source,manifest=m,job=a.job,render=render,lease_ms=(a.timeout+120)*1000)))
    except QueueUncertain as e:raise SystemExit(str(e)) from None


if __name__=='__main__':main()
