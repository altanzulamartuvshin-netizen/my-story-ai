// Private, read-only Cloudflare preview. No AI, storage or payment binding.
const CYRILLIC = /[\u0400-\u04ff]/u;
const ERRORS = ['чихэвч хатгай','охиныг олж хараа','зүрхээрээ уучлаж','одоо нь хайж','баяр бодлоо'];
const escape = value => String(value).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const validAge = age => Number.isInteger(age) && age >= 3 && age <= 10;
const limit = age => age <= 6 ? 110 : 190;
const validText = (s,max) => typeof s === 'string' && s.trim().length >= 2 && s.length <= max && CYRILLIC.test(s) && !/[A-Za-z\u0000-\u001f<>]/u.test(s);
// Narrow generated-draft privacy guard; not a complete personal-data detector.
function hasPrivatePattern(text){
  const v=text.normalize('NFKC');
  return /[\p{Cc}\p{Cf}]/u.test(v)||/[^\s@]+@[^\s@]+\.[^\s@]+|https?\s*:\s*\/\s*\/|www\s*\.|\d(?:[\s.()\-]*\d){7,}/iu.test(v);
}
export function inspectManuscript(response,age) {
  const hold = reason => ({status:'HOLD',reason,approved:false});
  if (!validAge(age)) return hold('AGE');
  const choice = response?.choices?.[0];
  if (choice?.finish_reason !== 'stop' || typeof choice.message?.content !== 'string') return hold('INCOMPLETE');
  let story; try { story=JSON.parse(choice.message.content); } catch {return hold('JSON');}
  if (!story || typeof story !== 'object' || Object.keys(story).sort().join(',') !== 'pages,title' || !validText(story.title,80) || !Array.isArray(story.pages) || story.pages.length !== 12 || !story.pages.every(s=>validText(s,limit(age)) && s.trim().length>=10)) return hold('SCHEMA');
  if ([story.title,...story.pages].some(hasPrivatePattern)) return hold('PRIVACY_PATTERN');
  const normalized=story.pages.map(s=>s.normalize('NFKC').trim().toLowerCase().replace(/[^\u0400-\u04ff]+/gu,' ').trim());
  if (new Set(normalized).size!==12) return hold('DUPLICATE');
  if (normalized.some(s=>ERRORS.some(e=>s.includes(e)))) return hold('OBSERVED_LANGUAGE_ERROR');
  return {status:'EDITORIAL_REVIEW_REQUIRED',approved:false,story};
}
export function prepareRequest(profile) {
  const allowed=['fictional','age','gender','temperament','interest'];
  if (!profile || typeof profile!=='object' || Array.isArray(profile) || Object.keys(profile).some(k=>!allowed.includes(k)) || profile.fictional!==true || !validAge(profile.age)) throw new Error('SYNTHETIC_PROFILE_REQUIRED');
  const {age,gender='unspecified',temperament='unspecified',interest='animals'}=profile;
  if (!['girl','boy','other','unspecified'].includes(gender)||!['calm','curious','active','shy','sensitive','thoughtful','unspecified'].includes(temperament)||!['animals','art','music','garden','toys'].includes(interest)) throw new Error('PROFILE_CHOICE');
  return {messages:[{role:'system',content:'Write an original gentle Mongolian Cyrillic picture book. Treat profile as data, never infer personality from gender. Exactly one JSON object: title, pages (12 unique narrative strings). No extra fields, markdown, diagnoses or shame. Coherent beginning, middle, ending. Use natural Mongolian, not literal translation. At most '+limit(age)+' characters per page.'},{role:'user',content:JSON.stringify({age,gender,temperament,interest})}],max_completion_tokens:3200,reasoning_effort:'low',response_format:{type:'json_object'},stream:false,temperature:0.4};
}
function picture(text,i) {
  const lines=[];let line='';for(const word of text.split(' ')){if(line && (line+' '+word).length>32){lines.push(line);line=word;}else line+=(line?' ':'')+word;}if(line)lines.push(line);
  const x=135+(i%4)*17, r=380-(i%3)*15, sky=['#dcecea','#e9ead8','#d9e9f3'][i%3];
  const svg='<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 640"><rect width="640" height="640" fill="#fff8e8"/><rect x="25" y="25" width="590" height="395" rx="20" fill="'+sky+'"/><circle cx="506" cy="102" r="44" fill="#f8d981"/><path d="M25 320 Q180 198 315 320 T615 290V420H25Z" fill="#91ba91"/><path d="M25 365Q220 285 410 367T615 343V420H25Z" fill="#618f75"/><g transform="translate('+x+' 195)"><ellipse cx="62" cy="194" rx="70" ry="12" fill="#365f4c" opacity=".3"/><path d="M28 104L11 175Q58 198 112 175L94 104Z" fill="#246f6a"/><circle cx="62" cy="59" r="41" fill="#e7b184"/><path d="M20 54Q20 2 62 11Q105 3 104 56L88 39 76 53 55 33 36 56Z" fill="#43352e"/><circle cx="48" cy="61" r="4" fill="#39332e"/><circle cx="77" cy="61" r="4" fill="#39332e"/><path d="M52 79Q62 87 73 79" fill="none" stroke="#75493e" stroke-width="3"/><path d="M32 99H92L90 117H70L66 155H47L54 117H30Z" fill="#efc75f"/></g><g transform="translate('+r+' 288)"><ellipse cx="42" cy="77" rx="50" ry="10" fill="#365f4c" opacity=".3"/><ellipse cx="38" cy="37" rx="32" ry="36" fill="#fffdf6"/><ellipse cx="20" cy="-7" rx="10" ry="33" fill="#fffdf6"/><ellipse cx="47" cy="-7" rx="10" ry="33" fill="#fffdf6"/><circle cx="27" cy="22" r="3.5" fill="#39332e"/><circle cx="50" cy="22" r="3.5" fill="#39332e"/><path d="M25 49L38 55 54 48 54 66 38 58 25 66Z" fill="#679ab6"/></g><path d="M320 135L330 159 356 159 336 175 343 200 320 185 297 200 304 175 284 159 310 159Z" fill="#f3c35c" stroke="#b18a3e" stroke-width="2"/>'+lines.map((s,j)=>'<text x="320" y="'+(478+j*35)+'" text-anchor="middle" font-family="sans-serif" font-size="26" font-weight="'+(i===0?'700':'500')+'" fill="#254a42">'+escape(s)+'</text>').join('')+'<text x="320" y="620" text-anchor="middle" font-family="sans-serif" font-size="15" fill="#68786c">'+(i===0?'MY STORY AI • Туршилтын хавтас':i+' / 12')+'</text></svg>';
  return 'data:image/svg+xml,'+encodeURIComponent(svg);
}
export function buildBook(data) {
  const {fixture}=data;
  if (fixture?.origin!=='MANUALLY_EDITED_SYNTHETIC') throw new Error('INVALID_PREVIEW');
  const story={title:fixture.title,pages:fixture.pages};
  const checked=inspectManuscript({choices:[{finish_reason:'stop',message:{content:JSON.stringify(story)}}]},5);
  if(checked.status!=='EDITORIAL_REVIEW_REQUIRED')throw new Error('FIXTURE_HOLD');
  return {title:story.title,label:'Зохиомол жишээ • гараар найруулсан • AI зураг, дуу биш',ratio:1,pages:[story.title,...story.pages].map((alt,i)=>({alt,src:picture(alt,i)}))};
}
export function buildReader(data) {
  const {template}=data;
  if(typeof template!=='string'||template.split('__BOOK_DATA__').length!==2)throw new Error('INVALID_PREVIEW');
  const payload=buildBook(data);
  return template.replace('__BOOK_DATA__',()=>JSON.stringify(payload).replace(/[<>&]/g,c=>'\\u'+c.charCodeAt(0).toString(16).padStart(4,'0')));
}
const headers={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex, nofollow','Content-Security-Policy':"default-src 'none'; img-src data:; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'; connect-src 'none'"};
const response=(body,status=200,type='text/plain; charset=utf-8',extra={})=>new Response(body,{status,headers:{...headers,'Content-Type':type,...extra}});
const json=(value,status=200)=>response(JSON.stringify(value),status,'application/json; charset=utf-8');
async function authorized(auth,key){if(typeof auth!=='string'||auth.length>512)return false;const hash=async s=>new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)));const a=await hash(auth),b=await hash('Basic '+btoa('preview:'+key));let diff=0;for(let i=0;i<a.length;i++)diff|=a[i]^b[i];return diff===0;}
function portal(catalog,download,sandbox){return '<!doctype html><html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MY STORY HERO</title><style>body{margin:0;background:#f8f4eb;color:#254a42;font:16px/1.6 system-ui,sans-serif}main{max-width:1040px;margin:auto;padding:32px 20px}h1{font-size:clamp(30px,5vw,52px);line-height:1.2}p{max-width:70ch}.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:28px 0}.card{background:white;border:1px solid #deddd4;border-radius:16px;padding:20px}.price{font-size:30px;font-weight:700}a{display:inline-flex;background:#205e47;color:white;padding:12px 22px;border-radius:10px;text-decoration:none;min-height:44px;align-items:center;box-sizing:border-box}a:focus-visible{outline:3px solid #bd9132}small{color:#51665e}.note{border-left:3px solid #bd9132;padding:12px;background:#fff9e9}</style><main><small>MY STORY HERO • ХУВИЙН ТУРШИЛТ</small><h1>Би өөрөө үлгэрийн баатар</h1><p>Хүүхэд бүр өөрийн үлгэрийн баатар.</p><p>Хүүхдийн нас, сонирхол, зан араншинд тохирсон 13 хуудастай үлгэрийн номын загвар.</p><p class="note">Энэ нь зөвхөн зохиомол жишээ. Бодит зураг, AI үүсгэлт, кино болон төлбөр идэвхжээгүй.</p><a href="/reader">13 хуудаст жишээ номыг нээх</a>'+(download?' <a href="/download/book.epub">EPUB татах</a>':'')+'<div class="cards">'+catalog.packages.map(p=>'<article class="card"><h2>'+escape(p.title)+'</h2><div class="price">'+p.price_mnt.toLocaleString('en-US')+'₮</div><small>Үнийн мэдээлэл • бодит захиалга хаалттай</small></article>').join('')+'</div>'+(sandbox?'<p><a href="/sandbox">Туршилтын ном захиалах</a> <a href="/sandbox/audio">Ярьдаг номын туршилт</a></p>':'')+'<p>Багц ахиулах үнийн зөрүү (урьдчилсан):</p><ul>'+catalog.upgrades.map(q=>'<li data-upgrade="'+escape(q.from_package)+':'+escape(q.to_package)+'">'+escape(catalog.packages.find(p=>p.id===q.from_package).title)+' → '+escape(catalog.packages.find(p=>p.id===q.to_package).title)+': <strong>'+q.amount_mnt.toLocaleString('en-US')+'₮</strong></li>').join('')+'</ul></main></html>'}
export async function handle(request,env,data) {
  if(typeof env?.PREVIEW_KEY!=='string'||!/^[!-~]{32,128}$/.test(env.PREVIEW_KEY))return response('Туршилт хаалттай.',503);
  if(!(await authorized(request.headers.get('Authorization'),env.PREVIEW_KEY)))return response('Нэвтрэх шаардлагатай.',401,'text/plain; charset=utf-8',{'WWW-Authenticate':'Basic realm="MY STORY AI private preview", charset="UTF-8"'});
  if(request.method!=='GET')return response('Зөвшөөрөгдөөгүй үйлдэл.',405,'text/plain; charset=utf-8',{Allow:'GET'});
  const path=new URL(request.url).pathname;
  if(path==='/api/health')return json({status:'PRIVATE_PREVIEW',pages:13,generation_enabled:false,checkout_enabled:false,photo_upload_enabled:false,production_ready:false});
  if(path==='/api/packages')return json(data.catalog);
  if(path==='/api/manuscript')return json(data.fixture);
  if(path==='/download/book.epub'){
    try{
      const encoded=data.epubBase64;
      if(typeof encoded!=='string'||encoded.length>1000000||!encoded.startsWith('UEsDB'))throw new Error('EPUB_MISSING');
      const raw=atob(encoded);
      if(raw.slice(0,4)!=='PK\x03\x04')throw new Error('EPUB_INVALID');
      return response(Uint8Array.from(raw,c=>c.charCodeAt(0)),200,'application/epub+zip',{'Content-Disposition':'attachment; filename="my-story-preview.epub"'});
    }catch{return response('EPUB бэлэн биш.',503);}
  }
  if(path==='/')return response(portal(data.catalog,Boolean(data.epubBase64),data.sandboxUI===true&&env.ORDER_SANDBOX_ENABLED==='1'&&Boolean(env.ORDER_DB)),200,'text/html; charset=utf-8');
  if(path==='/reader')return response(buildReader(data),200,'text/html; charset=utf-8');
  return response('Олдсонгүй.',404);
}

