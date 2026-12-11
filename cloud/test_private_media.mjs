import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { privateMediaFetch } from './private_media.mjs';
import { handle } from './worker.mjs';

const key='test-only-private-preview-key-0123456789';
const base='https://preview.example', path='/api/private-media/';
const auth='Basic '+btoa('preview:'+key);
const actualDir=process.env.STORY_MEDIA_TEST_DIR;
const actualBook=process.env.STORY_MEDIA_TEST_EPUB;
const bodies=actualDir&&actualBook?{
  readalong:readFileSync(actualBook),
  narration:readFileSync(actualDir+'/NARAN_OYUNA_NARRATION_120S.wav'),
  video:readFileSync(actualDir+'/NARAN_OYUNA_120S_PREVIEW.mp4'),
}:Object.fromEntries(['readalong','narration','video'].map(k=>[k,Buffer.from('test-only-'+k+'-0123456789')]));
const digest=b=>createHash('sha256').update(b).digest();
const specs=Object.fromEntries(Object.entries(bodies).map(([k,b])=>[k,{sha256:digest(b).toString('hex'),bytes:b.length}]));
const manifest={schema:1,mode:'PRIVATE_IMPORTED_PREVIEW',release_allowed:false,assets:specs};
function fixture(){
  let reads=0,alter=false,missing=false;
  const objects=new Map(Object.entries(bodies).map(([id,b])=>['private-preview/'+specs[id].sha256+'/'+id,{b,id}]));
  // R2-shaped boundary over actual local bytes; never a claim of real R2 deployment.
  function object(k){reads++;const x=objects.get(k);if(!x||missing)return null;const {b,id}=x;
    return {b,key:k,size:b.length,etag:specs[id].sha256,httpEtag:'"'+specs[id].sha256+'"',checksums:{sha256:alter?new ArrayBuffer(32):Uint8Array.from(digest(b)).buffer}};
  }
  const bucket={head:async k=>object(k),get:async(k,{range}={})=>{const x=object(k);if(!x)return null;const b=range?x.b.subarray(range.offset,range.offset+range.length):x.b;return {...x,range,body:new Blob([b]).stream()};}};
  const env={PREVIEW_KEY:key,MEDIA_PREVIEW_ENABLED:'1',MEDIA_PREVIEW_MANIFEST:JSON.stringify(manifest),MEDIA_BUCKET:bucket};
  const request=(p,{authorization=auth,method='GET',range,settings=env,protocol='https'}={})=>privateMediaFetch(new Request(protocol+'://preview.example'+p,{method,headers:{...(authorization?{Authorization:authorization}:{}),...(range?{Range:range}:{})}}),settings,{},handle);
  return {request,env,reads:()=>reads,alter:()=>{alter=true},missing:()=>{missing=true}};
}
test('auth, flag, manifest and exact route gate storage access',async()=>{
 const f=fixture();assert.equal(await f.request('/reader'),null);
 assert.equal((await f.request(path+'video',{authorization:''})).status,401);
 assert.equal((await f.request(path+'video',{authorization:'Basic bad'})).status,401);
 assert.equal((await f.request(path+'video',{settings:{...f.env,MEDIA_PREVIEW_ENABLED:'0'}})).status,503);
 assert.equal((await f.request(path+'video',{settings:{...f.env,MEDIA_PREVIEW_MANIFEST:'{}'}})).status,503);
 assert.equal((await f.request(path+'video',{method:'POST'})).status,405);
 assert.equal((await f.request(path+'secret')).status,404);
 assert.equal((await f.request(path+'video',{protocol:'http'})).status,403);
 assert.equal(f.reads(),0);
});
test('private EPUB, WAV and MP4 return only exact verified bytes and no-store headers',async()=>{
 const f=fixture();for(const [id,bytes] of Object.entries(bodies)){
  const r=await f.request(path+id);assert.equal(r.status,200);assert.equal(+r.headers.get('Content-Length'),bytes.length);assert.match(r.headers.get('Cache-Control'),/no-store/);
  assert.equal(r.headers.get('Content-Type'),{readalong:'application/epub+zip',narration:'audio/wav',video:'video/mp4'}[id]);
  assert.deepEqual(Buffer.from(await r.arrayBuffer()),bytes);
  const h=await f.request(path+id,{method:'HEAD'});assert.equal(h.status,200);assert.equal(+h.headers.get('Content-Length'),bytes.length);assert.equal((await h.arrayBuffer()).byteLength,0);
 }
});
test('media seeking supports bounded byte ranges and rejects malformed or impossible ranges',async()=>{
 const f=fixture(),b=bodies.video;
 for(const [range,start,end] of [['bytes=0-3',0,3],['bytes=4-',4,b.length-1],['bytes=-4',b.length-4,b.length-1]]){
  const r=await f.request(path+'video',{range});assert.equal(r.status,206);assert.equal(r.headers.get('Content-Range'),'bytes '+start+'-'+end+'/'+b.length);assert.deepEqual(Buffer.from(await r.arrayBuffer()),b.subarray(start,end+1));
 }
 for(const range of ['bytes=0-1,3-4','bytes=9-1','bytes=-0','bytes='+b.length+'-','bytes=9999999999999999999999-'])assert.equal((await f.request(path+'video',{range})).status,416);
});
test('missing or altered storage checksum refuses delivery even for partial reads',async()=>{
 const f=fixture();f.alter();assert.equal((await f.request(path+'video',{range:'bytes=0-3'})).status,503);
 const g=fixture();g.missing();assert.equal((await g.request(path+'narration')).status,503);
});
