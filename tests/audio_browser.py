"""Chromium -> Worker JS -> FastAPI -> VAD/Rhubarb -> 24fps. In-memory, no live network."""
import base64, json, os, secrets, subprocess, wave, io
from pathlib import Path
from fastapi.testclient import TestClient
from playwright.sync_api import sync_playwright
import story_audio_api

# The bridge runs in Node, never in the browser. Its fetch adapter passes the
# sanitized body to the Python ASGI client, without binding a network port.
NODE="""
import {audioBridge} from './cloudflare/audio_bridge.mjs'
import {createInterface} from 'node:readline'
const messages=createInterface({input:process.stdin})[Symbol.asyncIterator]()
const recv=async()=>JSON.parse((await messages.next()).value)
const send=x=>process.stdout.write(JSON.stringify(x)+'\\n')
const q=await recv()
global.fetch=async(url,o)=>{
 if(url!=='https://my-story-v6-audio.onrender.com/v6/audio'||o.redirect!=='manual'
   ||o.headers.authorization!=='Bearer '+q.secret)throw Error()
 send({body:o.body})
 const answer=await recv()
 return Response.json(answer.data,{status:answer.status})
}
const result=await audioBridge(new Request(q.url,{method:'POST',headers:q.headers,body:q.body}),
 {STORY_AUDIO_TOKEN:q.secret},()=>new Response(null,{status:q.auth}))
send({status:result.status,data:result.ok?await result.json():{}})
"""

def run():
    key=secrets.token_hex(32)
    origin='https://operator.test'
    seen=[]
    upstream=[]
    pcm=subprocess.check_output(['ffmpeg','-v','error','-f','lavfi','-i',
        'flite=text=One little rabbit walks across the green garden','-ar','24000','-ac','1','-f','s16le','-'])
    wav=io.BytesIO()
    with wave.open(wav,'wb') as w:
        w.setparams((1,2,24000,0,'NONE','')); w.writeframes(pcm)
    with sync_playwright() as pw,TestClient(story_audio_api.app) as api:
        os.environ['STORY_AUDIO_TOKEN']=key
        browser=pw.chromium.launch(executable_path=os.getenv('CHROME_BIN'),headless=True)
        page=browser.new_page(service_workers='block',viewport={'width':390,'height':844})
        def route(r):
            req=r.request
            if req.url==origin+'/':
                return r.fulfill(content_type='text/html',body='<title>Offline audio test</title>')
            if req.url==origin+'/dialogue_client.mjs':
                return r.fulfill(content_type='text/javascript',body=Path('cloudflare/dialogue_client.mjs').read_text())
            if req.url!=origin+'/api/v6/audio' or req.method!='POST':
                seen.append('blocked')
                return r.abort()
            headers=req.all_headers()
            assert key not in str(headers) and headers['origin']==origin
            if 'content-length' in headers:
                assert headers['content-length']==str(len(req.post_data_buffer))
            auth=401 if not seen else 200
            seen.append(auth)
            with subprocess.Popen(['node','--input-type=module','-e',NODE],stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE,text=True) as proc:
                def exchange(data):
                    proc.stdin.write(json.dumps(data)+'\n'); proc.stdin.flush()
                    return json.loads(proc.stdout.readline())
                packet=exchange(dict(secret=key,url=req.url,headers=headers,body=req.post_data,auth=auth))
                if 'body' in packet:
                    upstream.append(True)
                    result=api.post('/v6/audio',headers={'authorization':'Bearer '+key,
                         'content-type':'application/json'},content=packet['body'].encode())
                    packet=exchange(dict(data=result.json(),status=result.status_code))
                assert key not in str(packet)
                r.fulfill(status=packet['status'],json=packet['data'])
        page.route('**/*',route)
        page.goto(origin)
        output=page.evaluate("""async input=>{
          const {prepareDraft}=await import('/dialogue_client.mjs')
          const wav=Uint8Array.from(atob(input),c=>c.charCodeAt(0))
          const statuses=[]
          for(const consent of [false,true,true]){
            try{
              const d=await prepareDraft(wav,{consent})
              const ctx=new OfflineAudioContext(1,24000,24000)
              const clip=await ctx.decodeAudioData(d.audio.buffer)
              return [statuses,clip.length,d.frames.length,d.release_allowed]
            }catch(e){statuses.push(e.message)}
          }
          return statuses
        }""",base64.b64encode(wav.getvalue()).decode())
        browser.close()
        assert seen==[401,200] and upstream==[True],seen
        assert output==[['CONSENT_REQUIRED','AUDIO_HTTP_401'],len(pcm)//2,(len(pcm)+1999)//2000,False],output
        print('Chromium offline integration passed',output)
if __name__=='__main__':
    run()
