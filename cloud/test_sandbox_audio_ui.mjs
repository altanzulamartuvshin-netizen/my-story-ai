import test from 'node:test';
import assert from 'node:assert/strict';
import { Script, createContext } from 'node:vm';
import { mkdtempSync, rmSync, existsSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL } from 'node:url';
import { execFileSync } from 'node:child_process';
import { sandboxAudioUI } from './sandbox_audio_ui.mjs';
import { handle } from './worker.mjs';

const origin='https://story.test';
const key='test-only-0123456789abcdef0123456789abcdef';
const auth='Basic '+btoa('preview:'+key);
const data={catalog:{packages:[{id:'book',title:'Ном',price_mnt:19900},{id:'audio',title:'Аудио',price_mnt:25900},{id:'animation',title:'Кино',price_mnt:39900}]}};
const env={PREVIEW_KEY:key,ORDER_SANDBOX_ENABLED:'1',ORDER_DB:{},MEDIA_BUCKET:{},AUDIO_ORDER_SANDBOX_ENABLED:'1',MEDIA_AUDIO_PREVIEW_ENABLED:'1',MEDIA_PREVIEW_ENABLED:'0',MEDIA_PREVIEW_MANIFEST:'{}'};
const req=(p='/sandbox/audio',{method='GET',authorization=auth,base=origin}={})=>new Request(base+p,{method,headers:authorization?{Authorization:authorization}:{}});
const call=(p,config=env,opts={})=>sandboxAudioUI(req(p,opts),config,data,handle);
const getScript=html=>html.match(/<script nonce="[^"]+">([\s\S]*?)<\/script>/)?.[1];
test('auth, HTTPS, method and query gates are retained; disabled audio has no form or links',async()=>{
 assert.equal((await call(undefined,env,{authorization:''})).status,401);
 assert.equal((await call(undefined,env,{authorization:'Basic wrong'})).status,401);
 assert.equal((await call(undefined,env,{base:'http://story.test'})).status,403);
 assert.equal((await call(undefined,env,{method:'POST'})).status,405);
 assert.equal((await call('/sandbox/audio?foo=bar')).status,404);
 assert.equal(await call('/not-audio'),null);
 assert.equal((await call(undefined,{...env,ORDER_SANDBOX_ENABLED:'0'})).status,503);
 for(const changed of [{AUDIO_ORDER_SANDBOX_ENABLED:'0'},{MEDIA_PREVIEW_ENABLED:'1'},{MEDIA_AUDIO_PREVIEW_ENABLED:undefined},{MEDIA_BUCKET:undefined},{MEDIA_PREVIEW_MANIFEST:undefined}]){
  const res=await call(undefined,{...env,...changed});
  assert.equal(res.status,200);const html=await res.text();
  assert.match(html,/идэвхжээгүй байна/);assert.doesNotMatch(html,/id="audio-order"|<audio|<script/);
 }
});
test('enabled UI is private, nonce-scoped, and has no user text or file inputs',async()=>{
 const result=await call();const html=await result.text();
 assert.equal(result.status,200);assert.match(result.headers.get('Cache-Control'),/no-store/);
 assert.match(result.headers.get('X-Robots-Tag'),/noindex/);
 const csp=result.headers.get('Content-Security-Policy');
 assert.match(csp,/media-src 'self'/);assert.doesNotMatch(csp,/unsafe-inline|https:/);
 const nonce=html.match(/<script nonce="([^"]+)"/)[1];assert.ok(csp.includes("script-src 'nonce-"+nonce+"'"));
 assert.match(html,/25,900/);assert.match(html,/id="player"/);
 assert.doesNotMatch(html,/type="file"|type="text"|localStorage|PREVIEW_KEY/);
 assert.doesNotThrow(()=>new Script(getScript(html)));
});
const valid={id:'ab'.repeat(16),package_id:'audio',mode:'SYNTHETIC_TEST',personalized:false,imported_preview:true,checkout_enabled:false,release_allowed:false,state:'ASSEMBLED_TEST'};
async function startMock(replies){
 const html=await (await call()).text();
 const items=Object.fromEntries(['submit','check','audio-order','slot','fictional','media','epub','wav','player','result'].map(id=>[id,{listeners:{},hidden:true,addEventListener(name,fn){this.listeners[name]=fn;},removeAttribute(key){delete this[key];},pause(){},load(){}}]));
 items.slot.value='3';items.fictional.checked=true;
 const requests=[];
 new Script(getScript(html)).runInContext(createContext({document:{getElementById:id=>items[id]},fetch:async(path,options)=>{requests.push({path,options});const next=replies.shift();return {status:next.status,json:async()=>next.body};}}));
 const submit=async()=>{items['audio-order'].listeners.submit({preventDefault(){}});await new Promise(r=>setImmediate(r));};
 const check=async()=>{items.check.listeners.click();await new Promise(r=>setImmediate(r));};
 return {items,requests,submit,check};
}
test('submit and status check use bounded existing endpoints; assets only appear after assembled receipt',async()=>{
 const mock=await startMock([{status:202,body:{...valid,state:'RUNNING'}},{status:200,body:valid}]);
 const {items,requests,submit,check}=mock;
 items.fictional.checked=false;await submit();assert.equal(requests.length,0);
 items.fictional.checked=true;await submit();
 assert.equal(requests[0].path,'/api/sandbox/audio-orders');assert.equal(requests[0].options.method,'POST');
 assert.equal(requests[0].options.body,'{"slot":3}');assert.equal(requests[0].options.credentials,'same-origin');
 assert.equal(items.media.hidden,true);assert.equal(items.check.disabled,false);
 await check();
 const base='/api/sandbox/audio-orders/'+valid.id;
 assert.equal(requests[1].path,base);assert.equal(requests[1].options.method,'GET');
 assert.equal(items.media.hidden,false);assert.equal(items.epub.href,base+'/readalong');assert.equal(items.wav.href,base+'/narration');assert.equal(items.player.src,base+'/narration');
});
test('invalid receipt, cross-package receipt or changed order id never expose audio links',async()=>{
 for(const body of [{...valid,id:'https://evil.example'},{...valid,package_id:'book'},{...valid,checkout_enabled:true},{...valid,release_allowed:true}]){
  const {items,submit}=await startMock([{status:200,body}]);await submit();assert.equal(items.media.hidden,true);assert.equal(items.wav.href,undefined);
 }
 const {items,submit,check}=await startMock([{status:202,body:{...valid,state:'RUNNING'}},{status:200,body:{...valid,id:'ff'.repeat(16)}}]);await submit();await check();assert.equal(items.media.hidden,true);
});
test('generated sandbox root and intake expose the private UI; standard build has no audio route',async t=>{
 const dir=mkdtempSync(join(tmpdir(),'story-audio-ui-'));t.after(()=>rmSync(dir,{recursive:true,force:true}));
 const normal=join(dir,'normal'),sandbox=join(dir,'sandbox');
 execFileSync('python3',['cloud/build_preview.py',normal]);execFileSync('python3',['cloud/build_preview.py',sandbox,'--order-sandbox']);
 assert.equal(existsSync(join(normal,'sandbox_audio_ui.mjs')),false);assert.equal(existsSync(join(sandbox,'sandbox_audio_ui.mjs')),true);
 const a=(await import(pathToFileURL(join(normal,'entry.mjs')).href)).default,b=(await import(pathToFileURL(join(sandbox,'entry.mjs')).href)).default;
 assert.equal((await a.fetch(req('/sandbox/audio'),env)).status,404);
 assert.doesNotMatch(await (await a.fetch(req('/'),env)).text(),/href="\/sandbox\/audio"/);
 assert.match(await (await b.fetch(req('/'),env)).text(),/href="\/sandbox\/audio"/);
 assert.match(await (await b.fetch(req('/sandbox'),env)).text(),/href="\/sandbox\/audio"/);
 assert.equal((await b.fetch(req('/sandbox/audio',{authorization:''}),env)).status,401);
 assert.equal((await b.fetch(req('/sandbox/audio'),env)).status,200);
});
