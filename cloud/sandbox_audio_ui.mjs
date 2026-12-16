// Private operator UI only. It delegates all writes and asset access to the
// existing authenticated, same-origin, idempotent sandbox audio API.
const route='/sandbox/audio';
const root='/api/sandbox/audio-orders';
const safe={'Cache-Control':'private, no-store','X-Content-Type-Options':'nosniff','X-Frame-Options':'DENY','Referrer-Policy':'no-referrer','X-Robots-Tag':'noindex, nofollow','Content-Security-Policy':"default-src 'none'; frame-ancestors 'none'; base-uri 'none'"};
const denial=(status,error)=>new Response(JSON.stringify({error}),{status,headers:{...safe,'Content-Type':'application/json; charset=utf-8'}});
const enabled=env=>env?.ORDER_SANDBOX_ENABLED==='1'&&env.AUDIO_ORDER_SANDBOX_ENABLED==='1'&&env.MEDIA_AUDIO_PREVIEW_ENABLED==='1'&&env.MEDIA_PREVIEW_ENABLED==='0'&&!!env.ORDER_DB&&!!env.MEDIA_BUCKET&&typeof env.MEDIA_PREVIEW_MANIFEST==='string';
const slotOptions=Array.from({length:10},(_,i)=>'<option value="'+(i+1)+'">'+(i+1)+'</option>').join('');
const client=String.raw`
'use strict';
const $=id=>document.getElementById(id);
const root='/api/sandbox/audio-orders';
const labels={AWAITING_SANDBOX_AUTH:'Туршилтын баталгаажуулалт хүлээж байна',QUEUED:'Дараалалд байна',RUNNING:'Бэлтгэж байна',INTERRUPTED:'Тасалдсан — оператор шалгана',ASSEMBLED_TEST:'Туршилтын аудио ном бэлэн'};
let active=null,busy=false;
function hideMedia(){
 $('media').hidden=true;
 $('epub').removeAttribute('href');
 $('wav').removeAttribute('href');
 $('player').pause();
 $('player').removeAttribute('src');
 $('player').load();
}
function buttons(){
 $('submit').disabled=busy;
 $('check').disabled=busy||!active;
}
function show(order){
 if(!order||typeof order.id!=='string'||!(/^[a-f0-9]{32}$/.test(order.id))||order.package_id!=='audio'||order.mode!=='SYNTHETIC_TEST'||order.personalized!==false||order.imported_preview!==true||order.checkout_enabled!==false||order.release_allowed!==false||typeof order.state!=='string'||!Object.hasOwn(labels,order.state))throw Error('INVALID_RECEIPT');
 if(active&&order.id!==active)throw Error('WRONG_ORDER');
 active=order.id;
 $('result').textContent=labels[order.state]+'\nЗахиалгын дугаар: '+order.id;
 if(order.state==='ASSEMBLED_TEST'){
   const base=root+'/'+order.id;
   $('epub').href=base+'/readalong';
   $('wav').href=base+'/narration';
   $('player').src=base+'/narration';
   $('media').hidden=false;
 }
}
async function request(path,options){
 if(busy)return;
 busy=true;hideMedia();buttons();
 $('result').textContent='Туршилтын захиалгыг шалгаж байна…';
 try{
   const res=await fetch(path,{...options,credentials:'same-origin',cache:'no-store',redirect:'error',headers:{Accept:'application/json',...(options?.headers||{})}});
   if(![200,201,202].includes(res.status))throw Error('HTTP_'+res.status);
   show(await res.json());
 }catch{
   $('result').textContent='Захиалга баталгаажаагүй. Төлбөр аваагүй. Оператор тохиргоог шалгасны дараа төлвийг дахин шалгана уу.';
 }finally{busy=false;buttons();}
}
$('audio-order').addEventListener('submit',e=>{
 e.preventDefault();
 if(busy||!$('fictional').checked)return;
 const slot=Number($('slot').value);
 if(!Number.isInteger(slot)||slot<1||slot>10)return;
 active=null;
 request(root,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({slot})});
});
$('check').addEventListener('click',()=>{if(active&&!busy)request(root+'/'+active,{method:'GET'});});
buttons();
`;
function page(nonce,isEnabled,price){
 return `<!doctype html><html lang="mn"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MY STORY AI | Ярьдаг ном</title><style nonce="${nonce}">
 *{box-sizing:border-box}body{margin:0;background:#f8f4eb;color:#254a42;font:16px/1.6 system-ui,sans-serif}main{max-width:850px;margin:auto;padding:clamp(16px,4vw,32px)}h1{line-height:1.2;font-size:clamp(28px,5vw,44px)}nav{display:flex;gap:20px;flex-wrap:wrap}section{background:#fff;border:1px solid #deddd4;border-radius:16px;padding:clamp(16px,4vw,24px);margin-top:20px}label{display:block;font-weight:600}select,button,.action{font:inherit;min-height:44px;padding:10px 14px;border:1px solid #aab6ad;border-radius:9px}select{width:100%;max-width:180px}button,.action{background:#205e47;color:#fff;cursor:pointer;text-decoration:none;display:inline-flex;align-items:center;justify-content:center}button:disabled{opacity:.55;cursor:not-allowed}a{color:#205e47}a:focus-visible,button:focus-visible,select:focus-visible,input:focus-visible{outline:3px solid #bd9132;outline-offset:3px}.note{padding:12px 16px;background:#fff9e9;border-left:3px solid #bd9132}.actions{display:flex;gap:10px;flex-wrap:wrap;align-items:center}#result{white-space:pre-wrap;overflow-wrap:anywhere}audio{width:100%;margin:12px 0}[hidden]{display:none!important}
 </style></head><body><main><nav aria-label="Цэс"><a href="/">Үндсэн хуудас</a><a href="/sandbox">Номын захиалга</a><a href="/reader">Жишээ ном</a></nav><h1>Ярьдаг үлгэрийн ном</h1>
 <p class="note">Хувийн туршилт. Өмнө бэлтгэсэн EPUB болон дууны жишээг ашиглана. Бодит хүүхдийн мэдээлэл, AI үүсгэлт, төлбөр, кино байхгүй. Энэ нь шинэ хувийн ном үүсгэх үйлчилгээ биш.</p>
 <section><h2>Туршилтын аудио захиалга</h2><p>Багцын үнийн мэдээлэл: <strong>${price} ₮</strong>. Туршилтаар төлбөр авахгүй.</p>
 ${isEnabled?`<form id="audio-order"><label for="slot">Туршилтын дугаар (1–10)</label><select id="slot">${slotOptions}</select><p>Ижил дугаар нь өмнөх захиалгыг дахин ашиглана.</p><label><input type="checkbox" id="fictional" required> Зөвхөн бэлтгэсэн жишээгээр туршихаа батална.</label><p class="actions"><button id="submit" type="submit">Туршилтын захиалга үүсгэх</button><button id="check" type="button" disabled>Төлөв шалгах</button></p></form><p id="result" role="status" aria-live="polite"></p><div id="media" hidden><h3>Бэлэн аудио ном</h3><audio id="player" controls preload="none" aria-label="Үлгэрийн аудио тоглуулагч"></audio><div class="actions"><a class="action" id="epub">EPUB татах</a><a class="action" id="wav" download>WAV татах</a></div></div>`:'<p role="status">Аудио туршилт идэвхжээгүй байна. Оператор хадгалалтын файлын бүрэн бүтэн байдал, эрх болон зардлыг шалгана.</p>'}
 </section></main>${isEnabled?`<script nonce="${nonce}">${client}</script>`:''}</body></html>`;
}
export async function sandboxAudioUI(request,env,data,previewHandler){
 const url=new URL(request.url);
 if(url.pathname!==route)return null;
 if(url.protocol!=='https:')return denial(403,'HTTPS_REQUIRED');
 const gate=await previewHandler(new Request(new URL('/api/health',url),{headers:{Authorization:request.headers.get('Authorization')||''}}),env,data);
 if(gate.status!==200)return gate;
 if(request.method!=='GET')return denial(405,'METHOD_NOT_ALLOWED');
 if(url.search)return denial(404,'NOT_FOUND');
 if(env?.ORDER_SANDBOX_ENABLED!=='1'||!env.ORDER_DB)return denial(503,'SANDBOX_DISABLED');
 const price=data.catalog?.packages?.find(p=>p.id==='audio')?.price_mnt;
 if(!Number.isSafeInteger(price)||price<=0)return denial(503,'CATALOG_UNAVAILABLE');
 const nonce=crypto.randomUUID(),on=enabled(env);
 return new Response(page(nonce,on,price.toLocaleString('en-US')),{headers:{...safe,'Content-Type':'text/html; charset=utf-8','Content-Security-Policy':`default-src 'none'; style-src 'nonce-${nonce}'; script-src 'nonce-${nonce}'; connect-src 'self'; media-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'`}});
}
