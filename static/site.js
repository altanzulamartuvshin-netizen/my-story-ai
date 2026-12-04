'use strict';
const $=id=>document.getElementById(id);
const STYLES={
  A:'A · Тод 2D',
  B:'B · Зөөлөн усан будаг',
  C:'C · Дулаан 3D'
};
const STYLE_TEXT={
  A:'Цэвэр хүрээ, илэрхийлэлтэй дүр, тэнцвэртэй тод өнгө, энгийн дэвсгэр, тод гол үйлдэл.',
  B:'Усан будгийн барзгар, зөөлөн бийр, дулаан байгалийн гэрэл, цаасны бүтэц.',
  C:'Дулаан 3D дүр, бөөрөнхий нүүр, илэрхий нүд, буржгар үс, даавуун бүтэц, зөөлөн гэрэл.'
};
const CAN_BUILD=['PILOT_AUTHORIZED','SANDBOX_PAID','PAID'];
const PAY={UNPAID:'Төлөөгүй',PAID:'Банк баталгаажсан',SANDBOX_PAID:'Sandbox баталгаажсан',PILOT_AUTHORIZED:'Туршилт · мөнгө аваагүй',REFUNDED:'Буцаагдсан',REFUND_REQUESTED:'Буцаалт хүсэгдсэн'};
const NAV=[
 ['home','Нүүр'],['create','Үлгэр бүтээх'],['topics','Хөгжлийн сэдвүүд'],['examples','Жишээ ном'],
 ['children','Миний хүүхдүүд'],['orders','Миний захиалга'],['library','Миний номын сан'],
 ['profile','Профайл'],['help','Тусламж'],['privacy','Нууцлал']
];
let me=null,health=null,timer=0,booted=false;
function el(tag,txt,cls){const e=document.createElement(tag);if(txt!=null)e.textContent=txt;if(cls)e.className=cls;return e;}
function btn(label,fn,kind='primary'){const b=el('button',label,kind);b.type='button';b.onclick=async ev=>{b.disabled=true;try{clearMsg();await fn(ev);}catch(err){fail(err.message);}finally{b.disabled=false;}};return b;}
function clearMsg(){const m=$('message');m.textContent='';m.className='';}
function fail(s){const m=$('message');m.textContent=s;m.className='error';}
function route(){const raw=(location.hash||'#/home').replace(/^#\/?/,'').split('/');return {name:raw[0]||'home',id:raw[1]||''};}
async function api(path,body,opts={}){
  const headers=Object.assign({},opts.headers||{});
  const o={credentials:'same-origin',headers};
  if(body!==undefined){o.method='POST';headers['Content-Type']=opts.raw?'':headers['Content-Type']||'application/json';headers['X-Story-Local']='1';o.body=opts.raw?body:JSON.stringify(body);if(!opts.raw)headers['Content-Type']='application/json';}
  const url=path.startsWith('/api')?path:'/api'+(path.startsWith('/')?path:'/'+path);
  const r=await fetch(url,o);
  const ct=r.headers.get('Content-Type')||'';
  const data=ct.includes('json')?await r.json():null;
  if(!r.ok)throw Error((data&&data.error)||('Алдаа '+r.status));
  return data;
}
async function boot(){
  try{health=await api('/health');}catch(e){health={live_ready:false,print_commercial_ready:false};fail(e.message);}
  try{me=await api('/me');}catch{me=null;}
  drawNav();
  booted=true;
  await render();
}
function drawNav(){
  const nav=$('nav');nav.replaceChildren();
  const items=NAV.filter(([k])=>me||['home','examples','help','privacy','login'].includes(k));
  if(me?.role==='admin')items.push(['admin','Админ']);
  if(!me)items.push(['login','Нэвтрэх']);
  const cur=route().name;
  for(const [k,label] of items){const a=el('a',label);a.href='#/'+k;if(k===cur)a.setAttribute('aria-current','page');a.onclick=()=>nav.classList.remove('open');nav.append(a);}
  $('logout').hidden=!me;
}
$('navToggle').onclick=()=>{const n=$('nav');const open=!n.classList.contains('open');n.classList.toggle('open',open);$('navToggle').setAttribute('aria-expanded',String(open));};
$('logout').onclick=async()=>{try{await api('/logout',{});}catch(e){fail(e.message);}me=null;location.hash='#/home';};
window.addEventListener('hashchange',()=>{if(!booted)return;clearTimeout(timer);drawNav();render();});

function shell(title,kicker){const box=el('section');if(kicker)box.append(el('p',kicker,'kicker'));box.append(el('h1',title));return box;}
function banner(){
  const b=el('div',undefined,'banner');
  const live=(health?.live_ready||health?.local_qwen_ready||health?.local_flux_ready)?'AI горимын тохиргоо байна. Бодит provider, квот, чанарыг тусад нь шалгана.':'Бодит AI BLOCKED. Доорх демо нь зохиомол fixture — AI бүтээгдэхүүн биш.';
  b.append(el('strong',live));
  b.append(el('p','Хэвлэл: 210×210 мм, 3 мм bleed, 10–15 мм аюулгүй зай, 300 DPI. 1024 px зурагт хиймэл пиксел нэмэхгүй, хэвлэх хэмжээг багасгана. Хэвлэлийн газрын баталгаа шаардлагатай. QPay: LIVE_PAYMENT_BLOCKED. Бодит мөнгө шилжихгүй.'));
  return b;
}
function home(){
  const s=shell('Миний хүүхэд, миний үлгэр.','Хувийн зурагт ном');
  const grid=el('div','','hero');
  const left=el('div');left.append(el('p','Асран хамгаалагчийн зөвшөөрөлтэйгөөр хүүхдийн хоч, асуулга, судалгааны сэдэв, гурван үлгэрийн санаа, гурван загвар, мастер дүр, захиалга, төлбөр, номын санг нэг урсгалаар холбоно.','lede'));left.append(banner());
  const go=el('div','','actions');go.append(linkBtn(me?'Үлгэр бүтээх':'Бүртгүүлж эхлэх',me?'#/create':'#/login','primary'),linkBtn('Жишээ ном','#/examples','ghost'));left.append(go);grid.append(left);
  const card=el('div','','card');card.append(el('h2','Гурван загвар'));card.append(el('p','Эдгээр зураг нь AI биш fixture жишээ. Бодит ном таны баталгаажсан захиалгаас гарна.','muted'));
  const styles=el('div','','styles');
  for(const [k,name,file] of [['A','Тод 2D','a'],['B','Усан будаг','b'],['C','Дулаан 3D','c']]){const f=el('figure');const im=el('img');im.src='/media/style-'+file+'.png';im.alt=name+' · AI биш fixture';const c=el('figcaption',k+' · '+name);f.append(im,c);styles.append(f);}
  card.append(styles);grid.append(card);s.append(grid);
  const cards=el('div','','cards three');
  for(const [t,p] of [['Судалгааны суурь','11 сэдэв, 5 эх сурвалж. Мэргэжлийн хяналт: NOT_REVIEWED. Онош биш.'],['Төлбөр','Үнэ, нэхэмжлэх, банкны заавар, sandbox. Төлөвийг зөвхөн админ батална.'],['Нууцлал','Бодит хүүхдийн зураг гадаад AI-д гарахгүй. Зөвшөөрөл цуцлахад материал устана, санхүүгийн бүртгэл үлдэнэ.']]){const c=el('article','','card');c.append(el('h3',t),el('p',p,'muted'));cards.append(c);}
  s.append(cards);return s;
}
function linkBtn(label,href,kind){const a=el('a',label,kind);a.href=href;return a;}
function loginView(){
  const s=shell('Нэвтрэх','Бүртгэл');
  const form=el('form','','card');form.id='auth';
  const u=el('input');u.id='username';u.required=true;u.minLength=3;u.maxLength=32;u.autocomplete='username';
  const p=el('input');p.id='password';p.type='password';p.required=true;p.minLength=12;p.maxLength=128;p.autocomplete='current-password';
  form.append(labelOf('Хэрэглэгчийн нэр',u),labelOf('Нууц үг · 12-оос дээш тэмдэгт',p));
  const acts=el('div','','actions');
  const enter=btn('Нэвтрэх',async()=>{await api('/login',{username:u.value,password:p.value});p.value='';me=await api('/me');location.hash=me.role==='admin'?'#/admin':'#/create';});
  const sign=btn('Бүртгүүлэх',async()=>{await api('/signup',{username:u.value,password:p.value});await api('/login',{username:u.value,password:p.value});p.value='';me=await api('/me');location.hash='#/create';},'ghost');sign.id='signup';
  acts.append(enter,sign);form.append(acts);
  form.onsubmit=e=>{e.preventDefault();enter.click();};
  s.append(form);
  if(health?.demo_admin){const n=el('div','','banner');n.append(el('strong','Зөвхөн энэ локал харагдац. Production нууц биш.'));n.append(el('p','Туршилтын админ: '+health.demo_admin.username+' / '+health.demo_admin.password+'. Sandbox төлбөрийг батлахад ашиглана. Бодит мөнгө бүү шилжүүл.'));s.append(n);}
  const w=el('div');w.id='workspace';w.hidden=true;s.append(w);
  return s;
}
function labelOf(text,input){const l=el('label',text);l.append(input);return l;}
function field(id,label,kind='text',attrs={}){const input=el(kind==='textarea'?'textarea':'input');if(kind!=='textarea')input.type=kind;input.id=id;Object.assign(input,attrs);return labelOf(label,input);}
async function createView(){
  const s=shell('Үлгэр бүтээх','Хүүхэд → зураг → асуулга → судалгаа → 3 санаа → 3 загвар → мастер → төлбөр');
  s.append(banner());
  if(!me){s.append(el('p','Эхлээд нэвтэрнэ үү.'));s.append(linkBtn('Нэвтрэх','#/login','primary'));return s;}
  if(me.role!=='customer'){s.append(el('p','Захиалгыг хэрэглэгчийн бүртгэл үүсгэнэ. Админ баталгаажуулалт, үнэ, буцаалт дээр ажиллана.'));return s;}
  const form=el('form','','card');form.id='childForm';
  const nick=el('input');nick.id='nickname';nick.maxLength=25;nick.required=true;nick.placeholder='Жишээ: Наран';
  const age=el('input');age.id='ageMonths';age.type='number';age.min='0';age.max='131';age.value='36';age.required=true;
  const mode=el('select');mode.id='profileMode';mode.append(opt('description','Зохиомол дүр · fixture боломжтой'),opt('photo','Зурагтай лавлагаа · AI эрхгүй бол захиалга хаагдана'));
  const subject=el('select');subject.id='subjectType';subject.append(opt('','Төрөл сонгоно уу'),opt('synthetic','Зөвхөн зохиомол, бодит хүүхэд биш'),opt('real','Бодит хүүхэд · зөвхөн хамгаалалттай offline Qwen'));
  subject.options[2].disabled=!health?.real_local_ready||!!health?.description_only;
  if(health?.description_only){subject.value='synthetic';mode.value='description';mode.options[1].disabled=true;}
  subject.onchange=()=>{if(subject.value==='real')mode.value='photo';};
  mode.onchange=()=>{if(mode.value!=='photo'&&subject.value==='real')subject.value='';};
  const interest=el('select');interest.id='profileInterest';for(const [v,t] of [['art','Зураг'],['garden','Цэцэрлэг'],['toys','Тоглоом'],['animals','Амьтан'],['music','Хөгжим']])interest.append(opt(v,t));
  const goal=el('textarea');goal.id='goal';goal.maxLength=220;goal.placeholder='Жишээ: тусламж хүсэх';
  const visualLabels={"gender":"Хүйс (сонголттой)","hair_color":"Үсний өнгө","hair_style":"Үсний засалт","eye_color":"Нүдний өнгө","skin_tone":"Арьсны өнгө","face_shape":"Царайны ерөнхий онцлог","outfit_style":"Хувцас"};
  const visualOptions={"gender":[["girl","Охин"],["boy","Хүү"],["other","Бусад"]],"hair_color":[["black","Хар"],["brown","Хүрэн"],["blond","Шаргал"],["red","Улаавтар"]],"hair_style":[["short","Богино, шулуун"],["long","Урт, шулуун"],["curly","Буржгар"],["braids","Сүлжсэн"],["wavy","Долгионтой"]],"eye_color":[["brown","Бор"],["black","Хар хүрэн"],["hazel","Цайвар бор"],["blue","Цэнхэр"],["green","Ногоон"]],"skin_tone":[["light","Цайвар"],["medium","Дунд"],["tan","Бордуу"],["dark","Бор"]],"face_shape":[["round","Дугуй"],["oval","Зууван"],["freckles","Сэвхтэй"]],"outfit_style":[["green","Ногоон хүрэм, шар алчуур"],["blue","Цэнхэр цамц, бараан өмд"],["red","Улаан цамц, цэнхэр өмд"],["traditional","Монгол дээл"]]};
  const visuals={};const visualGrid=el('div','','split');
  for(const [key,choices] of Object.entries(visualOptions)){
    const select=el('select');select.id=key;select.append(opt('','Сонгохгүй'));
    for(const [v,t] of choices)select.append(opt(v,t));
    if(key==='hair_color')select.value='black';
    visuals[key]=select;visualGrid.append(labelOf(visualLabels[key],select));
  }
  const interests=el('input');interests.maxLength=120;interests.id='interests';
  const notes=el('textarea');notes.maxLength=120;notes.id='appearance';
  const pageCount=el('select');pageCount.id='pageCount';pageCount.append(opt('13','12 хуудас + хавтас'),opt('10','9 хуудас + хавтас'));
  const cast=el('div','','card');cast.append(el('h3','Нэмэлт дүр нэмэх (сонголттой)'));
  const companionKind=el('select');companionKind.id='companionKind';companionKind.append(opt('','Нэмэхгүй'),opt('general','Ерөнхий туслах дүр · fixture'),opt('personalized','Хувьчилсан дүр · зөвхөн бүртгэл'));
  const companionRole=el('select');companionRole.id='companionRole';
  for(const [v,t] of [['mother','Ээж'],['father','Аав'],['sister','Эгч'],['brother','Ах'],['grandmother','Эмээ'],['grandfather','Өвөө'],['friend','Найз'],['cat','Муур'],['dog','Нохой'],['rabbit','Туулай']])companionRole.append(opt(v,t));
  const companionName=el('input');companionName.id='companionName';companionName.maxLength=20;companionName.placeholder='Зөвхөн зохиомол хоч';
  const companionLook=el('select');companionLook.id='companionLook';companionLook.append(opt('','Ерөнхий төрх'),opt('black_hair','Хар үстэй'),opt('brown_hair','Хүрэн үстэй'),opt('blond_hair','Шаргал үстэй'),opt('white_fur','Цагаан зүстэй'),opt('brown_fur','Бор зүстэй'),opt('black_fur','Хар зүстэй'));
  function updateCast(){companionRole.disabled=companionName.disabled=!companionKind.value;companionLook.disabled=companionKind.value!=='personalized';if(companionLook.disabled)companionLook.value='';}
  companionKind.onchange=updateCast;updateCast();
  cast.append(labelOf('Нэмэлт дүрийн төрөл',companionKind),labelOf('Үүрэг',companionRole),labelOf('Зохиомол хоч',companionName),labelOf('Төрхийн сонголт',companionLook),el('p','Нэг нэмэлт дүр, зураггүй зохиомол 13 хуудаст ном. Ерөнхий дүр 11-р өгүүлэмжид гарна (AI биш). Хувьчилсан дүр хадгалагдах боловч олон дүрийн AI үйлдвэрлэл хаалттай. Нэмэлт төлбөр тогтоогоогүй.','muted'));
  const consent=el('input');consent.id='consent';consent.type='checkbox';
  const local=el('input');local.id='localConsent';local.type='checkbox';
  const split=el('div','','split');split.append(labelOf('Хоч',nick),labelOf('Нас, бүтэн сараар',age));
  form.append(split,labelOf('Дүрийн төрөл · заавал сонгоно',subject),labelOf('Дүрийн суурь',mode),labelOf('Сонирхол (зохиолд хэрэглэнэ)',interest),labelOf('Дуртай зүйлс · локал тэмдэглэл',interests),labelOf('Номын зорилго, сэдэв',goal),labelOf('Хуудасны тоо',pageCount),visualGrid,labelOf('Нэмэлт онцлог · локал тэмдэглэл',notes),cast);
  form.append(el('p','Хаяг, утас, сургууль, эрүүл мэнд зэрэг эмзэг мэдээлэл оруулахгүй. Сонгосон төрхийн шинжийг зураггүй AI горим ашиглана; fixture зураг түүнийг бодитоор дүрслэхгүй. Чөлөөт тэмдэглэл автоматаар зураг/зохиолд тусахгүй. Зураггүй дүр хүүхэдтэй яг адил байх баталгаа байхгүй.','muted'));
  if(health?.description_only)form.append(el('p','Бодит зураг болон файл оруулах горим хамгаалалтын баталгаа хүртэл хаалттай.','banner'));
  const c1=el('label','Би асран хамгаалагч эсвэл зохиомол туршилтын насанд хүрсэн оператор.','check');c1.prepend(consent);
  const c2=el('label','Мэдээллийг энэ туршилтын серверт хадгална. Оператор чанар хянаж болно. AI ашиглах бол тусдаа зөвшөөрөл шаардана; гаднын үйлчилгээний хадгалсан хуулбарыг энэ сайт автоматаар устгахгүй.','check');c2.prepend(local);
  form.append(c1,c2,btn('Мэдээлэл хадгалах',async()=>{
    const m=Number(age.value);
    if(!consent.checked||!local.checked)throw Error('Асран хамгаалагчийн болон локал боловсруулалтын зөвшөөрөл шаардлагатай.');
    const q={age_months:m,profile_mode:mode.value,guardian:true,local_processing_consent:true,interest:interest.value,language:'mn',pages:Number(pageCount.value),goal:goal.value.trim(),interests:interests.value.trim(),appearance:notes.value.trim()};
    if(mode.value==='description')for(const [key,select] of Object.entries(visuals))q[key]=select.value;
    if(companionKind.value)q.companion={kind:companionKind.value,role:companionRole.value,nickname:companionName.value.trim(),look:companionKind.value==='personalized'?companionLook.value:''};
    if(!['synthetic','real'].includes(subject.value))throw Error('Зохиомол эсвэл бодит хүүхдийн төрлийг тодорхой сонгоно уу.');
    const fictional=subject.value==='synthetic';
    if(!fictional){health=await api('/health');if(!health.real_local_ready||mode.value!=='photo')throw Error('Бодит хүүхдийн хамгаалалттай локал горим BLOCKED.');}
    const c=await api('/children',{nickname:nick.value,age:Math.floor(m/12),consent:true,fictional,questionnaire:q});
    location.hash='#/create/'+c.id;
  }));
  form.onsubmit=e=>e.preventDefault();
  s.append(form);
  const kids=await api('/children');
  if(route().id){s.append(await ideaPanel(kids.find(c=>c.id===route().id)));}
  else if(kids.length){const list=el('div','','cards');list.append(el('h2','Үргэлжлүүлэх хүүхэд'));for(const c of kids){const card=el('article','','card');card.append(el('h3',c.nickname+' · '+(c.questionnaire?.age_months??c.age*12)+' сар'));card.append(linkBtn('Санаа, загвар','#/create/'+c.id,'ghost'));list.append(card);}s.append(list);}
  return s;
}
function opt(v,t){const o=el('option',t);o.value=v;return o;}
// Configuration readiness is not proof of live API success, quota or image quality.
function productionModes(c,h,illustrationOnly=false){
  const photo=c.questionnaire?.profile_mode==='photo';
  const real=c.questionnaire?.fictional===false;
  const companion=c.questionnaire?.answers?.companion;
  if(companion)return !photo&&!real&&c.questionnaire?.answers?.pages===13&&companion.kind==='general'?['DEMO_FIXTURE']:[];
  if(h?.description_only&&(photo||real))return [];
  if(real)return photo&&h?.real_local_ready===true?['LOCAL_QWEN']:[];
  const cloud=h?.live_ready===true&&(!h.cloud_image_only_pilot||illustrationOnly)&&
    (c.questionnaire?.answers?.pages!==13||(!photo&&h.extended_cloud_ready===true&&!!c.questionnaire?.answers?.hair_color));
  return [...(!photo?['DEMO_FIXTURE']:[]),...(cloud?['FREE_CF_BOOK']:[]),...(h?.local_qwen_ready===true?['LOCAL_QWEN']:[]),...(h?.local_flux_ready===true?['LOCAL_FLUX']:[])];
}
function productionModeLabel(mode){return ({DEMO_FIXTURE:'Техникийн fixture · AI биш',FREE_CF_BOOK:'Cloudflare · зохиомол дүр · AI зохиол ба зураг',LOCAL_QWEN:'Offline Qwen · зураг AI, зохиол template',LOCAL_FLUX:'Offline FLUX · зураг AI, зохиол template'})[mode];}
function ownStoryModes(c,h){
  const q=c.questionnaire;
  if(q?.fictional!==true||q.profile_mode!=='description'||q.answers?.pages!==13||!q.answers?.hair_color||q.answers?.companion||c.age<3||c.age>10)return [];
  return productionModes(c,h,true);
}
function ownStoryPages(raw){
  // Only group existing sentences/paragraphs. Never rewrite or truncate the text.
  const text=raw.trim();if(!text||text.length>6000)throw Error('Зохиолын хэмжээ тохирохгүй.');
  const rows=text.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
  if(rows.length===12&&rows.every(x=>x.length<=190))return rows;
  const normalized=text.replace(/\s+/gu,' ');
  const parts=typeof Intl.Segmenter==='function'?Array.from(new Intl.Segmenter('mn',{granularity:'sentence'}).segment(normalized),x=>x.segment.trim()).filter(Boolean):normalized.split(/(?<=[.!?…])\s+/u).filter(Boolean);
  if(parts.length<12||parts.length>240||parts.some(x=>x.length>190))throw Error('12 хуудсанд таслалгүй хуваах боломжгүй. Өгүүлэмжийн хуваарийг өөрөө тохируулна уу.');
  const memo=new Map(),target=normalized.length/12;
  function best(i,left){
    if(!left)return i===parts.length?{cost:0,pages:[]}:null;
    if(parts.length-i<left)return null;
    const key=i+':'+left;if(memo.has(key))return memo.get(key);
    let result=null,page='';
    for(let j=i;j<=parts.length-left;j++){
      page+=(j===i?'':' ')+parts[j];if(page.length>190)break;
      const rest=best(j+1,left-1);if(!rest)continue;
      const cost=(page.length-target)**2+rest.cost;
      if(!result||cost<result.cost)result={cost,pages:[page,...rest.pages]};
    }
    memo.set(key,result);return result;
  }
  const result=best(0,12);if(!result)throw Error('190 тэмдэгттэй 12 хуудсанд багтахгүй. Зохиолоо хянана уу.');
  return result.pages;
}
function ownStoryPanel(c,topic){
  const box=el('details','','card');box.id='ownStoryPanel';
  box.append(el('summary','Өөрийн зохиолоор ном бүтээх'));
  box.append(el('p','Хавтас + 12 өгүүлэмж. Зохиолын эх серверт хадгалагдана. Cloudflare горимд хавтас ба 12 зургийн англи тайлбарыг тусад нь оруулна.','muted'));
  const title=el('input');title.id='ownTitle';title.maxLength=55;
  const texts=el('textarea');texts.id='ownTexts';texts.rows=12;texts.placeholder='Бүтэн зохиолоо хуулж оруулна уу, эсвэл 12 мөрөөр оруулна уу.';
  const cover=el('input');cover.id='ownCover';cover.maxLength=350;cover.placeholder='Хавтасны зургийн тайлбар';
  const scenes=el('textarea');scenes.id='ownScenes';scenes.rows=8;scenes.placeholder='Хуудас бүрийн зургийн тайлбар, нийт 12 мөр';
  const mode=el('select');mode.id='ownStoryMode';
  const labels={DEMO_FIXTURE:'Техникийн fixture',LOCAL_QWEN:'Offline Qwen',LOCAL_FLUX:'Offline FLUX',FREE_CF_BOOK:'Cloudflare FLUX · зөвхөн зураг'};
  for(const m of ownStoryModes(c,health))mode.append(opt(m,labels[m]));
  const rights=el('input');rights.type='checkbox';rights.id='ownRights';
  const check=el('label','Энэ зохиолыг ашиглах эрхтэй, хувийн нууц мэдээлэл оруулаагүй.','check');check.prepend(rights);
  const lines=v=>v.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
  let last='',key='';
  const save=btn('Зохиолоо хадгалж зураг бүтээх',async()=>{
    const t=lines(texts.value),sc=lines(scenes.value),m=mode.value,cloud=m==='FREE_CF_BOOK';
    if(!rights.checked||!title.value.trim()||t.length!==12||t.some(x=>x.length>190))throw Error('Номын нэр, 12 өгүүлэмж (тус бүр 190 тэмдэгт хүртэл), эрхийн баталгаа шаардлагатай.');
    if(sc.length!==0&&sc.length!==12)throw Error('Зургийн тайлбар 12 мөр байна.');
    if(cloud&&(sc.length!==12||!cover.value.trim()||!cloudConsent.checked))throw Error('Хавтас, 12 зургийн англи тайлбар болон Cloudflare зөвшөөрөл шаардлагатай.');
    const current=await api('/health');if(!ownStoryModes(c,current).includes(m))throw Error('Сонгосон зургийн горим идэвхгүй.');
    if(m!=='DEMO_FIXTURE'&&!confirm('Сонгосон горимоор гурван загварын зураг үүсгэж эхлэх үү?'))return;
    const body={child_id:c.id,topic_id:topic.value,idea:0,mode:m,external_consent:cloud,cloud_illustration_consent:cloud,confirm_api_calls:m!=='DEMO_FIXTURE',own_story:{title:title.value.trim(),texts:t,cover_scene:cover.value.trim(),scenes:sc,rights_confirmed:true}};
    const sig=JSON.stringify(body);if(sig!==last){last=sig;key=crypto.randomUUID().replace(/-/g,'');}
    const o=await api('/orders',{...body,idempotency:key});location.hash='#/orders/'+o.id;
    if(m!=='DEMO_FIXTURE'&&o.state==='PHOTO_UPLOADED'&&!['QUEUED','RUNNING'].includes(o.job?.state))await api('/orders/'+o.id+'/job',{action:'styles',confirm_api_calls:true});
    location.href='/studio#order-'+o.id;
  });save.id='saveOwnStory';
  const split=btn('Эхийг өөрчлөхгүй 12 хуудсанд хуваах',async()=>{texts.value=ownStoryPages(texts.value).join('\n');},'ghost');split.id='ownSplit';
  const art=el('details','','card');art.append(el('summary','Зургийн тусгай тайлбар · хүсвэл'),labelOf('Хавтасны тайлбар',cover),labelOf('12 зургийн тайлбар · заавал биш',scenes));
  const cloudConsent=el('input');cloudConsent.type='checkbox';
  const cloudLabel=el('label','Зохиомол дүрийн ерөнхий төрх болон зургийн 13 тайлбарыг Cloudflare-д илгээхийг зөвшөөрч байна. Тайлбарт хувийн мэдээлэл оруулахгүй.','check');
  cloudLabel.prepend(cloudConsent);
  mode.onchange=()=>{const cloud=mode.value==='FREE_CF_BOOK';cloudConsent.checked=false;cloudLabel.hidden=!cloud;if(cloud)art.open=true;};
  mode.onchange();
  box.append(labelOf('Номын нэр',title),labelOf('Өөрийн зохиол',texts),split,labelOf('Зургийн горим',mode),art,cloudLabel,check,save);
  return box;
}
async function ideaPanel(c){
  const box=el('section','','card');box.id='ideaPanel';
  if(!c){box.append(el('p','Хүүхэд олдсонгүй.'));return box;}
  box.append(el('h2',c.nickname+' · судалгаа ба санаа'));
  const cast=c.questionnaire?.answers?.companion;
  if(cast)box.append(el('p',cast.kind==='general'?'Нэмэлт ерөнхий дүр бүртгэлтэй. Зөвхөн fixture; 11-р өгүүлэмжид гарна.':'Хувьчилсан нэмэлт дүр бүртгэлтэй. Үйлдвэрлэл BLOCKED; AI чанарын баталгаа шаардлагатай.','banner'));
  box.append(el('p','Үндсэн зураг үүсгэлтийн төлөвлөлт: '+((c.questionnaire?.answers?.pages||10)+5+(c.questionnaire?.profile_mode==='photo'?1:0))+' ажил. Бодит API өртөг, нэмэлт дүрийн үнэ баталгаажаагүй.','muted'));
  const rec=c.recommendation||{};
  box.append(el('p',rec.question||'Асуулгын зорилгод ойр сэдэв санал болгосон. Онош биш. Мэргэжлийн хяналт: NOT_REVIEWED.','muted'));
  if(c.questionnaire?.profile_mode==='photo'&&!health?.description_only)box.append(photoBox(c));
  const pack=await api('/topics?age='+c.age);
  const topic=el('select');topic.id='topicSelect';
  if(!pack.topics.length){box.append(el('p','Энэ насанд баталгаажуулсан эхний сэдэв хүрэлцэхгүй. Захиалга үүсгэхгүй.'));return box;}
  for(const t of pack.topics)topic.append(opt(t.topic_id,t.name));
  if(rec.recommended_topic_id)topic.value=rec.recommended_topic_id;
  const evidence=el('div','','card');
  const show=()=>{const t=pack.topics.find(x=>x.topic_id===topic.value);evidence.replaceChildren(el('strong',t.objective),el('p',t.story_rule),el('p',t.visual_rule,'muted'),el('p','Хяналт: '+t.review_status+' · Эх: '+(t.source_ids||[]).join(', '),'muted'));};
  topic.onchange=show;show();
  const mode=el('select');mode.id='productionMode';mode.append(opt('','Горим сонгоно уу'));
  for(const v of productionModes(c,health))mode.append(opt(v,productionModeLabel(v)));
  if(mode.options.length===2&&mode.options[1].value==='DEMO_FIXTURE')mode.value='DEMO_FIXTURE';
  const consent=el('input');consent.type='checkbox';consent.id='productionConsent';
  const consentLabel=el('label','Би сонгосон AI горимын боловсруулалт, дуудлагыг зөвшөөрч байна. Cloudflare-д зөвхөн зохиомол дүрийн өгөгдөл дамжуулна.','check');consentLabel.prepend(consent);
  const ideas=el('div','','cards');ideas.id='ideas';let version=0;
  function invalidate(){version++;ideas.replaceChildren();}
  topic.onchange=()=>{show();invalidate();};mode.onchange=()=>{consent.checked=false;invalidate();};consent.onchange=invalidate;
  const gen=btn('3 үлгэрийн санаа гаргах',async()=>{
    invalidate();const requestVersion=version,chosenMode=mode.value,chosenTopic=topic.value,interest=c.questionnaire?.answers?.interest||'art';
    if(c.age<3||c.age>10)throw Error('Энэ хувилбар номыг 3–10 насанд үйлдвэрлэнэ. Сэдвийг харж болно, захиалга үүсгэхгүй.');
    health=await api('/health');
    if(!productionModes(c,health).includes(chosenMode))throw Error('Сонгосон үйлдвэрлэлийн горим BLOCKED. Fixture-ээр орлуулахгүй.');
    const ai=chosenMode!=='DEMO_FIXTURE',cloud=chosenMode==='FREE_CF_BOOK';
    if(c.questionnaire?.profile_mode==='photo'&&!(c.photos||[]).length)throw Error('Эхлээд 1–3 зөвшөөрөлтэй лавлагаа зураг оруулна уу.');
    if(ai&&!consent.checked)throw Error('AI боловсруулалтын тусдаа зөвшөөрөл шаардлагатай.');
    if(version!==requestVersion)return;
    const result=await api('/children/'+c.id+(cloud?'/live-ideas':'/ideas'),{topic_id:chosenTopic,interest,external_consent:cloud,confirm_api_calls:ai});
    if(version!==requestVersion)return;
    const rows=cloud?result.ideas:result;
    for(const idea of rows){
      const card=el('article','','card tile');
      card.append(el('h3',idea.title),el('p',idea.summary),el('p',(cloud?'AI зохиол · хянагдаагүй':'Template зохиол · AI биш')+' · эх: '+(idea.source_ids||[]).join(', '),'muted'));
      // Retry a failed response with the same idempotency key, never create a duplicate order.
      const idem=crypto.randomUUID().replace(/-/g,'');
      card.append(btn('Энэ санааг сонгох',async()=>{
        if(version!==requestVersion)throw Error('Санаа хуучирсан. Дахин үүсгэнэ үү.');
        if(ai&&(!consent.checked||!confirm('Сонгосон горимоор гурван зураг үүсгэхийг зөвшөөрөх үү?')))return;
        const current=await api('/health');if(!productionModes(c,current).includes(chosenMode)||version!==requestVersion)throw Error('Горим эсвэл сонголт өөрчлөгдсөн.');
        const o=await api('/orders',{child_id:c.id,topic_id:chosenTopic,idea:idea.id,interest,mode:chosenMode,idempotency:idem,draft_id:cloud?result.draft_id:null,external_consent:cloud,confirm_api_calls:ai});
        // Order already exists even if queueing fails; show its state instead of reordering.
        location.hash='#/orders/'+o.id;
        if(o.state==='PHOTO_UPLOADED'&&!['QUEUED','RUNNING'].includes(o.job?.state))await api('/orders/'+o.id+'/job',{action:'styles',confirm_api_calls:ai});
      },'ghost'));
      ideas.append(card);
    }
  });gen.id='generateIdeas';
  if(!productionModes(c,health).length)box.append(el('p','Бодит AI BLOCKED. Зурагтай захиалгыг fixture-ээр орлуулахгүй.','banner'));
  box.append(labelOf('Хөгжлийн сэдэв',topic),evidence,labelOf('Үйлдвэрлэлийн горим',mode),consentLabel,gen,ideas);
  if(ownStoryModes(c,health).length)box.append(ownStoryPanel(c,topic));
  return box;
}
function photoBox(c){
  const box=el('div');box.id='photoPanel';
  box.append(el('h3','Лавлагаа зураг'));
  const real=c.questionnaire?.fictional===false;
  box.append(el('p','1–3 зураг, 256px-ээс их, 5 MiB хүртэл. '+(real?'Зөвхөн зөвшөөрөлтэй хүүхдийн зураг. Гадаад provider-д дамжуулахгүй.':'Зөвхөн зохиомол туршилтын зураг. Бодит хүүхдийн зураг энэ горимд хориотой.'),'muted'));
  const input=el('input');input.id='photoFiles';input.type='file';input.accept='image/png,image/jpeg,image/webp';input.multiple=true;
  const one=el('input');one.id='singleChild';one.type='checkbox';
  const lab=el('label',real?'Зураг бүрт зөвхөн миний асран хамгаалдаг хүүхэд байна. Зураг ашиглах зөвшөөрөлтэй.':'Зураг бүрт зөвхөн тухайн зохиомол дүр байна. Бодит хүүхэд биш.','check');lab.prepend(one);
  const list=el('div','','gallery');list.id='photoList';
  for(const r of c.photos||[]){const im=el('img');im.src='/api/children/'+c.id+'/photos/'+r.id;im.alt=real?'Хувийн лавлагаа':'Зохиомол лавлагаа';list.append(im);}
  box.append(input,lab,btn('Зураг оруулах',async()=>{
    if(!one.checked)throw Error('Нэг дүр, зөвшөөрлийг батална уу.');
    const files=[...input.files];
    if(!files.length||files.length+(c.photos||[]).length>3)throw Error('Нийт 1–3 зураг сонгоно уу.');
    for(const f of files){
      const r=await fetch('/api/children/'+c.id+'/photos',{method:'POST',credentials:'same-origin',headers:{'X-Story-Local':'1','X-Photo-Single-Child':'1','Content-Type':f.type},body:f});
      const d=await r.json();if(!r.ok)throw Error(d.error||'Зураг амжилтгүй');
    }
    location.hash='#/create/'+c.id;await render();
  },'ghost'),list);
  if(!productionModes(c,health).length)box.append(el('p','Зураг хадгалах эрх болон үйлдвэрлэлийн эрх тусдаа. AI BLOCKED. Fixture-ээр орлуулахгүй.','banner'));
  return box;
}
async function topicsView(){
  const s=shell('Хөгжлийн сэдвүүд','Судалгааны сан · NOT_REVIEWED');
  if(!me){s.append(el('p','Сэдвийн бодит санг нэвтэрсний дараа харна. Энд зохиомол жагсаалт харуулахгүй.'));s.append(linkBtn('Нэвтрэх','#/login','primary'));return s;}
  const age=el('select');age.id='topicAge';
  for(let i=0;i<=10;i++)age.append(opt(String(i),i+' нас'));
  age.value='3';
  const list=el('div','','cards');
  async function load(){const pack=await api('/topics?age='+age.value);list.replaceChildren();if(!pack.topics.length){list.append(el('p','Энэ насанд баталгаажсан сэдэв алга. Зохиохгүй.'));return;}
    for(const t of pack.topics){const c=el('article','','card');c.append(el('h3',t.name),el('p',t.objective),el('p',t.story_rule,'muted'),el('p',t.visual_rule,'muted'),el('p','Хязгаар: '+(t.limitations||'')+' · '+t.review_status,'muted'));list.append(c);}}
  age.onchange=()=>load().catch(e=>fail(e.message));
  s.append(labelOf('Нас',age),list);
  try{
    const q=await api('/research/quarantine');
    const card=el('article','','card');card.id='researchQuarantine';
    card.append(el('h3','Судалгааны карантин'),el('p','Шинэ сан идэвхжээгүй. '+q.status+' · хяналт '+q.human_review+' · эх сурвалжийн шалгалт '+q.external_source_verification+'.','banner'));
    card.append(el('p','Сонгох сэдэв '+q.active_topics+' хэвээр, эх '+q.active_sources+'. 300 нүд нотолгоо биш: '+q.coverage.EVIDENCE_GAP+' хоосон, '+q.coverage.LOCAL_SEED_EDITORIAL_MATCH+' нь зөвхөн одоогийн seed-тэй редакцын тааруулалт.','muted'));
    card.append(el('p','Үгсийн сан '+q.vocabulary_count+' · насны норм тогтоогүй. Зургийн нөхцөл '+q.visual_prompt_count+' · зураг '+q.image_generation+'. Оноо, өрсөлдөгч, үнэ батлагдаагүй.','muted'));
    s.append(card);
  }catch(e){s.append(el('p',e.message,'banner'));}
  await load();return s;
}
function examplesView(){
  const s=shell('Загварын стандарт','Гурван хэв маяг · AI preview биш');
  s.append(el('p','Бодит AI унтарсан үед эдгээрийг хэрэглэгчийн preview гэж үзүүлэхгүй. Нэг зохиомол дүр, нэг үйл явдал, гурван зурах арга. Гадаад зургийг хуулаагүй.','banner'));
  s.append(styleBoard({live:false}));
  s.append(el('p','Таны ном зөвхөн төлбөр баталгаажиж, чанарын шалгалт дууссан хойно номын санд гарна. 1024 px зураг 300 DPI биш. PRINT_COMMERCIAL_READY=false.','muted'));
  return s;
}
function openZoom(src, alt){
  let dialog=document.getElementById('styleZoom');
  if(!dialog){
    dialog=el('dialog');dialog.id='styleZoom';dialog.className='styleZoom';
    dialog.addEventListener('click',ev=>{if(ev.target===dialog)dialog.close();});
    document.body.append(dialog);
  }
  dialog.replaceChildren();
  const im=el('img');im.src=src;im.alt=alt;
  dialog.append(im,el('p',alt),btn('Хаах',()=>dialog.close(),'ghost'));
  dialog.showModal();
}
function styleBoard(opts){
  const live=!!opts.live,stored=!!opts.orderId;
  const g=el('div','','styleCompare');
  g.append(el('p','Гурван загвар нэг нүүр, үс, нас, хувцас, тоглоом, байрлал, үйл явдлыг хадгална. Зөвхөн зурах арга өөр. Сонголт Style Lock болж, номын бүх хуудсанд хэвээр үлдэнэ.','muted'));
  if(!live)g.append(el('p',stored?'Энэ захиалгын техникийн fixture. AI биш, таны хүүхдийн preview биш.':'Эдгээр зураг таны хүүхдийн preview биш. Загварын чиглэл.','banner'));
  const row=el('div','','styleCompareGrid');
  for(const [k,name] of Object.entries(STYLES)){
    const f=el('figure');
    const im=el('img');
    im.src=stored?('/api/orders/'+opts.orderId+'/asset/style'+k):('/media/style-'+k.toLowerCase()+'.png');
    im.alt=live?(name+' · AI ноорог · хянагдаагүй'):(name+(stored?' · fixture · AI биш':' · загварын чиглэл · preview биш'));
    const zoom=()=>openZoom(im.src,im.alt);
    im.onclick=zoom;
    f.append(im,el('figcaption',name),el('p',STYLE_TEXT[k],'muted'));
    const acts=el('div','','actions');
    acts.append(btn('Томруулах',zoom,'ghost'));
    if(opts.onPick)acts.append(btn('Сонгох '+k,()=>opts.onPick(k)));
    f.append(acts);
    row.append(f);
  }
  g.append(row);
  return g;
}
async function childrenView(){
  const s=shell('Миний хүүхдүүд','Зөвхөн таны бүртгэл');
  if(!needCustomer(s))return s;
  const rows=await api('/children');
  if(!rows.length){s.append(el('p','Одоогоор бүртгэл алга.'));s.append(linkBtn('Хүүхэд нэмэх','#/create','primary'));return s;}
  const list=el('div','','cards');
  for(const c of rows){
    const card=el('article','','card');
    card.append(el('h3',c.nickname),el('p',(c.questionnaire?.age_months??c.age*12)+' сар · '+(c.questionnaire?.profile_mode==='photo'?'зурагтай':'тайлбар')+' · зураг '+(c.photos?.length||0),'muted'));
    const acts=el('div','','actions');
    acts.append(linkBtn('Үлгэр үргэлжлүүлэх','#/create/'+c.id,'ghost'));
    acts.append(btn('Зөвшөөрөл цуцлах',()=>withdraw(c.id),'danger'));
    acts.append(btn('Бүртгэл устгах',async()=>{await api('/children/'+c.id+'/delete',{});await render();},'ghost'));
    card.append(acts);list.append(card);
  }
  s.append(list);return s;
}
async function withdraw(id){
  if(!confirm('Зөвшөөрлийг цуцалж хүүхдийн захиалга, зураг, асуулгыг устгах уу? Санхүүгийн нэхэмжлэх үлдэнэ. Хүүхдийн нэр, зураг үлдэхгүй.'))return;
  await api('/children/'+id+'/withdraw-consent',{});
  await render();
}
function needCustomer(s){if(!me){s.append(linkBtn('Нэвтрэх','#/login','primary'));return false;}if(me.role!=='customer'){s.append(el('p','Энэ хэсэг хэрэглэгчийн бүртгэлд. Админ самбар тусдаа.'));return false;}return true;}
async function ordersView(){
  const s=shell('Миний захиалга','Төлбөр ба үйлдвэрлэл');
  if(!me){s.append(linkBtn('Нэвтрэх','#/login','primary'));return s;}
  let rows=await api('/orders');
  if(route().id)rows=rows.filter(o=>o.id===route().id);
  if(!rows.length){s.append(el('p','Захиалга алга.'));return s;}
  const list=el('div','','cards');list.id='orders';
  for(const o of rows)list.append(await orderCard(o));
  s.append(list);
  if(rows.some(o=>o.job&&['QUEUED','RUNNING'].includes(o.job.state)))schedule();
  return s;
}
function schedule(){clearTimeout(timer);timer=setTimeout(()=>{const a=document.activeElement;if(a&&['INPUT','TEXTAREA','SELECT'].includes(a.tagName)){schedule();return;}render();},1200);}
async function orderCard(o){
  const d=el('article','','card order');d.dataset.order=o.id;
  d.append(el('h3',o.title||'Ном'),el('span',o.state,'pill'),el('p',(o.mode==='DEMO_FIXTURE'?'AI БИШ · fixture':o.mode)+' · '+o.price_mnt+'₮ · '+(PAY[o.payment_state]||o.payment_state),'muted'));
  if(o.companion)d.append(el('p','Нэмэлт ерөнхий дүр · 11-р өгүүлэмж · AI биш fixture','muted'));
  if(o.budget)d.append(el('p','Зураг үүсгэлтийн төлөвлөгөө: '+o.budget.nominal_image_tasks+' ажил · бодит API оролдлого: '+o.budget.image_attempts_reserved+' · үнэ баталгаажаагүй','muted'));
  if(me.role==='customer'&&customerBookAvailable(o))d.append(assetLink(o,'flipbook','Номоо унших',true));
  if(o.story_origin==='USER_WRITTEN')d.append(el('p','Зохиол: хэрэглэгчийн өөрийн эх · AI найруулаагүй','muted'));
  if(o.plan?.pages?.length===12){
    const studio=el('a','12 хуудаст номоо урланд нээх','secondary');
    studio.href='/studio#order-'+o.id;
    d.append(studio);
    return d;
  }
  if(o.story_origin)d.append(el('p',o.story_origin==='TEMPLATE_NON_AI'?'Зохиол: template, AI биш':'Зохиол: AI draft · хянагдаагүй','muted'));
  if(o.job)d.append(el('p','Ажил: '+o.job.action+' · '+o.job.state+(o.job.error?' · '+o.job.error:'')+' · бүртгэсэн алхам '+(o.progress??0)+'. Хуурамч хувь харуулахгүй.','muted'));
  const steps=el('div','','steps');
  const seq=['PHOTO_UPLOADED','STYLE_PREVIEW','PREVIEW_READY','APPROVED','BOOK_REVIEW','READY'];
  const at=seq.indexOf(o.state);
  for(const [i,name] of ['Оруулсан','3 загвар','Мастер','Баталсан','Хяналт','Сан'].entries()){const sp=el('span',name);if(i<=at)sp.className='on';steps.append(sp);}
  d.append(steps);
  if(o.style)d.append(el('p','Style Lock '+o.style+' · '+STYLES[o.style]+'. Энэ загвар номын бүх хуудсанд өөрчлөлтгүй.','muted'));
  const livePreview=o.mode!=='DEMO_FIXTURE';
  const busy=o.job&&['QUEUED','RUNNING'].includes(o.job.state);
  if(o.state==='STYLE_PREVIEW'){
    if(['styleA','styleB','styleC'].every(k=>(o.assets||[]).includes(k)))d.append(styleBoard({live:livePreview,orderId:o.id,onPick:me.role==='customer'&&!busy?(k)=>job(o,'style:'+k):null}));
    else d.append(el('p','Гурван хадгалсан зураг дутуу. Сонголт хаалттай.','banner'));
  }
  const preview=['PREVIEW_READY','APPROVED','BOOK_REVIEW','READY','BUILD_FAILED'];
  if(preview.includes(o.state)){
    const g=el('div','','gallery');
    for(const [key,label] of [['master','Мастер'],['angle','Хоёр дахь өнцөг'],['sheet','Sheet'],['cover','Хавтас'],['page01','Жишээ']]){
      if((o.assets||[]).includes(key)){const im=el('img');im.src='/api/orders/'+o.id+'/asset/'+key;im.alt=livePreview?label+' · AI ноорог · хянагдаагүй':label+' · fixture · таны AI preview биш';const w=el('div');w.append(im,el('span',label,'muted'));g.append(w);}
    }
    d.append(g);
  }
  const acts=el('div','','actions');
  if(me.role==='customer'){
    if(!busy&&['PHOTO_UPLOADED','PREVIEW_FAILED'].includes(o.state)&&o.preview_phase!=='select')acts.append(btn('3 загвар үүсгэх',()=>job(o,'styles')));
    if(!busy&&o.state==='PREVIEW_FAILED'&&o.preview_phase==='select'&&['A','B','C'].includes(o.style))acts.append(btn('Сонгосон загварыг үргэлжлүүлэх',()=>job(o,'style:'+o.style)));
    if(!busy&&o.state==='PREVIEW_READY')acts.append(previewApproval(o));
    if(!busy&&['APPROVED','BUILD_FAILED'].includes(o.state)&&CAN_BUILD.includes(o.payment_state))acts.append(btn('10 хуудаст ном бүтээх',()=>job(o,'build')));
    if(o.state==='APPROVED'&&!CAN_BUILD.includes(o.payment_state))d.append(el('p','Төлбөр баталгаажаагүй. Ном үүсэхгүй. Та төлөвийг өөрөө PAID болгохгүй.'));
    d.append(await payBox(o));
    if(o.state!=='READY')acts.append(btn('Захиалга устгах',async()=>{if(confirm('Энэ захиалгын файлыг устгах уу?')){await api('/orders/'+o.id+'/action',{action:'delete'});location.hash='#/orders';}},'danger'));
  }
  if(me.role==='admin'&&!busy)acts.append(adminOrderActions(o));
  d.append(acts);
  if(o.quality)d.append(el('p','Файлын QA: '+(o.quality.technical_pass?'PASS':'FAIL')+' · харааны үнэлгээ: '+(o.quality.visual_status||'NOT_REVIEWED')+' · арилжааны баталгаа биш','muted'));
  if(o.print_preflight)d.append(printNote(o.print_preflight));
  if(o.plan?.pages){const det=el('details');det.append(el('summary','Үлгэрийн эх · хянагдаагүй'));const ol=el('ol');for(const p of o.plan.pages)ol.append(el('li',p.text));det.append(ol);d.append(det);}
  return d;
}
function customerBookAvailable(o){return o.state==='READY'&&['PAID','SANDBOX_PAID','PILOT_AUTHORIZED','REFUND_REQUESTED'].includes(o.payment_state);}
function customerPrintAvailable(o){
  const proof=o.print_preflight;
  return customerBookAvailable(o)&&!!proof?.preflight_pass&&
    (o.plan?.pages?.length===9||(o.plan?.pages?.length===12&&proof.printer_validated===true));
}
function customerTechnicalPrintAvailable(o){
  return o.state==='READY'&&['PAID','SANDBOX_PAID','PILOT_AUTHORIZED','REFUND_REQUESTED'].includes(o.payment_state)&&o.print_preflight?.preflight_pass===true&&o.print_preflight?.dpi_ok===true;
}
function printNote(pf){
  const p=el('p','','muted');
  p.textContent=pf.preflight_pass
    ?'Автомат хэвлэлийн шалгалт давсан. Гэсэн ч PRINT_COMMERCIAL_READY=false — хэвлэлийн газар, ICC, өнгө батлаагүй.'
    :'Хэвлэлд бэлэн биш. '+(pf.blockers||[]).join(' · ')+' · зорилт 300 DPI · PRINT_COMMERCIAL_READY=false.';
  return p;
}
async function payBox(o){
  const box=el('div','','card');
  box.append(el('h3','Төлбөр · '+o.price_mnt+'₮'));
  if(o.budget)box.append(el('p','Одоогийн туршилтын үнэ; арилжааны баталгаатай үнэ биш. '+o.budget.nominal_image_tasks+' үндсэн зураг үүсгэлтийн ажил; бодитоор бүртгэсэн '+o.budget.image_attempts_reserved+' API зураг оролдлого. Нэмэлт дүр, засварын үнэ тогтоогоогүй.','muted'));
  box.append(el('p','Нэхэмжлэх үүсгэнэ. Төлсөн гэж зөвхөн админ, банкны гүйлгээний дугаар болон яг тэр дүнгээр, эсвэл sandbox-оор тэмдэглэнэ. Та өөрөө PAID болгох товч байхгүй.','muted'));
  let providers={};try{providers=(await api('/payments/providers')).providers;}catch(e){box.append(el('p',e.message));}
  let inv=[];try{inv=await api('/orders/'+o.id+'/invoice');}catch(e){box.append(el('p',e.message));}
  for(const i of inv){
    const line=el('p',i.provider+' · '+i.state+' · '+i.amount_mnt+'₮ · '+i.reference);
    box.append(line);
    if(i.instructions)box.append(el('p','Банкны заавар: '+i.instructions,'banner'));
    if(i.state==='OPEN')box.append(btn('Нэхэмжлэх цуцлах',async()=>{await api('/invoices/'+i.id+'/cancel',{});await render();},'ghost'));
    if(i.state==='PAID'||i.state==='SANDBOX_PAID'){
      const reason=el('input');reason.maxLength=300;reason.placeholder='Буцаалтын шалтгаан';
      box.append(reason,btn('Буцаалт хүсэх',async()=>{await api('/invoices/'+i.id+'/refund',{reason:reason.value});await render();},'ghost'));
    }
  }
  const open=inv.some(i=>['OPEN','PAID','SANDBOX_PAID','REFUND_REQUESTED'].includes(i.state));
  if(!open&&!CAN_BUILD.includes(o.payment_state)&&o.payment_state!=='REFUNDED'){
    if(providers.SANDBOX?.available)box.append(btn('Sandbox нэхэмжлэх',async()=>{await api('/orders/'+o.id+'/invoice',{provider:'SANDBOX'});await render();},'ghost'));
    else box.append(el('p','Sandbox хаалттай. Оператор STORY_PAYMENT_SANDBOX тохируулаагүй.','muted'));
    if(providers.BANK_TRANSFER?.available)box.append(btn('Банкны нэхэмжлэх',async()=>{await api('/orders/'+o.id+'/invoice',{provider:'BANK_TRANSFER'});await render();},'ghost'));
    else box.append(el('p','Банкны шилжүүлэг: '+(providers.BANK_TRANSFER?.reason||'тохиргоогүй')+'. Бодит мөнгө бүү илгээнэ.','muted'));
    box.append(el('p','QPay: '+(providers.QPAY?.status||'LIVE_PAYMENT_BLOCKED'),'muted'));
  }
  return box;
}
function previewApproval(o){
  const panel=el('div','','card'),fields={};
  if(o.mode!=='DEMO_FIXTURE'){
    const labels={source_match:'Эх лавлагаатай харьцуулсан',same_character:'Ижил дүр, төрх хадгалагдсан',safe:'Хүүхдэд аюулгүй',story_sample:'Хавтас, жишээ үйл явдал нийцсэн'};
    for(const [k,label] of Object.entries(labels)){const c=el('input');c.type='checkbox';fields[k]=c;const l=el('label',label,'check');l.prepend(c);panel.append(l);}
  }
  let sheet=null;if(o.strict_character){sheet=el('input');sheet.type='checkbox';const l=el('label','Master sheet-ийн бүх өнцөг, хувирал, биеийн харьцааг шалгасан','check');l.prepend(sheet);panel.append(l);}
  panel.append(btn('Мастер дүр ба загварыг батлах',async()=>{
    if(Object.values(fields).some(c=>!c.checked)||sheet&&!sheet.checked)throw Error('Бүх дүрийн шалгалтыг бодитоор хийж батална уу.');
    const b={action:'approve',approve:true,revision:o.revision};
    if(o.mode!=='DEMO_FIXTURE')b.preview_review=Object.fromEntries(Object.keys(fields).map(k=>[k,fields[k].checked]));
    if(sheet)b.sheet_review=sheet.checked;
    await api('/orders/'+o.id+'/action',b);await render();
  }));return panel;
}
function job(o,action){
  const live=o.mode!=='DEMO_FIXTURE';
  if(live&&!confirm('Сонгосон AI горимын энэ шатны үйлдвэрлэлийг зөвшөөрөх үү?'))return;
  return api('/orders/'+o.id+'/job',{action,confirm_api_calls:live}).then(()=>render());
}
function adminOrderActions(o){
  const box=el('div','','actions');
  if(o.state==='APPROVED'&&!CAN_BUILD.includes(o.payment_state)&&o.payment_state!=='REFUNDED')box.append(btn('Туршилтыг зөвшөөрөх · төлбөргүй',()=>api('/orders/'+o.id+'/action',{action:'authorize_pilot',confirm_test_only:true}).then(()=>render()),'ghost'));
  box.append(btn('Sandbox батлах',async()=>{const inv=await api('/orders/'+o.id+'/invoice');const open=inv.find(x=>x.provider==='SANDBOX'&&x.state==='OPEN');if(!open)throw Error('Нээлттэй sandbox нэхэмжлэх байхгүй');await api('/invoices/'+open.id+'/confirm-sandbox',{});await render();},'ghost'));
  if(o.state==='BOOK_REVIEW'&&o.mode==='DEMO_FIXTURE')box.append(btn('Техникийн fixture ном гаргах',()=>api('/orders/'+o.id+'/action',{action:'finish_fixture',confirm_fixture_only:true}).then(()=>render())));
  const link=el('a','Хуудасны үнэлгээний маягт','ghost');link.href='/studio';box.append(link);
  return box;
}
function retentionNote(r){
  const box=el('div','','card');
  box.append(el('h4','Хадгалалт · санал'));
  box.append(el('p','Ном, PDF: 30 хоног. Захиалгын эх ба завсрын зураг: 7 хоног. Энэ нь батлаагүй санал бөгөөд автоматаар устгахгүй.','muted'));
  if(r?.book_review_at&&r?.source_review_at){
    const date=t=>new Date(t*1000).toLocaleDateString('mn-MN',{timeZone:'Asia/Ulaanbaatar'});
    box.append(el('p','Ном: '+date(r.book_review_at)+' · Завсрын материал: '+date(r.source_review_at)+(r.book_review_due||r.source_review_due?' · хянах хугацаа болсон.':''),'muted'));
  }else box.append(el('p','Баталгаатай дууссан огноо байхгүй тул хугацаа тооцоогүй.','muted'));
  return box;
}
async function libraryView(){
  const s=shell('Миний номын сан','Зөвхөн таны баталгаажсан ном');
  if(!needCustomer(s))return s;
  const rows=await api('/orders');
  const ready=rows.filter(customerBookAvailable);
  if(!ready.length){s.append(el('p','Татах ном алга. Төлбөр ба чанарын хаалга дуусаагүй, эсвэл буцаалт хийгдсэн байж болно. Баталгаажаагүй ном энд гарахгүй.'));return s;}
  const list=el('div','','cards');
  for(const o of ready){
    const c=el('article','','card');c.append(el('h3',o.title),el('p',PAY[o.payment_state]||o.payment_state,'muted'));
    const acts=el('div','','actions');
    acts.append(assetLink(o,'flipbook','Номоо унших',true),assetLink(o,'book','PDF татах'));
    if(customerTechnicalPrintAvailable(o))acts.append(assetLink(o,'printproof','Хэвлэх PDF татах'));
    else {const blocked=el('button','Хэвлэх PDF татах','ghost');blocked.disabled=true;acts.append(blocked);}
    acts.append(assetLink(o,'guide','Эцэг эхийн гарын авлага'));
    c.append(printNote(o.print_preflight||{preflight_pass:false,blockers:['хэвлэлийн файл шалгагдаагүй эсвэл 300 DPI-д хүрээгүй']}));
    c.append(el('p','Хэвлэхээс өмнө хэвлэлийн газартай хэмжээ, өнгө, ICC болон bleed-ийг тохирно.','muted'));
    c.append(retentionNote(o.retention));
    c.append(acts,linkBtn('Захиалга','#/orders/'+o.id,'ghost'));list.append(c);
  }
  s.append(list);return s;
}
function assetLink(o,key,label,inline){const a=el('a',label,'primary');a.href='/api/orders/'+o.id+'/asset/'+key+(inline?'?inline=1':'');if(inline)a.target='_blank';a.rel='noopener';return a;}
async function profileView(){
  const s=shell('Профайл','Бүртгэл ба устгал');
  if(!me){s.append(linkBtn('Нэвтрэх','#/login','primary'));return s;}
  s.append(el('p',me.username+' · '+(me.role==='admin'?'админ':'хэрэглэгч')));
  s.append(el('p','Нууц үг, хүүхдийн зургийг энэ хуудсанд харуулахгүй. Бүртгэл устгахад хүүхэд бүрийн зөвшөөрлийг цуцална. Төлбөрийн нэхэмжлэх хүүхдийн мэдээлэлгүйгээр үлдэнэ.','muted'));
  if(me.role==='customer'){
    const kids=await api('/children');
    s.append(btn('Бүх хүүхдийн мэдээллийг устгах',async()=>{for(const c of kids)await api('/children/'+c.id+'/withdraw-consent',{});await render();},'danger'));
  }
  return s;
}
function helpView(){
  const s=shell('Тусламж','Юу ажиллах, юу хаалттай');
  const items=[
    ['Үлгэр','Хүүхэд, зөвшөөрөл, сэдэв, гурван template санаа, fixture загвар. AI эрхгүй үед хуурамч зураг гаргахгүй.'],
    ['Төлбөр','Нэхэмжлэх үүсгэнэ. Банкны заавар зөвхөн оператор тохируулсан үед. Sandbox бол туршилт. QPay хаалттай. Та өөрөө PAID болгохгүй.'],
    ['Номын сан','READY төлөв, буцаагдаагүй үед PDF, цахим ном, гарын авлага. Хэвлэлийн PDF зөвхөн автомат шалгалт давсан бол, гэхдээ арилжаанд бэлэн биш.'],
    ['Аудио','BLOCKED. Ярианы хөдөлгүүр холбогдоогүй.'],
    ['20/30 хуудас','NOT_SUPPORTED. Одоо 10 хуудас.'],
    ['Messenger','NOT_STARTED.']
  ];
  for(const [t,p] of items){const c=el('article','','card');c.append(el('h3',t),el('p',p));s.append(c);}
  return s;
}
function privacyView(){
  const s=shell('Нууцлал','Хүүхдийн мэдээлэл');
  const ps=[
    'Бодит хүүхдийн зургийг гадаад AI-д дамжуулахгүй. Энэ хуулбар дээр бодит зургийн хадгалалт батлагдаагүй бол бодит профайл хаалттай.',
    'Зөвшөөрөлгүйгээр хүүхэд бүртгэхгүй. Зөвшөөрөл цуцлахад захиалга, файл, зураг, асуулга, ноорог устана.',
    'Төлбөрийн нэхэмжлэхэд хүүхдийн нэр, зураг, асуулга хадгалахгүй. Захиалгын дугаар, дүн, лавлагаа үлдэнэ.',
    'Админ хүүхдийн эх зургийг нээх эрхгүй. Номын зураг нь үйлдвэрлэлийн үр дүн бөгөөд эх зураг биш.',
    'Нэвтрэлт: 15 минутад 5 буруу оролдлогоор түр хаагдана. Нууц үгийг хөтөч дээр хадгалахгүй, session cookie нь HttpOnly.',
    'Энэ хувилбар эмчилгээ, онош биш. Production, TLS, PostgreSQL руу шилжүүлээгүй.'
  ];
  for(const p of ps)s.append(el('p',p,'card'));
  return s;
}
async function adminView(){
  const s=shell('Админ','Хэрэглэгч, үнэ, төлбөр, үйлдвэрлэл');
  if(!me||me.role!=='admin'){s.append(el('p','Админ эрх шаардлагатай.'));return s;}
  const ov=await api('/admin/overview');
  const stat=el('div','','cards three');
  stat.append(statCard('Хэрэглэгч',JSON.stringify(ov.users)),statCard('AI',ov.live_ready?'нээлттэй':'BLOCKED'),statCard('Хэвлэл','PRINT_COMMERCIAL_READY=false'));
  stat.append(statCard('Судалгаа',ov.kb.topics+' сэдэв / '+ov.kb.sources+' эх · '+ov.kb.review),statCard('QPay',ov.qpay),statCard('Аудио / чат',ov.audio+' / '+ov.messenger));
  s.append(stat);
  if(ov.retention)s.append(statCard('Хадгалалтын санал · устгалгүй','Ном: '+ov.retention.book_review_due+' · Завсрын материал: '+ov.retention.source_review_due+' захиалга хянах хугацаа болсон.'));
  s.append(el('p','Эх зурагт хандах эрх: хаалттай. Орлого нь нэхэмжлэхийн бүртгэл, бодит мөнгөний баталгаа биш. Зардал: локал оролдлогын тоо, provider invoice биш.','banner'));
  const price=el('input');price.type='number';price.min='0';price.max='1000000';price.id='priceInput';
  const cur=await api('/price');price.value=String(cur.price_mnt);
  const priceCard=el('article','','card');priceCard.append(el('h3','Үнэ, төгрөг'),labelOf('Шинэ үнэ',price),btn('Үнэ хадгалах',async()=>{await api('/admin/price',{price_mnt:Number(price.value)});await render();}));
  s.append(priceCard);
  const inv=await api('/admin/invoices');
  const pay=el('article','','card');pay.append(el('h3','Нэхэмжлэх ба буцаалт'));
  if(!inv.length)pay.append(el('p','Нэхэмжлэх алга.'));
  for(const i of inv){
    const row=el('div','','card');
    row.append(el('p',i.provider+' · '+i.state+' · '+i.amount_mnt+'₮ · '+i.reference+' · захиалга '+i.order_id,'muted'));
    if(i.state==='OPEN'&&i.provider==='SANDBOX')row.append(btn('Sandbox батлах',()=>api('/invoices/'+i.id+'/confirm-sandbox',{}).then(()=>render()),'ghost'));
    if(i.state==='OPEN'&&i.provider==='BANK_TRANSFER'){
      const txn=el('input');txn.placeholder='Банкны гүйлгээний дугаар';txn.maxLength=64;
      const amt=el('input');amt.type='number';amt.placeholder='Яг тэр дүн';amt.value=String(i.amount_mnt);
      row.append(txn,amt,btn('Банк батлах',()=>api('/invoices/'+i.id+'/confirm-bank',{bank_txn:txn.value,amount_mnt:Number(amt.value)}).then(()=>render())));
    }
    if(i.state==='REFUND_REQUESTED'){
      row.append(el('p','Шалтгаан: '+(i.refund_reason||'')));
      row.append(btn('Буцаалт бүртгэх',()=>api('/invoices/'+i.id+'/refund-decision',{approve:true,note:'record only'}).then(()=>render()),'danger'));
      row.append(btn('Буцаалт татгалзах',()=>api('/invoices/'+i.id+'/refund-decision',{approve:false,note:'not approved'}).then(()=>render()),'ghost'));
    }
    pay.append(row);
  }
  s.append(pay);
  const users=await api('/admin/users');
  const uCard=el('article','','card');uCard.append(el('h3','Хэрэглэгч'));
  const table=el('table');const hr=el('tr');for(const h of ['Нэр','Эрх'])hr.append(el('th',h));table.append(hr);
  for(const u of users.users){const tr=el('tr');tr.append(el('td',u.username),el('td',u.role));table.append(tr);}
  const sc=el('div','','scroll');sc.append(table);uCard.append(sc,el('p','Нууц үг, хүүхдийн нэр, эх зураг энд байхгүй.','muted'));s.append(uCard);
  const orders=await api('/orders');
  const oCard=el('article','','card');oCard.id='orders';oCard.append(el('h3','Үйлдвэрлэл ба чанар'));
  if(!orders.length)oCard.append(el('p','Захиалга алга.'));
  for(const o of orders)oCard.append(await orderCard(o));
  s.append(oCard);
  const audit=await api('/admin/audit');
  const aCard=el('article','','card');aCard.append(el('h3','Нууцлалын бүртгэл'));
  for(const a of audit.audit.slice(0,20))aCard.append(el('p',a.action+' · '+a.order_id,'muted'));
  s.append(aCard);
  const k=el('article','','card');k.append(el('h3','Судалгааны сан'),el('p',ov.kb.version+' · '+ov.kb.topics+' сэдэв · '+ov.kb.sources+' эх · '+ov.kb.claims+' нэхэмжлэл · '+ov.kb.review),el('p','Шинэ эх зохиож нэмээгүй. 20/30 хуудас, PostgreSQL, TLS: '+ov.pages_20_30+' / '+ov.postgres+' / '+ov.tls,'muted'));
  s.append(k);
  // Read-only staged research. Never exposed as customer-selectable production topics.
  const evidence=el('article','','card');evidence.id='evidenceReview09';
  evidence.append(el('h3','Судалгааны нотолгооны хяналт'),el('p','Эх сурвалжийн агуулгыг шалгасан редакцын төсөл. Мэргэжлийн хяналт, борлуулалтын зөвшөөрөл хүлээгдэж байна.','banner'));
  try{
    const summary=await api('/admin/evidence-review');
    evidence.append(el('p',summary.source_count+' эх · '+summary.claim_count+' үндэслэл · '+summary.staged_card_count+' хянуулах сэдэв · '+summary.covered_routing_bands+'/'+summary.total_routing_bands+' насны route · борлуулах зөвшөөрөлтэй 0','muted'));
    const age=el('input');age.type='number';age.min='0';age.max='131';age.value='96';age.id='evidenceAgeMonths';
    const results=el('div');
    async function showEvidence(){
      if(age.value===''||!Number.isInteger(Number(age.value))||Number(age.value)<0||Number(age.value)>131)throw Error('Насыг 0–131 сараар оруулна.');
      const pack=await api('/admin/evidence-review?age_months='+encodeURIComponent(age.value));results.replaceChildren();
      for(const t of pack.cards){
        const item=el('article','','card');item.append(el('h3',t.name),el('p',t.learning_objective),el('p','Зохиолын жишээ (редакцын санал): '+t.story_application),el('p',t.caregiver_prompt,'muted'),el('p','NOT_REVIEWED · NO_GO','muted'));
        for(const cid of t.claim_ids){const cl=pack.claims.find(x=>x.claim_id===cid);const src=pack.sources.find(x=>x.source_id===cl.source_id);item.append(el('p',cl.source_summary_mn),el('p','Хязгаар: '+cl.limitations,'muted'));const a=el('a',src.title);a.href=src.url;a.target='_blank';a.rel='noopener noreferrer';item.append(a);}
        results.append(item);
      }
      if(!pack.cards.length)results.append(el('p','Энэ хүсэлтэд хянуулах сэдэв олдсонгүй.','muted'));
    }
    evidence.append(labelOf('Нас сараар',age),btn('Хянуулах сэдвүүд харах',showEvidence,'ghost'),results);await showEvidence();
  }catch(e){evidence.append(el('p',e.message,'muted'));}
  s.append(evidence);
  return s;
}
function statCard(t,p){const c=el('article','','card');c.append(el('h3',t),el('p',p,'muted'));return c;}
async function render(){
  clearTimeout(timer);drawNav();
  const r=route();const root=$('app');root.replaceChildren(el('p','Ачаалж байна…','muted'));
  try{
    const view={home,create:createView,topics:topicsView,examples:examplesView,children:childrenView,orders:ordersView,library:libraryView,profile:profileView,help:helpView,privacy:privacyView,login:loginView,admin:adminView}[r.name]||home;
    const node=await view();
    root.replaceChildren(node);
  }catch(e){root.replaceChildren(el('p',e.message,'banner'));}
}
boot();
