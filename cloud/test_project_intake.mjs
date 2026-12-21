import test from 'node:test';
import assert from 'node:assert/strict';
import {sql,env,services,origin,book} from './studio_test_support.mjs';
import {writeFileSync} from 'node:fs';
import {studioFetch} from './project_intake.mjs';

function client(){
 let cookie='';
 return async(path,method='GET',data,expected=200,extra={})=>{
  const img=data instanceof Uint8Array;
  const req=new Request(origin+'/api/'+path,{method,headers:{cookie,origin,'X-Story':'synthetic','Content-Type':img?'image/png':'application/json',...extra},body:img?data:JSON.stringify(data)});
  const res=await studioFetch(req,env,services);
  assert.equal(res.status,expected,path);
  if(res.headers.has('set-cookie')){
   const h=res.headers.get('set-cookie');assert.match(h,/HttpOnly; Secure; SameSite=Strict/);
   cookie=h.split(';')[0];
  }
  return res;
 };
}
const a=client(),b=client(),user={email:'a@example.invalid',password:'mock-password-1'},profile={name:'Мөнхнаран',age:5,gender:'unspecified',temperament:'',interests:'',idea:"' <script> DROP TABLE studio_accounts",characters:[{name:'Шидэт цагаан туулай',description:'Сониуч'}]};
const png=Buffer.from('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=','base64');
let path;
test('default off',async()=>assert.equal((await studioFetch(new Request(origin+'/studio'),{})).status,404));
test('session required',()=>a('projects','GET',undefined,401));
test('csrf denied',()=>a('auth/register','POST',user,403,{origin:'https://other.test'}));
test('accounts',async()=>{
 await a('auth/register','POST',user);
 await b('auth/register','POST',{...user,email:'b@example.invalid'});
 assert.notEqual(sql.prepare('select verifier from studio_accounts').get().verifier,user.password);
});
test('profile created and isolated',async()=>{
 path='projects/'+(await (await a('projects','POST',profile,201)).json()).id;
 await b(path,'GET',undefined,404);
 assert.deepEqual(await (await b('projects')).json(),[]);
});
test('logout, bad password and reopen',async()=>{
 await a('auth/logout','POST');await a(path,'GET',undefined,401);
 await a('auth/login','POST',{...user,password:'wrong-password'},401);
 await a('auth/login','POST',user);
 assert.deepEqual((await (await a(path)).json()).profile,profile);
});
test('revision mismatch',async()=>{
 await a(path,'PATCH',{profile,revision:1});
 await a(path,'PATCH',{profile,revision:1},409);
});
test('invalid image',()=>a(path+'/photos?slot=1&revision=2','POST',Buffer.alloc(32),400));
test('private R2 read',async()=>{
 const pid=(await (await a(path+'/photos?slot=1&revision=2','POST',png,201)).json()).id;
 const url=path+'/photos/'+pid;
 await b(url,'GET',undefined,404);
 assert.deepEqual(Buffer.from(await (await a(url)).arrayBuffer()),png);
});
test('consent then mock book',async()=>{
 const input={revision:2,mode:'fast',genre:book.genre,visualTheme:book.visualTheme,lesson:book.lesson};
 await a(path+'/book','POST',input,503);
 await a(path+'/book','POST',{...input,consent:true},201);
 await b(path+'/epub','GET',undefined,404);
});
test('book edit, reopen and export',async()=>{
 const data={title:'Сар & <од>',texts:book.pages.map(p=>p.text),revision:2,version:1};
 await a(path+'/book','PATCH',data);await a(path+'/book','PATCH',data,409);
 assert.equal((await (await a(path)).json()).book.title,data.title);
 const bytes=Buffer.from(await (await a(path+'/epub')).arrayBuffer());
 assert.equal(bytes.readUInt32LE(),0x04034b50);assert.ok(bytes.includes('Сар &amp; &lt;од&gt;'));
 if(process.env.TEST_EPUB)writeFileSync(process.env.TEST_EPUB,bytes);
});
test('expired session',async()=>{sql.exec('UPDATE studio_sessions SET expires=0');await a(path,'GET',undefined,401)});
test('rate limit',async()=>{for(let i=0;i<3;i++)await a('auth/login','POST',user);await a('auth/login','POST',user,429)});
test('reject appended data and corrupted PNG',async()=>{
 const {checkPng}=await import('./studio_image.mjs');
 assert.throws(()=>checkPng(Buffer.concat([png,png])));
 const damaged=Buffer.from(png);damaged[20]=244;
 assert.throws(()=>checkPng(damaged));
});
test('sandbox gate and existing bindings',async()=>{
 const {studioRouter}=await import('./studio_router.mjs');
 const worker=studioRouter({fetch:()=>new Response('legacy')});
 const config={STORY_STUDIO:'synthetic',ORDER_DB:env.PROJECT_DB,MEDIA_BUCKET:env.PROJECT_PHOTOS,STORY_PEPPER:env.STORY_PEPPER,PREVIEW_KEY:'a'.repeat(36)};
 const req=new Request(origin+'/studio');
 assert.equal(await (await worker.fetch(req,{})).text(),'legacy');
 assert.equal((await worker.fetch(req,config)).status,401);
 const authenticated=new Request(req,{headers:{Authorization:'Basic '+btoa('preview:'+config.PREVIEW_KEY)}});
 assert.equal((await worker.fetch(authenticated,config)).status,200);
 assert.equal(await (await worker.fetch(new Request(origin+'/reader'),config)).text(),'legacy');
});
test('idempotent create and asset retention',async()=>{
 const c=client();
 await c('auth/register','POST',{...user,email:'c@example.invalid'});
 const key={'Idempotency-Key':crypto.randomUUID()};
 const create=async()=> (await (await c('projects','POST',profile,201,key)).json()).id;
 const id=await create();
 assert.equal(await create(),id);
 const p='projects/'+id;
 await c(p+'/photos?revision=1&slot=1','POST',png,201);
 await c(p,'PATCH',{revision:1,profile:{...profile,idea:'Сар'}});
 assert.equal((await (await c(p)).json()).photos.length,1);
 await c(p,'PATCH',{revision:2,profile:{...profile,characters:[]}});
 assert.equal((await (await c(p)).json()).photos.length,0);
});
