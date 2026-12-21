import {readerScript} from './vendor/storia/reader.mjs';
import {styles} from './vendor/storia/guides.mjs';
export function studioPage(){
 return `<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Миний бүтээлүүд · MY STORY AI</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:850px;padding:24px;background:#f8f4eb;color:#163e39;font:16px/1.6 system-ui}
header,nav{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:8px}header{letter-spacing:.1em;font-weight:bold}
main,article{background:white;padding:clamp(16px,4vw,36px);border-radius:22px;margin:16px 0}
input,textarea,button,select,a{font:inherit;padding:10px 14px;border-radius:12px;border:1px solid #c4d5cb}
input,textarea,select{width:100%;display:block;margin-bottom:12px}input[type=checkbox]{width:auto;display:inline}
button,a{cursor:pointer;color:white;background:#195b50;text-decoration:none;margin:4px}button:disabled{background:#66746f}
img{max-width:175px;max-height:175px}#msg{color:#893a14}h1{line-height:1.15}article{white-space:pre-wrap}
@media print{body{background:white}header,main> :not(section),aside,nav,#msg{display:none}article,article[hidden]{display:block!important;break-before:page}}
</style><header>MY STORY AI<nav></nav></header><aside>Хаалттай туршилт · Зөвхөн зохиомол мэдээлэл, туршилтын зураг ашиглана уу.</aside>
<div role="status" id="msg"></div><main></main>
<script>
const styles=${JSON.stringify(styles)};
${readerScript}
`+String.raw`
const main=document.querySelector('main'),nav=document.querySelector('nav'),msg=document.querySelector('#msg');
let busy=false,dirty=false,ai=false;
function el(parent,tag,text=''){
 const n=document.createElement(tag);n.textContent=text;parent.append(n);return n;
}
async function act(fn){
 if(busy)return;
 busy=true;main.inert=true;nav.inert=true;msg.textContent='Түр хүлээнэ үү…';
 try{const note=await fn();msg.textContent=typeof note==='string'?note:''}
 catch(e){msg.textContent=e.message+' ';button(msg,'Дахин оролдох',fn)}
 finally{busy=false;main.inert=false;nav.inert=false}
}
function button(parent,text,fn){
 const b=el(parent,'button',text);b.type='button';b.onclick=()=>act(fn);return b;
}
function field(p,label,value='',type='text'){
 const n=el(el(p,'label',label),type==='long'?'textarea':'input');
 if(type!=='long')n.type=type;
 n.value=value;n.oninput=()=>dirty=true;return n;
}
async function api(path,method='GET',data,key){
 const file=data instanceof Blob;
 const res=await fetch('/api/'+path,{method,headers:{...(key?{'Idempotency-Key':key}:{}),'X-Story':'synthetic','Content-Type':file?data.type:'application/json'},body:file?data:JSON.stringify(data)});
 if(!res.ok)throw Error(({400:'Оруулсан утгаа шалгана уу.',401:'Нэвтрэх мэдээллээ шалгана уу.',409:'Бүртгэл давхардсан эсвэл бүтээл өөрчлөгдсөн байна.',413:'Зураг 2 МБ-аас их байна.',429:'Нэг минутын дараа дахин оролдоно уу.',503:'AI холболт баталгаажаагүй.'})[res.status]||'Хүсэлт амжилтгүй боллоо.');
 return res.json();
}
const leave=()=>!dirty||confirm('Хадгалаагүй өөрчлөлтөө орхих уу?');
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=''}};
function reset(title){
 dirty=false;main.replaceChildren();nav.replaceChildren();el(main,'h1',title);
}
function login(){
 reset('Нэвтрэх');
 const email=field(main,'Имэйл','','email'),password=field(main,'Нууц үг · 12–128 тэмдэгт','','password');
 for(const [label,path] of [['Нэвтрэх','login'],['Бүртгүүлэх','register']])button(main,label,async()=>{
  await api('auth/'+path,'POST',{email:email.value,password:password.value});
  dirty=false;await library();
 });
}
function menu(){
 button(nav,'Миний бүтээлүүд',()=>{if(leave())return library()});
 button(nav,'Гарах',async()=>{if(leave()){await api('auth/logout','POST');login()}});
}
async function library(){
 const me=await api('auth/me');ai=me.ai;
 const projects=await api('projects');
 reset('Миний бүтээлүүд');menu();
 button(main,'Шинэ бүтээл үүсгэх',()=>editor({profile:{characters:[]}}));
 for(const p of projects){
  const row=el(main,'div');
  button(row,'Нээх · '+new Date(p.updated_at).toLocaleString('mn-MN')+' · '+p.id.slice(0,6),()=>openProject(p.id));
 }
}
async function openProject(id){editor(await api('projects/'+id))}
function editor(p){
 reset(p.id?'Бүтээл засах':'Шинэ бүтээл');menu();
 const creationKey=crypto.randomUUID();
 const path='projects/'+p.id,profile=p.profile,fields={};
 for(const [k,label] of Object.entries({name:'Хүүхдийн нэр',age:'Нас · 3–17',temperament:'Зан чанар',interests:'Сонирхол',idea:'Үлгэрийн санаа'})){
  fields[k]=field(main,label,profile[k]??'',k==='age'?'number':k==='idea'?'long':'text');
 }
 const gender=el(el(main,'label','Хүйс'),'select');
 for(const [key,text] of Object.entries({unspecified:'Сонгоогүй',boy:'Хүү',girl:'Охин',other:'Бусад'}))el(gender,'option',text).value=key;
 gender.value=profile.gender||'unspecified';gender.onchange=()=>dirty=true;
 const group=el(main,'div'),cast=[];
 function add(c={}){
  if(cast.length>=8)throw Error('Найм хүртэл дүр нэмнэ.');
  cast.push([field(group,'Дүрийн нэр',c.name),field(group,'Тайлбар',c.description)]);
 }
 profile.characters.forEach(add);
 button(main,'Дүр нэмэх',()=>{add();dirty=true});
 button(main,'Хадгалах',async()=>{
  const data=Object.fromEntries(Object.entries(fields).map(([k,n])=>[k,n.value]));
  data.age=Number(data.age);data.gender=gender.value;data.characters=cast.map(([n,d])=>({name:n.value,description:d.value}));
  if(p.id&&dirty&&!confirm('Шинэ хувилбарт зураг, номыг дахин холбох шаардлагатай. Хадгалах уу?'))return;
  if(p.id&&!dirty)return 'Өөрчлөлт ороогүй.';
  const saved=p.id?await api(path,'PATCH',{profile:data,revision:p.revision}):await api('projects','POST',data,creationKey);
  await openProject(saved.id);return 'Хадгалагдлаа.';
 });
 button(main,'Буцах',()=>{if(leave())return library()});
 if(!p.id){el(main,'p','Мэдээллээ хадгалаад зураг оруулна уу.');return}
 el(main,'h2','Дүрийн зураг');
 [profile,...profile.characters].forEach((c,i)=>{
  const f=field(main,c.name,'','file');f.accept='image/png,image/jpeg';f.oninput=null;
  const image=el(main,'img');image.alt='';const asset=p.photos.find(x=>x.slot===i);
  if(asset)image.src='/api/'+path+'/photos/'+asset.photo;
  f.onchange=()=>{if(f.files[0]){const u=URL.createObjectURL(f.files[0]);image.onload=()=>URL.revokeObjectURL(u);image.src=u}};
  button(main,'Зураг оруулах',async()=>{
   if(dirty||!f.files[0])throw Error('Мэдээллээ хадгалж, зураг сонгоно уу.');
   const file=f.files[0];
   if(file.size>8388608||!['image/png','image/jpeg'].includes(file.type))throw Error('8 МБ хүртэлх PNG эсвэл JPEG зураг сонгоно уу.');
   const bitmap=await createImageBitmap(file);
   const scale=Math.min(1,800/Math.max(bitmap.width,bitmap.height));
   const canvas=document.createElement('canvas');
   canvas.width=Math.max(1,Math.round(bitmap.width*scale));canvas.height=Math.max(1,Math.round(bitmap.height*scale));
   canvas.getContext('2d').drawImage(bitmap,0,0,canvas.width,canvas.height);
   bitmap.close();
   const clean=await new Promise(resolve=>canvas.toBlob(resolve,'image/png'));
   if(!clean)throw Error('Зургийг дахин сонгоно уу.');
   const result=await api(path+'/photos?revision='+p.revision+'&slot='+i,'POST',clean);
   image.src='/api/'+path+'/photos/'+result.id;f.value='';return 'Зургийг хадгаллаа.';
  });
 });
 if(p.book){button(main,'Ном нээх',()=>{if(leave())reader(p)});return}
 if(!ai){el(main,'button','Үлгэр зохиох').disabled=true;el(main,'p','Дүр баталгаажуулах үйлчилгээ, AI-ийн үнэгүй квот холбогдоогүй.');return}
 const lesson=field(main,'Сургамж'),genre=field(main,'Төрөл'),style=el(main,'select');
 ['3D хүүхэлдэйн кино','Усан будаг','Тосон харандаа','Комик','Пиксел','Цаасан хайчилбар'].forEach((v,i)=>el(style,'option',v).value=i?styles[i-1]:v);
 lesson.oninput=genre.oninput=null;
 const consent=field(main,'Зохиомол мэдээллийг AI-д илгээхийг зөвшөөрч байна.','','checkbox');consent.oninput=null;
 button(main,'Үлгэр зохиох',async()=>{
  if(dirty||!consent.checked)throw Error('Өөрчлөлтөө хадгалж, зөвшөөрлөө шалгана уу.');
  await api(path+'/book','POST',{revision:p.revision,mode:'fast',consent:true,lesson:lesson.value,genre:genre.value,visualTheme:style.value});
  await openProject(p.id);
 });
}
function reader(p){
 const b=p.book,path='projects/'+p.id;
 reset('Номын эх');menu();
 el(main,'h2','Бичвэр засах');
 const title=field(main,'Гарчиг',b.title);
 const texts=b.pages.map(page=>field(main,'Хуудас '+page.number,page.text,'long'));
 button(main,'Засварыг хадгалах',async()=>{
  await api(path+'/book','PATCH',{title:title.value,texts:texts.map(t=>t.value),revision:p.revision,version:p.bookVersion});
  reader(await api(path));return 'Засварыг хадгаллаа.';
 });
 button(main,'Буцах',()=>{if(leave())editor(p)});
 button(main,'PDF хэвлэх',()=>{if(dirty)throw Error('Эхлээд хадгална уу.');window.print()});
 const link=el(main,'a','EPUB · бичвэр');link.href='/api/'+path+'/epub';
 link.onclick=e=>{if(dirty){e.preventDefault();msg.textContent='Эхлээд хадгална уу.'}};
 const preview=el(main,'section');el(preview,'h2',b.title);
 mountReader(preview,b.pages);
 main.querySelector('h1').after(preview);
}
act(async()=>{try{await library()}catch{login()}});
</script></html>`;
}
