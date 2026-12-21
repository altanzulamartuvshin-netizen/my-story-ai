import {getProject} from './project_storage.mjs';
const MAX=2*1024*1024;
export async function putPhoto(db,bucket,owner,projectId,bytes,mime){
 if(!await getProject(db,owner,projectId))throw Error('NOT_FOUND');
 if(!(bytes instanceof Uint8Array)||bytes.length<12||bytes.length>MAX)throw Error('INVALID_SIZE');
 const jpeg=mime==='image/jpeg'&&bytes[0]===255&&bytes[1]===216&&bytes[2]===255&&bytes.at(-2)===255&&bytes.at(-1)===217;
 const png=mime==='image/png'&&[137,80,78,71,13,10,26,10].every((v,i)=>bytes[i]===v);
 if(!jpeg&&!png)throw Error('INVALID_IMAGE');
 const id=crypto.randomUUID(),key='story-projects/'+projectId+'/'+id;
 await bucket.put(key,bytes,{httpMetadata:{contentType:mime,cacheControl:'private, no-store'}});
 try{await db.prepare('INSERT INTO story_project_photos(id,project_id,object_key,mime,bytes) VALUES(?,?,?,?,?)').bind(id,projectId,key,mime,bytes.length).run();}
 catch(e){await bucket.delete(key);throw e;}
 return {id,mime,bytes:bytes.length};
}
export async function getPhoto(db,bucket,owner,projectId,id){
 if(!await getProject(db,owner,projectId))return null;
 const row=await db.prepare('SELECT object_key,mime FROM story_project_photos WHERE id=? AND project_id=?').bind(id,projectId).first();
 if(!row)return null;
 const obj=await bucket.get(row.object_key);if(!obj)return null;
 return new Response(obj.body,{headers:{'Content-Type':row.mime,'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Content-Security-Policy':"default-src 'none'"}});
}
