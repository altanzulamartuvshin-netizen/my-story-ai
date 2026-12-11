// Isolated loopback-only development entry. Never deploy this Worker or import it
// in a public/customer entry. The R2 binding is the existing private sandbox.
import {promotePrivateMedia} from './private_media_import.mjs';

const manifest=Object.freeze({schema:1,mode:'PRIVATE_IMPORTED_PREVIEW',release_allowed:false,assets:Object.freeze({
 readalong:Object.freeze({bytes:1669069,sha256:'03c575ede0c3597b04aee8a8d465d7ae30943d51cc62fc8916beab18b8b55f76'}),
 narration:Object.freeze({bytes:5760044,sha256:'3c083aac722481845e5b89b5be1cacc45d0b92b92eb1870e190ad04419a8bd09'}),
 video:Object.freeze({bytes:33700804,sha256:'5aaf9e98604146d7021b84bcef2f576dc2d82eb5dcaf5d8bdfa0403023b60f2c'})
})});
const headers={'Content-Type':'application/json; charset=utf-8','Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','X-Robots-Tag':'noindex, nofollow','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'"};
const reply=(value,status=200)=>new Response(JSON.stringify(value),{status,headers});
const err=(error,status)=>reply({error},status);
async function authorized(value,key){
 if(typeof value!=='string'||!/^Bearer [a-f0-9]{64}$/.test(value))return false;
 const hash=async s=>new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)));
 const a=await hash(value),b=await hash('Bearer '+key);let diff=0;
 for(let i=0;i<a.length;i++)diff|=a[i]^b[i];return diff===0;
}
export default {async fetch(request,env){
 const u=new URL(request.url);
 if(u.origin!=='http://127.0.0.1:8791'||request.headers.has('Origin')||request.headers.has('X-Forwarded-Host')||request.headers.has('Forwarded'))return err('LOOPBACK_REQUIRED',403);
 if(env?.OPERATOR_IMPORT_ENABLED!=='1'||env.ZERO_COST_CONFIRMED!=='1'||!env.MEDIA_BUCKET||typeof env.OPERATOR_IMPORT_KEY!=='string'||!/^[a-f0-9]{64}$/.test(env.OPERATOR_IMPORT_KEY))return err('DISABLED',503);
 if(!await authorized(request.headers.get('Authorization'),env.OPERATOR_IMPORT_KEY))return err('ACCESS_DENIED',401);
 if(request.method!=='POST')return err('METHOD_NOT_ALLOWED',405);
 const match=/^\/promote\/(readalong|narration)$/.exec(u.pathname);
 if(!match||u.search)return err('NOT_FOUND',404);
 if(request.body!==null)return err('BODY_NOT_ALLOWED',400);
 try{return reply(await promotePrivateMedia(env.MEDIA_BUCKET,manifest,match[1]));}
 catch{return err('IMPORT_UNAVAILABLE',503);}
}};
