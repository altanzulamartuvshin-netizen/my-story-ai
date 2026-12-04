import argparse, json, re, sqlite3
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit
import config, engine
PORT=8768
STATIC={'/':('index.html','text/html; charset=utf-8'),'/app.js':('app.js','text/javascript; charset=utf-8'),'/style.css':('style.css','text/css; charset=utf-8')}
def standalone_order_guard(id):
    """Legacy token API must not mutate or serve Studio-owned orders."""
    db=config.DATA/'studio.sqlite3'
    if not db.exists():return
    try:
        c=sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)
        try:owned=c.execute('SELECT 1 FROM orders WHERE id=?',(id,)).fetchone()
        finally:c.close()
    except sqlite3.Error:raise PermissionError('Studio order ownership cannot be verified') from None
    if owned:raise PermissionError('Use the authenticated Studio API')

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,status,body,mime):
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Security-Policy',"default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' blob:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'");self.end_headers();self.wfile.write(body)
    def j(self,status,data):self.send(status,json.dumps(data,ensure_ascii=False).encode(),'application/json; charset=utf-8')
    def guard(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{PORT}',f'localhost:{PORT}'):raise PermissionError('Localhost only')
        origin=self.headers.get('Origin')
        if origin and origin not in (f'http://127.0.0.1:{PORT}',f'http://localhost:{PORT}'):raise PermissionError('Origin denied')
    def body(self):
        n=int(self.headers.get('Content-Length','0'))
        if not 0<n<=8*1024*1024 or self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('Invalid request body')
        b=json.loads(self.rfile.read(n))
        if not isinstance(b,dict):raise ValueError('Expected object')
        return b
    def route(self,method):
        self.guard();path=urlsplit(self.path).path
        if method=='GET' and path in STATIC:
            f,m=STATIC[path];return self.send(200,(config.ROOT/'static'/f).read_bytes(),m)
        if method=='GET' and path=='/api/config':return self.j(200,{'live_ready':False,'modes':{m:m=='DEMO_FIXTURE' for m in config.MODES},'cloud_real_photos':False,'description_only':True,'image_limit':config.IMAGE_LIMIT,'text_limit':config.TEXT_LIMIT})
        if method=='POST' and path=='/api/orders':
            b=self.body()
            if b.get('mode','DEMO_FIXTURE')!='DEMO_FIXTURE':raise PermissionError('Use Studio for AI generation')
            return self.j(201,engine.new(b))
        match=re.fullmatch(r'/api/orders/([a-f0-9]{32})(?:/([a-z0-9]+))?',path)
        if match:
            id,action=match.groups();token=self.headers.get('X-Order-Token','')
            standalone_order_guard(id)
            if method=='GET' and action is None:return self.j(200,engine.public(engine.load(id,token)))
            if method=='GET' and action:
                return self.send(200,engine.get_asset(id,token,action),'application/pdf' if action=='book' else 'image/png')
            fn={'upload':engine.upload,'preview':engine.prepare,'approve':engine.approve,'build':engine.build,'finish':engine.finish,'repair':engine.repair,'delete':lambda i,t,b:engine.erase(i,t)}.get(action)
            if method=='POST' and fn:
                if action!='delete' and engine.load(id,token)['mode']!='DEMO_FIXTURE':raise PermissionError('Use Studio for AI generation')
                return self.j(200,fn(id,token,self.body()))
        return self.j(404,{'error':'Not found'})
    def handle_request(self,method):
        try:self.route(method)
        except PermissionError:self.j(403,{'error':'Access denied'})
        except (ValueError,KeyError,TypeError) as e:self.j(400,{'error':str(e)[:160]})
        except RuntimeError as e:self.j(409,{'error':str(e)[:160]})
        except Exception:self.j(500,{'error':'Internal error; no automatic retry'})
    def do_GET(self):self.handle_request('GET')
    def do_POST(self):self.handle_request('POST')
def main():
    global PORT
    p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8768);p.add_argument('--open-browser',action='store_true');args=p.parse_args();PORT=args.port
    with ThreadingHTTPServer(('127.0.0.1',PORT),Handler) as httpd:
        engine.init();print(f'MY STORY AI V4 CHARACTER ENGINE | LOCAL ONLY | http://127.0.0.1:{PORT}\nLive enabled: {config.live_ready()}\nDo not expose this server to the internet.',flush=True)
        if args.open_browser:
            import threading,webbrowser
            t=threading.Timer(.3,lambda:webbrowser.open(f'http://127.0.0.1:{PORT}/'));t.daemon=True;t.start()
        httpd.serve_forever()
if __name__=='__main__':main()
