"""W07 loopback review-only runtime. Existing W06 database, no worker/init/reset."""
import argparse
import json
import os
from pathlib import Path
import secrets
import sqlite3
import sys
from contextlib import closing
from http.server import ThreadingHTTPServer
from urllib.parse import urlsplit
from http.cookies import SimpleCookie

ROOT=Path(__file__).resolve().parent
ALLOWED_POSTS=frozenset(('/api/login','/api/logout','/api/admin/quality/review',
    '/api/admin/quality/story-review','/api/admin/quality/draft','/api/admin/quality/plan'))


def allowed_post(path):return urlsplit(path).path in ALLOWED_POSTS or urlsplit(path).path in ('/api/admin/continuity/naran-w05','/api/admin/illustration/naran-w05')


def inventory(workspace):
    db=Path(workspace)/'studio.sqlite3'
    if not db.is_file():raise ValueError('Existing W06 database required; no replacement or initialization')
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
        return {'cases':c.execute('SELECT count(*) FROM quality_cases').fetchone()[0],
            'groups':c.execute('SELECT count(distinct page_id) FROM quality_cases').fetchone()[0],
            'human_review_rows':c.execute('SELECT count(*) FROM quality_page_reviews').fetchone()[0],
            'admin_count':c.execute("SELECT count(*) FROM users WHERE role='admin'").fetchone()[0],
            'orders':c.execute('SELECT count(*) FROM orders').fetchone()[0]}


def bootstrap_operator(studio,workspace,port):
    if inventory(workspace)['admin_count']:return 'EXISTING_ADMIN_PRESERVED'
    path=ROOT/'.venv/w07-operator-access.txt'
    if path.exists():raise ValueError('Access file already exists; do not overwrite operator credentials')
    password=secrets.token_urlsafe(24)
    studio.create_user('w07_operator',password,'admin')
    with path.open('x',encoding='utf-8') as f:
        f.write(f'LOCAL W07 OPERATOR ACCESS — DO NOT COMMIT OR SHARE\nURL: http://127.0.0.1:{port}/studio\nUsername: w07_operator\nPassword: {password}\n')
    return 'LOCAL_ACCESS_FILE_CREATED; NO_REVIEW_LABELS_WRITTEN'


def handler_class(studio,quality):
    class ReviewOnly(studio.Handler):
        def token(self):
            cookies=SimpleCookie();cookies.load(self.headers.get('Cookie',''))
            return cookies['w07_review_session'].value if 'w07_review_session' in cookies else ''

        def respond(self,status,body,ct='application/json; charset=utf-8',cookie=None,attachment=None,csp=None):
            if cookie:cookie=cookie.replace('story_session=','w07_review_session=',1)
            return super().respond(status,body,ct,cookie,attachment,csp)

        def route(self):
            path=urlsplit(self.path).path
            if self.command=='POST' and not allowed_post(path):
                self.guard();raise PermissionError('W07 review-only runtime; generation/reservation/order changes disabled')
            if self.command=='GET' and path=='/api/admin/acceptance/status':
                self.guard();u=studio.session(self.token());studio.require_admin(u)
                with studio.db() as c:value=quality.view(c,u)
                return self.j(200,{'runtime':'W07_REVIEW_ONLY','case_count':value['case_count'],'pending':value['pending'],
                    'human_review_rows':inventory(studio.config.DATA)['human_review_rows'],'current':value['current'],
                    'new_model_calls':0,'new_image_generations':0,'new_reservations':0,'paid_api_calls':0,
                    'worker_started':False,'production':'NOT_READY'})
            return super().route()
    return ReviewOnly


def serve(workspace,port):
    workspace=Path(workspace).resolve()
    before=inventory(workspace)
    if before['cases']!=58 or before['groups']!=13:raise ValueError('W06 review inventory mismatch')
    os.environ.update(STORY_DATA_DIR=str(workspace),STORY_ENABLE_AI='0',STORY_PREVIEW='0')
    import studio,product_quality as quality,engine
    from instance_lock import exclusive
    from local_semantic_model import NetworkDenied
    studio.PORT=port
    def denied(*args,**kwargs):raise RuntimeError('W07 forbids inference, generation and reservation')
    engine.provider=engine.reserve=engine.capacity=studio.pipe.repair=denied
    with exclusive(workspace):
        with studio.db() as c:c.executescript((ROOT/'migrations/008_story_quality_review.sql').read_text(encoding='utf-8'))
        with studio.db() as c:c.executescript((ROOT/'migrations/009_visual_continuity.sql').read_text(encoding='utf-8'))
        with studio.db() as c:c.executescript((ROOT/'migrations/010_professional_illustration.sql').read_text(encoding='utf-8'))
        access=bootstrap_operator(studio,workspace,port)
        guard=NetworkDenied()  # Socket accept/bind remain available; no outbound inference.
        with ThreadingHTTPServer(('127.0.0.1',port),handler_class(studio,quality)) as server:
            print(json.dumps({'url':f'http://127.0.0.1:{port}/studio','runtime':'W07_REVIEW_ONLY',
                'operator_access':access,'worker_started':False,'initial_inventory':before,
                'human_labels_written_by_startup':0,'production':'NOT_READY'}),flush=True)
            server.serve_forever()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--workspace',type=Path,default=ROOT/'.venv/w06-review-workspace')
    p.add_argument('--port',type=int,default=8776);a=p.parse_args()
    if not 1024<=a.port<=65535:raise SystemExit('Unprivileged port required')
    serve(a.workspace,a.port)
