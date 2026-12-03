"""Actual subprocess and HTTP packaging smoke check, no live API or owner data."""
import contextlib,json,os,socket,subprocess,sys,tempfile,time,urllib.request,urllib.error
from pathlib import Path
ROOT=Path(__file__).resolve().parent

def main():
    with tempfile.TemporaryDirectory(prefix='story_exec12_smoke_') as tmp:
        env={k:v for k,v in os.environ.items() if not(k.startswith('STORY_') or k.startswith('CLOUDFLARE_') or k in ('GEMINI_API_KEY','GROQ_API_KEY','OPENAI_API_KEY'))}
        env.update(STORY_DATA_DIR=tmp,STORY_ENABLE_AI='0',STORY_FREE_PLANS_CONFIRMED='0',STORY_PAYMENT_SANDBOX='0',PYTHONDONTWRITEBYTECODE='1')
        with socket.socket() as s:s.bind(('127.0.0.1',0));port=s.getsockname()[1]
        proc=subprocess.Popen([sys.executable,str(ROOT/'studio.py'),'--bind','127.0.0.1','--port',str(port)],cwd=ROOT,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT)
        def get(path):
            with urllib.request.urlopen(f'http://127.0.0.1:{port}'+path,timeout=4) as r:return r.status,r.read()
        checks=[]
        try:
            for _ in range(60):
                if proc.poll() is not None:raise RuntimeError('Server exited')
                try:s,b=get('/api/health');break
                except (OSError,urllib.error.URLError):time.sleep(.2)
            else:raise RuntimeError('Local HTTP not ready')
            h=json.loads(b)
            assert s==200 and h['status']=='ok';checks.append('actual server startup and health')
            assert not h['live_ready'] and not h['real_local_ready'] and not h['payment_sandbox'];checks.append('AI/real-photo/payment disabled')
            assert h.get('demo_admin') is None;checks.append('no demo admin password exposed')
            for path in ('/','/site.js','/site.css','/media/style-a.png','/media/style-b.png','/media/style-c.png','/studio'):
                s,b=get(path);assert s==200 and len(b)>100,path;checks.append('HTTP asset '+path)
            assert (Path(tmp)/'studio.sqlite3').is_file();checks.append('fresh isolated SQLite database created')
            print(json.dumps({'status':'PASS','checks':checks,'passed':len(checks),'scope':'local subprocess and HTTP, not browser visual QA or AI','live_ai_calls':0},indent=2))
        finally:
            if proc.poll() is None:proc.terminate()
            try:proc.communicate(timeout=8)
            except subprocess.TimeoutExpired:proc.kill();proc.communicate()
if __name__=='__main__':main()
