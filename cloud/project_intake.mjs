import {checkPng} from './studio_image.mjs';
import {login,session,sessionCookie,limit,deny} from './project_auth.mjs';
import {getProject,listProjects,createProject,updateProject} from './project_storage.mjs';
import {putPhoto,getPhoto} from './project_media.mjs';
import {generateBook} from './unified_story_engine.mjs';
import {validateStory} from './story_pipeline.mjs';
import {inspectStoryQuality} from './story_quality.mjs';
import {studioPage} from './project_ui.mjs';
import {epub} from './book_export.mjs';

const headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer'};
const json=(value,status=200,extra={})=>Response.json(value,{status,headers:{...headers,...extra}});
async function bytes(req,max){
 if(Number(req.headers.get('Content-Length'))>max)deny(413);
 const reader=req.body?.getReader();
 if(!reader)deny(400);
 const out=new Uint8Array(max);
 let n=0;
 for(;;){
  const {done,value}=await reader.read();
  if(done)break;
  if(n+value.length>max){await reader.cancel();deny(413)}
  out.set(value,n);n+=value.length;
 }
 return out.slice(0,n);
}
async function body(req){
 if(req.headers.get('content-type')?.split(';')[0]!=='application/json')deny(415);
 const raw=await bytes(req,65536);
 try{const v=JSON.parse(new TextDecoder().decode(raw));if(v&&typeof v==='object'&&!Array.isArray(v))return v}catch{}
 deny(400);
}
const match=(a,b)=>{if(a!==b)deny(409)};
async function route(req,env,services){
 const db=env.PROJECT_DB,bucket=env.PROJECT_PHOTOS;
 const url=new URL(req.url),path=url.pathname,m=req.method;
 if(env.STORY_STUDIO!=='synthetic'||!db||!bucket||typeof env.STORY_PEPPER!=='string'||env.STORY_PEPPER.length<32||url.protocol!=='https:')deny(404);
 if(m!=='GET'&&(req.headers.get('Origin')!==url.origin||req.headers.get('X-Story')!=='synthetic'))deny(403);
 if(path==='/studio'&&m==='GET')return new Response(studioPage(),{headers:{...headers,'Content-Type':'text/html;charset=utf-8','Content-Security-Policy':"default-src 'none'; connect-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src 'self' blob:; base-uri 'none'; frame-ancestors 'none'; form-action 'none'"}});
 if(m==='POST'&&/^\/api\/auth\/(register|login)$/.test(path)){
  const cookie=await login(db,req,env.STORY_PEPPER,path.split('/').pop(),await body(req));
  return json({ok:true},200,{'Set-Cookie':cookie});
 }
 const {owner,token}=await session(db,req);
 if(path==='/api/auth/logout'&&m==='POST'){
  await db.prepare('DELETE FROM studio_sessions WHERE token=?').bind(token).run();
  return json({ok:true},200,{'Set-Cookie':sessionCookie('',0)});
 }
 if(path==='/api/auth/me'&&m==='GET')return json({signedIn:true,ai:!!services?.resolve});
 if(m!=='GET')await limit(db,'write:'+owner,40);
 if(path==='/api/projects'){
  if(m==='GET')return json(await listProjects(db,owner));
  if(m==='POST')return json(await createProject(db,owner,await body(req),req.headers.get('Idempotency-Key')),201);
 }
 const parts=path.match(/^\/api\/projects\/([a-f0-9-]{36})(?:\/(photos|book|epub)(?:\/([a-f0-9-]{36}))?)?$/);
 if(!parts)deny(404);
 const [,id,resource,pid]=parts;
 const project=await getProject(db,owner,id);
 if(!project)deny(404);
 const {profile,revision}=project;
 if(!resource&&m==='PATCH'){
  const data=await body(req);
  const result=await updateProject(db,owner,id,data.profile,data.revision);
  if(!result)deny(409);
  return json(result);
 }
 if(resource==='photos'){
  if(pid&&m==='GET')return await getPhoto(db,bucket,owner,id,pid)??deny(404);
  if(!pid&&m==='POST'){
   match(url.searchParams.get('revision'),String(revision));
   const slot=Number(url.searchParams.get('slot')??-1);
   if(!Number.isInteger(slot)||slot<0||slot>profile.characters.length)deny(400);
   const data=await bytes(req,2097152);
   if(req.headers.get('Content-Type')!=='image/png')deny(415);
   checkPng(data);
   const photo=await putPhoto(db,bucket,owner,id,data,req.headers.get('Content-Type'));
   try{
    await db.prepare('INSERT INTO studio_assets VALUES(?,?,?,?) ON CONFLICT(project,slot,revision) DO UPDATE SET photo=excluded.photo').bind(id,slot,revision,photo.id).run();
   }catch(err){
    await db.prepare('DELETE FROM story_project_photos WHERE id=? AND project_id=?').bind(photo.id,id).run();
    await bucket.delete('story-projects/'+id+'/'+photo.id);
    throw err;
   }
   return json(photo,201);
  }
  deny(405);
 }
 if(pid)deny(404);
 const photos=(await db.prepare('SELECT slot,photo FROM studio_assets WHERE project=? AND revision=?').bind(id,revision).all()).results;
 const saved=await db.prepare('SELECT book,version FROM studio_books WHERE project=? AND revision=?').bind(id,revision).first();
 const book=saved?JSON.parse(saved.book):null;
 if(!resource&&m==='GET')return json({...project,photos,book,bookVersion:saved?.version});
 if(resource==='epub'&&book&&m==='GET')return new Response(epub(book),{headers:{...headers,'Content-Type':'application/epub+zip','Content-Disposition':'attachment; filename=story.epub'}});
 if(resource==='book'&&m==='POST'){
  const input=await body(req);
  match(input.revision,revision);
  if(saved)deny(409);
  if(!services?.resolve||input.consent!==true)deny(503);
  const context=await services.resolve({owner,projectId:id,revision,photos});
  if(!context||context.providerOptions?.ownerId!==owner)deny(403);
  const generated=await generateBook({projectId:id,profile,mode:input.mode,genre:input.genre,lesson:input.lesson,
   visualTheme:input.visualTheme,approvedCast:context.approvedCast,providerOptions:{...context.providerOptions,signal:req.signal}});
  const result=await db.prepare('INSERT OR IGNORE INTO studio_books(project,revision,book) SELECT id,revision,? FROM story_projects WHERE id=? AND owner_id=? AND revision=?').bind(JSON.stringify(generated),id,owner,revision).run();
  if(!result.meta.changes)deny(409);
  return json(generated,201);
 }
 if(resource==='book'&&book&&m==='PATCH'){
  const data=await body(req);
  match(data.revision,revision);match(data.version,saved.version);
  if(!Array.isArray(data.texts)||data.texts.length!==12)deny(400);
  book.title=data.title;
  book.pages.forEach((page,i)=>{page.text=page.narration=data.texts[i]});
  validateStory(book);
  book.quality=inspectStoryQuality(book,profile.age);
  book.sceneReviewRequired=true;
  const result=await db.prepare('UPDATE studio_books SET book=?,version=version+1 WHERE project=? AND revision=? AND version=? AND EXISTS(SELECT 1 FROM story_projects WHERE id=? AND owner_id=? AND revision=?)').bind(JSON.stringify(book),id,revision,data.version,id,owner,revision).run();
  if(!result.meta.changes)deny(409);
  return json(book);
 }
 deny(404);
}
export async function studioFetch(request,env,services){
 try{return await route(request,env,services)}
 catch(e){
  const status=[400,401,403,404,405,409,413,415,429,503].includes(e.status)?e.status:/^(INVALID_|CAST_|UNAPPROVED|MONGOLIAN_|DUPLICATE_)/.test(e.message)?400:500;
  return json({error:status},status);
 }
}
