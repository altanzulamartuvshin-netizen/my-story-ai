import test from 'node:test';
import assert from 'node:assert/strict';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { privateMediaFetch } from './private_media.mjs';
import { promotePrivateMedia } from './private_media_import.mjs';
import { handle } from './worker.mjs';

const files={readalong:'readalong.epub',narration:'narration.wav',video:'video.mp4'};
const pinned={readalong:{bytes:1669069,sha256:'03c575ede0c3597b04aee8a8d465d7ae30943d51cc62fc8916beab18b8b55f76'},narration:{bytes:5760044,sha256:'3c083aac722481845e5b89b5be1cacc45d0b92b92eb1870e190ad04419a8bd09'},video:{bytes:33700804,sha256:'5aaf9e98604146d7021b84bcef2f576dc2d82eb5dcaf5d8bdfa0403023b60f2c'}};
const sha=b=>createHash('sha256').update(b).digest('hex');
const actual=process.env.STORY_MEDIA_TEST_STAGING;
const bodies=Object.fromEntries(Object.entries(files).map(([id,name])=>[id,actual?readFileSync(actual+'/'+name):Buffer.from('private-test-'+id)]));
const assets=Object.fromEntries(Object.entries(bodies).map(([id,b])=>[id,{bytes:b.length,sha256:sha(b)}]));
if(actual)assert.deepEqual(assets,pinned,'Real fixture must match EXEC27 manifest');
const manifest={schema:1,mode:'PRIVATE_IMPORTED_PREVIEW',release_allowed:false,assets};
const key='test-only-private-preview-key-0123456789',auth='Basic '+btoa('preview:'+key);
const target=id=>'private-preview/'+assets[id].sha256+'/'+id;

function fixture(){
 const objects=new Map(['readalong','narration'].map(id=>['mystory-staging/'+files[id],{bytes:bodies[id],checksum:null}]));
 let reads=0,writes=0;
 function meta(k){const x=objects.get(k);return x?{key:k,size:x.bytes.length,etag:sha(x.bytes),checksums:{sha256:x.checksum}}:null;}
 const bucket={
  async head(k){reads++;return meta(k);},
  async get(k,{onlyIf,range}={}){reads++;const m=meta(k);if(!m||onlyIf&&onlyIf.etagMatches!==m.etag)return m;const b=objects.get(k).bytes;return {...m,range,body:new Blob([range?b.subarray(range.offset,range.offset+range.length):b]).stream()};},
  async put(k,b,opts){writes++;assert.equal(opts.onlyIf.get('If-None-Match'),'*');assert.equal(opts.sha256,sha(b));assert.equal(opts.storageClass,'Standard');if(objects.has(k))return null;objects.set(k,{bytes:Buffer.from(b),checksum:await crypto.subtle.digest('SHA-256',b)});return meta(k);}
 };
 const env={PREVIEW_KEY:key,MEDIA_PREVIEW_ENABLED:'0',MEDIA_AUDIO_PREVIEW_ENABLED:'1',MEDIA_PREVIEW_MANIFEST:JSON.stringify(manifest),MEDIA_BUCKET:bucket};
 const request=(id,{authorization=auth,method='GET',range,settings=env}={})=>privateMediaFetch(new Request('https://preview.example/api/private-media/'+id,{method,headers:{...(authorization?{Authorization:authorization}:{}),...(range?{Range:range}:{})}}),settings,{},handle);
 return {bucket,objects,env,request,counts:()=>({reads,writes})};
}

test('two staged assets promote then deliver exact bytes without staging video',async()=>{
 const f=fixture();assert.equal(f.objects.has('mystory-staging/video.mp4'),false);
 for(const id of ['readalong','narration'])assert.equal((await promotePrivateMedia(f.bucket,manifest,id)).state,'IMPORTED');
 for(const id of ['readalong','narration']){
  const r=await f.request(id);assert.equal(r.status,200);assert.match(r.headers.get('Cache-Control'),/no-store/);assert.equal(+r.headers.get('Content-Length'),assets[id].bytes);assert.deepEqual(Buffer.from(await r.arrayBuffer()),bodies[id]);
  const h=await f.request(id,{method:'HEAD'});assert.equal(h.status,200);assert.equal(+h.headers.get('Content-Length'),assets[id].bytes);assert.equal((await h.arrayBuffer()).byteLength,0);
 }
 const range=await f.request('narration',{range:'bytes=0-3'});assert.equal(range.status,206);assert.deepEqual(Buffer.from(await range.arrayBuffer()),bodies.narration.subarray(0,4));assert.equal(range.headers.get('Content-Range'),'bytes 0-3/'+assets.narration.bytes);
 for(const id of ['readalong','narration'])assert.equal((await promotePrivateMedia(f.bucket,manifest,id)).state,'REUSED');
 assert.equal(f.counts().writes,2);
});
test('audio-only blocks even a valid promoted video before storage access',async()=>{
 const f=fixture();f.objects.set(target('video'),{bytes:bodies.video,checksum:await crypto.subtle.digest('SHA-256',bodies.video)});
 const before=f.counts();assert.equal((await f.request('video')).status,404);assert.equal((await f.request('video',{method:'HEAD'})).status,404);assert.deepEqual(f.counts(),before);
});
test('missing auth and disabled or ambiguous flags fail closed before storage access',async()=>{
 const f=fixture();assert.equal((await f.request('narration',{authorization:''})).status,401);assert.equal((await f.request('readalong',{authorization:'Basic bad'})).status,401);
 assert.equal((await f.request('narration',{settings:{...f.env,MEDIA_AUDIO_PREVIEW_ENABLED:'0'}})).status,503);
 assert.equal((await f.request('narration',{settings:{...f.env,MEDIA_PREVIEW_ENABLED:'1'}})).status,503);assert.deepEqual(f.counts(),{reads:0,writes:0});
});
test('audio scope retains complete pinned manifest and exact checksum enforcement',async()=>{
 const f=fixture();const incomplete={...manifest,assets:{narration:assets.narration,readalong:assets.readalong}};
 for(const m of [incomplete,{...manifest,release_allowed:true},{...manifest,mode:'PUBLIC'}])assert.equal((await f.request('narration',{settings:{...f.env,MEDIA_PREVIEW_MANIFEST:JSON.stringify(m)}})).status,503);
 assert.deepEqual(f.counts(),{reads:0,writes:0});
 await promotePrivateMedia(f.bucket,manifest,'narration');f.objects.get(target('narration')).checksum=new ArrayBuffer(32);
 assert.equal((await f.request('narration',{range:'bytes=0-3'})).status,503);
});
test('legacy full flag still permits verified video; scope change is explicit',async()=>{
 const f=fixture();f.objects.set(target('video'),{bytes:bodies.video,checksum:await crypto.subtle.digest('SHA-256',bodies.video)});
 const r=await f.request('video',{range:'bytes=0-3',settings:{...f.env,MEDIA_PREVIEW_ENABLED:'1',MEDIA_AUDIO_PREVIEW_ENABLED:'0'}});assert.equal(r.status,206);assert.deepEqual(Buffer.from(await r.arrayBuffer()),bodies.video.subarray(0,4));
});
