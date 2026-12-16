import test from 'node:test';
import assert from 'node:assert/strict';
import {handle} from './worker.mjs';
import {operatorMediaImportFetch,IMPORT_PATH,PINNED_MANIFEST} from './operator_media_import.mjs';
const origin='https://story.test',key='test-key-012345678901234567890123456789',auth='Basic '+btoa('preview:'+key);
const env={PREVIEW_KEY:key,MEDIA_IMPORT_ENABLED:'1',MEDIA_PREVIEW_ENABLED:'0',ORDER_SANDBOX_ENABLED:'1',MEDIA_BUCKET:{}};
const make=({base=origin,path=IMPORT_PATH,method='GET',authorization=auth,from=origin,body='confirm=import-audio',type='application/x-www-form-urlencoded'}={})=>new Request(base+path,{method,headers:{Authorization:authorization,Origin:from,'Content-Type':type},...(method==='POST'?{body}:{})});
const run=(req=make(),e=env,promote=async()=>{throw Error('unexpected import')})=>operatorMediaImportFetch(req,e,handle,promote);
test('GET prompts without writes; private, same-origin, noindex, exact confirmation',async()=>{
 const r=await run();assert.equal(r.status,200);assert.match(await r.text(),/EPUB, WAV/);assert.match(r.headers.get('Cache-Control'),/no-store/);assert.match(r.headers.get('Content-Security-Policy'),/form-action 'self'/);
 assert.equal((await run(make({authorization:''}))).status,401);
 assert.equal((await run(make({base:'http://story.test'}))).status,403);
 assert.equal((await run(make({path:IMPORT_PATH+'?x=1'}))).status,404);
 assert.equal(await run(make({path:'/other'})),null);
});
test('default closed and mutually exclusive delivery, wrong origin and body never write',async()=>{
 for(const e of [{...env,MEDIA_IMPORT_ENABLED:'0'},{...env,MEDIA_PREVIEW_ENABLED:'1'},{...env,MEDIA_AUDIO_PREVIEW_ENABLED:'1'},{...env,AUDIO_ORDER_SANDBOX_ENABLED:'1'}])assert.equal((await run(make({method:'POST'}),e)).status,503);
 assert.equal((await run(make({method:'POST',from:'https://other.test'}))).status,403);
 assert.equal((await run(make({method:'POST',body:'confirm=import-audio&key=arbitrary'}))).status,400);
 assert.equal((await run(make({method:'POST',body:'x'.repeat(65)}))).status,400);
 assert.equal((await run(make({method:'POST',type:'application/json'}))).status,400);
});
test('only fixed pinned audio assets imported, never video; guarded receipt',async()=>{
 const calls=[],p=async(bucket,m,id)=>{assert.equal(bucket,env.MEDIA_BUCKET);assert.deepEqual(m,PINNED_MANIFEST);calls.push(id);return {id,...m.assets[id],release_allowed:false,state:'IMPORTED'};};
 const r=await run(make({method:'POST'}),env,p);assert.equal(r.status,200);assert.match(await r.text(),/Хоёр файл баталгаажлаа/);assert.deepEqual(calls,['readalong','narration']);
 const bad=await run(make({method:'POST'}),env,async()=>({id:'readalong',bytes:1,sha256:'wrong',release_allowed:false,state:'IMPORTED'}));assert.equal(bad.status,503);
});
