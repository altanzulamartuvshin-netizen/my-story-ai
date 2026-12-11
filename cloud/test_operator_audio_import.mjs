import test from 'node:test';
import assert from 'node:assert/strict';
import {createHash,randomBytes} from 'node:crypto';
import {readFileSync} from 'node:fs';
import operator from './operator_audio_import.mjs';
const key=randomBytes(32).toString('hex'),url='http://127.0.0.1:8791';
const actual=process.env.STORY_OPERATOR_FIXTURES;
const sizes={'readalong.epub':1669069,'narration.wav':5760044};
const bytes=Object.fromEntries(Object.entries(sizes).map(([n,size])=>[n,actual?readFileSync(actual+'/'+n):Buffer.alloc(size)]));
const digest=b=>createHash('sha256').update(b).digest('hex');
const ids={readalong:'readalong.epub',narration:'narration.wav'};
function fixture(){
 const objects=new Map(Object.entries(bytes).map(([n,b])=>['mystory-staging/'+n,{b,sum:null}]));let reads=0,writes=0;
 const meta=k=>{const x=objects.get(k);return x?{key:k,size:x.b.length,etag:digest(x.b),checksums:{sha256:x.sum}}:null;};
 const bucket={async head(k){reads++;return meta(k);},async get(k,opts){reads++;const m=meta(k);if(!m||m.etag!==opts?.onlyIf?.etagMatches)return m;return {...m,body:new Blob([objects.get(k).b]).stream()};},async put(k,b,opts){writes++;assert.equal(opts.onlyIf.get('If-None-Match'),'*');assert.equal(opts.sha256,digest(b));assert.equal(opts.storageClass,'Standard');if(objects.has(k))return null;objects.set(k,{b:Buffer.from(b),sum:await crypto.subtle.digest('SHA-256',b)});return meta(k);}};
 const env={MEDIA_BUCKET:bucket,OPERATOR_IMPORT_KEY:key,OPERATOR_IMPORT_ENABLED:'1',ZERO_COST_CONFIRMED:'1'};
 function call(path='/promote/readalong',{method='POST',authorization='Bearer '+key,headers={},body,base=url,settings=env}={}){return operator.fetch(new Request(base+path,{method,headers:{...(authorization?{Authorization:authorization}:{}),...headers},...(body===undefined?{}:{body})}),settings);}
 return {objects,env,call,counts:()=>({reads,writes})};
}
test('exact audio and EPUB bytes promoted, independently of missing video; replay is write-free',{skip:!actual},async()=>{const f=fixture();for(const [id,name] of Object.entries(ids)){const r=await f.call('/promote/'+id);assert.equal(r.status,200);const x=await r.json();assert.equal(x.state,'IMPORTED');assert.equal(x.sha256,digest(bytes[name]));assert.equal(x.bytes,bytes[name].length);assert.equal(x.release_allowed,false);assert.deepEqual(f.objects.get(x.key).b,bytes[name]);const again=await (await f.call('/promote/'+id)).json();assert.equal(again.state,'REUSED');}assert.equal(f.counts().writes,2);});
test('disabled or missing cost confirmation cannot touch storage',async()=>{const f=fixture();for(const settings of [{...f.env,OPERATOR_IMPORT_ENABLED:'0'},{...f.env,ZERO_COST_CONFIRMED:'0'},{...f.env,OPERATOR_IMPORT_KEY:'short'},{}])assert.equal((await f.call(undefined,{settings})).status,503);assert.deepEqual(f.counts(),{reads:0,writes:0});});
test('missing and incorrect operator bearer token rejected before storage',async()=>{const f=fixture();for(const authorization of ['', 'Bearer '+'0'.repeat(64)])assert.equal((await f.call(undefined,{authorization})).status,401);assert.deepEqual(f.counts(),{reads:0,writes:0});});
test('non-loopback, browser Origin and forwarded traffic rejected',async()=>{const f=fixture();assert.equal((await f.call(undefined,{base:'https://public.test'})).status,403);assert.equal((await f.call(undefined,{headers:{Origin:url}})).status,403);assert.equal((await f.call(undefined,{headers:{'X-Forwarded-Host':'public.test'}})).status,403);assert.deepEqual(f.counts(),{reads:0,writes:0});});
test('GET, video, query and request body cannot change storage',async()=>{const f=fixture();assert.equal((await f.call(undefined,{method:'GET'})).status,405);assert.equal((await f.call('/promote/video')).status,404);assert.equal((await f.call('/promote/readalong?path=other')).status,404);assert.equal((await f.call(undefined,{body:'{}'})).status,400);assert.deepEqual(f.counts(),{reads:0,writes:0});});
test('missing staged asset returns generic failure without a write',async()=>{const f=fixture();f.objects.delete('mystory-staging/readalong.epub');const r=await f.call();assert.equal(r.status,503);assert.deepEqual(await r.json(),{error:'IMPORT_UNAVAILABLE'});assert.equal(f.counts().writes,0);});
test('same size corrupt asset refused before storage write',async()=>{const f=fixture();const x=f.objects.get('mystory-staging/readalong.epub');x.b=Buffer.from(x.b);x.b[0]^=1;assert.equal((await f.call()).status,503);assert.equal(f.counts().writes,0);});
test('existing mismatched content-addressed target never overwritten',async()=>{const f=fixture();const target='private-preview/'+digest(bytes['readalong.epub'])+'/readalong';f.objects.set(target,{b:bytes['readalong.epub'],sum:null});assert.equal((await f.call()).status,503);assert.equal(f.counts().writes,0);});
test('separate dev config defaults to simulation with no public routes; remote is explicit',()=>{const c=JSON.parse(readFileSync(new URL('./operator_audio_import.wrangler.json',import.meta.url),'utf8'));assert.equal(c.main,'operator_audio_import.mjs');assert.deepEqual(c.dev,{ip:'127.0.0.1',port:8791});for(const e of [c,c.env.private]){assert.equal(e.workers_dev,false);assert.equal(e.preview_urls,false);assert.deepEqual(e.routes,[]);assert.equal(e.r2_buckets.length,1);assert.equal(e.r2_buckets[0].bucket_name,'my-story-ai-sandbox');assert.equal(e.vars,undefined);}assert.equal(c.r2_buckets[0].remote,false);assert.equal(c.env.private.r2_buckets[0].remote,true);});
