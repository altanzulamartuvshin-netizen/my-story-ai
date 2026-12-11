import test from 'node:test';
import assert from 'node:assert/strict';
import {promotePrivateMedia} from './private_media_import.mjs';
const hex=b=>Buffer.from(b).toString('hex');
const hash=async b=>hex(await crypto.subtle.digest('SHA-256',b));
const buf=new Uint8Array([1,2,3,4]);
const spec={bytes:buf.length,sha256:await hash(buf)};
const manifest={schema:1,mode:'PRIVATE_IMPORTED_PREVIEW',release_allowed:false,assets:{readalong:spec,narration:spec,video:spec}};
const source='mystory-staging/readalong.epub',target='private-preview/'+spec.sha256+'/readalong';
function fixture(){
 const objects=new Map([[source,{data:buf,checksum:null}]]);let puts=0,gets=0;
 const head=async key=>{const x=objects.get(key);return x?{key,size:x.data.length,etag:await hash(x.data),checksums:{sha256:x.checksum}}:null;};
 const bucket={head,async get(key,{onlyIf}={}){gets++;const x=objects.get(key),h=await head(key);if(!x||h.etag!==onlyIf?.etagMatches)return h;return {...h,body:new ReadableStream({start(c){c.enqueue(x.data);c.close();}})};},async put(key,bytes,options){puts++;assert.equal(options.onlyIf.get('If-None-Match'),'*');assert.equal(options.storageClass,'Standard');assert.equal(options.sha256,spec.sha256);assert.equal(await hash(bytes),spec.sha256);if(objects.has(key))return null;objects.set(key,{data:new Uint8Array(bytes),checksum:await crypto.subtle.digest('SHA-256',bytes)});return head(key);}};
 return {bucket,objects,counts:()=>({puts,gets})};
}
test('fixed staging path promoted with checksum; replay never rewrites',async()=>{const f=fixture();assert.equal((await promotePrivateMedia(f.bucket,manifest,'readalong')).state,'IMPORTED');assert.equal((await promotePrivateMedia(f.bucket,manifest,'readalong')).state,'REUSED');assert.deepEqual(f.counts(),{puts:1,gets:1});assert.equal((await f.bucket.head(target)).size,4);});
test('same-size changed source rejected before write',async()=>{const f=fixture();f.objects.set(source,{data:new Uint8Array([1,2,3,5])});await assert.rejects(promotePrivateMedia(f.bucket,manifest,'readalong'),/SOURCE_DIGEST/);assert.equal(f.counts().puts,0);});
test('missing or wrong size rejected without read or write',async()=>{const f=fixture();f.objects.delete(source);await assert.rejects(promotePrivateMedia(f.bucket,manifest,'readalong'),/SOURCE_METADATA/);f.objects.set(source,{data:new Uint8Array(2)});await assert.rejects(promotePrivateMedia(f.bucket,manifest,'readalong'),/SOURCE_METADATA/);assert.deepEqual(f.counts(),{puts:0,gets:0});});
test('conflicting destination must not be overwritten',async()=>{const f=fixture();f.objects.set(target,{data:buf,checksum:null});await assert.rejects(promotePrivateMedia(f.bucket,manifest,'readalong'),/TARGET_CONFLICT/);assert.deepEqual(f.counts(),{puts:0,gets:0});});
test('unsafe asset names and release manifests fail closed',async()=>{const f=fixture();await assert.rejects(promotePrivateMedia(f.bucket,manifest,'../video'),/ASSET/);await assert.rejects(promotePrivateMedia(f.bucket,{...manifest,release_allowed:true},'readalong'),/MANIFEST/);assert.deepEqual(f.counts(),{puts:0,gets:0});});
test('source changed after head is not accepted',async()=>{const f=fixture();f.bucket.get=async key=>f.bucket.head(key);await assert.rejects(promotePrivateMedia(f.bucket,manifest,'readalong'),/SOURCE_CHANGED/);assert.equal(f.counts().puts,0);});
test('concurrent destination write reconciles only exact checksum',async()=>{const f=fixture();f.bucket.put=async()=>{f.objects.set(target,{data:buf,checksum:await crypto.subtle.digest('SHA-256',buf)});return null;};assert.equal((await promotePrivateMedia(f.bucket,manifest,'readalong')).state,'REUSED');});
