// Temporary operator-only bridge to the previously tested checksum-bound import.
// No arbitrary keys, uploads, external API calls, video import, checkout, or user data.
import {promotePrivateMedia} from './private_media_import.mjs';
export const IMPORT_PATH='/sandbox/operator-audio-import';
export const PINNED_MANIFEST=Object.freeze({schema:1,mode:'PRIVATE_IMPORTED_PREVIEW',release_allowed:false,assets:Object.freeze({
  readalong:Object.freeze({bytes:1669069,sha256:'03c575ede0c3597b04aee8a8d465d7ae30943d51cc62fc8916beab18b8b55f76'}),
  narration:Object.freeze({bytes:5760044,sha256:'3c083aac722481845e5b89b5be1cacc45d0b92b92eb1870e190ad04419a8bd09'}),
  video:Object.freeze({bytes:33700804,sha256:'5aaf9e98604146d7021b84bcef2f576dc2d82eb5dcaf5d8bdfa0403023b60f2c'})
})});
const headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex, nofollow','Content-Security-Policy':"default-src 'none'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'"};
const reply=(s,status=200,extra={})=>new Response(s,{status,headers:{...headers,'Content-Type':'text/plain; charset=utf-8',...extra}});
function page(body,status=200){return reply('<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Аудио файлын хувийн импорт</title><main><p><a href="/">MY STORY AI</a></p>'+body+'</main></html>',status,{'Content-Type':'text/html; charset=utf-8'});}
async function fixedBody(req){
 const len=req.headers.get('Content-Length'); if(len!==null&&(!/^\d{1,2}$/.test(len)||Number(len)>64))return false;
 if(req.headers.get('Content-Type')?.split(';')[0].trim().toLowerCase()!=='application/x-www-form-urlencoded'||!req.body)return false;
 const reader=req.body.getReader();const buffer=new Uint8Array(64);let offset=0;
 try{while(true){const {done,value}=await reader.read();if(done)break;if(offset+value.length>64){await reader.cancel();return false;}buffer.set(value,offset);offset+=value.length;}return new TextDecoder().decode(buffer.subarray(0,offset))==='confirm=import-audio';}catch{return false;}finally{reader.releaseLock();}
}
export async function operatorMediaImportFetch(request,env,previewHandler,promote=promotePrivateMedia){
 const url=new URL(request.url);if(url.pathname!==IMPORT_PATH)return null;
 if(url.protocol!=='https:')return reply('HTTPS_REQUIRED',403);
 const gate=await previewHandler(new Request(new URL('/api/health',url),{headers:{Authorization:request.headers.get('Authorization')||''}}),env,{});
 if(gate.status!==200)return gate;
 if(url.search)return reply('NOT_FOUND',404);
 if(env.MEDIA_IMPORT_ENABLED!=='1'||env.MEDIA_PREVIEW_ENABLED!=='0'||env.MEDIA_AUDIO_PREVIEW_ENABLED==='1'||env.AUDIO_ORDER_SANDBOX_ENABLED==='1'||env.ORDER_SANDBOX_ENABLED!=='1'||!env.MEDIA_BUCKET)return reply('IMPORT_DISABLED',503);
 if(request.method==='GET')return page('<h1>Аудио файлын нэг удаагийн импорт</h1><p>Өмнө баталгаажуулсан хоёр файлыг (7.4 MB) эх хувийг өөрчлөхгүйгээр хамгаалалттай хуулбарт оруулна. Кино болон төлбөр идэвхжихгүй.</p><form method="post" action="'+IMPORT_PATH+'"><input type="hidden" name="confirm" value="import-audio"><button type="submit">EPUB, WAV файлуудыг импортлох</button></form>');
 if(request.method!=='POST')return reply('METHOD_NOT_ALLOWED',405,{Allow:'GET, POST'});
 if(request.headers.get('Origin')!==url.origin)return reply('ORIGIN_REQUIRED',403);
 if(!await fixedBody(request))return reply('INVALID_INPUT',400);
 try{
   const result=[];
   for(const id of ['readalong','narration']){
     const receipt=await promote(env.MEDIA_BUCKET,PINNED_MANIFEST,id);
     const expected=PINNED_MANIFEST.assets[id];
     if(receipt?.id!==id||receipt.bytes!==expected.bytes||receipt.sha256!==expected.sha256||receipt.release_allowed!==false||!['IMPORTED','REUSED'].includes(receipt.state))throw Error('RECEIPT_INVALID');
     result.push(receipt.state==='IMPORTED'?'шинээр импортлогдсон':'өмнөх баталгаатай хувилбар ашиглагдсан');
   }
   return page('<h1>Хоёр файл баталгаажлаа</h1><ul><li>EPUB — '+result[0]+'</li><li>WAV — '+result[1]+'</li></ul><p>Эх файлууд өөрчлөгдөөгүй. Аудио үйлчилгээг идэвхжүүлэхийг операторт мэдэгдэнэ үү.</p>');
 }catch{return page('<h1>Импорт бүрэн дуусаагүй.</h1><p>Дахин автоматаар оролдохгүй. Операторт мэдэгдэнэ үү.</p>',503);}
}
