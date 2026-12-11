// Operator-only helper; deliberately not attached to any HTTP route.
// Caller supplies a trusted pinned manifest, never request-supplied metadata.
const names=Object.freeze({readalong:'readalong.epub',narration:'narration.wav',video:'video.mp4'});
const MAX=40*1024*1024;
const hex=b=>Array.from(new Uint8Array(b),x=>x.toString(16).padStart(2,'0')).join('');
function validate(manifest,id){
 if(!Object.hasOwn(names,id))throw Error('ASSET');
 if(manifest?.schema!==1||manifest.mode!=='PRIVATE_IMPORTED_PREVIEW'||manifest.release_allowed!==false||Object.keys(manifest.assets||{}).sort().join(',')!=='narration,readalong,video')throw Error('MANIFEST');
 for(const v of Object.values(manifest.assets))if(!v||Object.keys(v).sort().join(',')!=='bytes,sha256'||!Number.isSafeInteger(v.bytes)||v.bytes<1||v.bytes>MAX||typeof v.sha256!=='string'||!/^[a-f0-9]{64}$/.test(v.sha256))throw Error('MANIFEST');
 return manifest.assets[id];
}
function matches(o,key,s){return o?.key===key&&o.size===s.bytes&&o.checksums?.sha256 instanceof ArrayBuffer&&o.checksums.sha256.byteLength===32&&hex(o.checksums.sha256)===s.sha256;}
async function bounded(body,size){
 const reader=body.getReader(),bytes=new Uint8Array(size);let offset=0;
 try{while(true){const {done,value}=await reader.read();if(done)break;if(!(value instanceof Uint8Array)||offset+value.length>size){await reader.cancel();throw Error('SOURCE_SIZE');}bytes.set(value,offset);offset+=value.length;}if(offset!==size)throw Error('SOURCE_SIZE');return bytes;}finally{reader.releaseLock();}
}
export async function promotePrivateMedia(bucket,manifest,id){
 const s=validate(manifest,id),source='mystory-staging/'+names[id],target='private-preview/'+s.sha256+'/'+id;
 const receipt=state=>({id,state,key:target,bytes:s.bytes,sha256:s.sha256,release_allowed:false});
 const old=await bucket.head(target);if(old){if(!matches(old,target,s))throw Error('TARGET_CONFLICT');return receipt('REUSED');}
 const h=await bucket.head(source);if(h?.key!==source||h.size!==s.bytes||typeof h.etag!=='string'||!h.etag)throw Error('SOURCE_METADATA');
 const object=await bucket.get(source,{onlyIf:{etagMatches:h.etag}});
 if(!object?.body||object.key!==source||object.size!==s.bytes||object.etag!==h.etag){if(object?.body)await object.body.cancel();throw Error('SOURCE_CHANGED');}
 const bytes=await bounded(object.body,s.bytes);
 if(hex(await crypto.subtle.digest('SHA-256',bytes))!==s.sha256)throw Error('SOURCE_DIGEST');
 const saved=await bucket.put(target,bytes,{onlyIf:new Headers({'If-None-Match':'*'}),sha256:s.sha256,storageClass:'Standard'});
 const verified=await bucket.head(target);
 if(!matches(verified,target,s))throw Error('TARGET_UNVERIFIED');
 return receipt(saved?'IMPORTED':'REUSED');
}
