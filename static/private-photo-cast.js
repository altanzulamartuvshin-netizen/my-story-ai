'use strict';
(() => {
const $=id=>document.getElementById(id),base='/api/private-photo-cast';
let state=null,projectId=null,busy=false,cap=null;
function el(tag,text,cls){const n=document.createElement(tag);if(text!==undefined)n.textContent=text;if(cls)n.className=cls;return n}
function msg(s,error=false){$('message').textContent=s;$('message').className=error?'error':''}
async function api(path,body){let options={credentials:'same-origin'};if(body!==undefined)Object.assign(options,{method:'POST',headers:{'Content-Type':'application/json','X-Story-Local':'1'},body:JSON.stringify(body)});const res=await fetch(base+path,options),d=await res.json();if(!res.ok)throw Error(d.error||'Хүсэлт амжилтгүй');return d}
function run(fn){return async e=>{e?.preventDefault();if(busy)return;busy=true;msg('');$('project').setAttribute('aria-busy','true');try{await fn()}catch(err){msg(err.message,true)}finally{busy=false;$('project').setAttribute('aria-busy','false')}}}
function button(text,fn,disabled=false){const b=el('button',text,'secondary');b.type='button';b.disabled=disabled;b.onclick=run(fn);return b}
function check(text){const l=el('label',undefined,'check'),i=el('input');i.type='checkbox';l.append(i,document.createTextNode(' '+text));return [l,i]}
function img(url,alt){const x=el('img');x.src=url;x.alt=alt;x.loading='lazy';return x}
function download(url,label){const a=el('a',label,'download secondary');a.href=url+'?download=1';a.download='';return a}
function pathFor(id){return '/'+projectId+'/people/'+id}
async function refreshList(){
 const projects=await api('');$('projects').replaceChildren();
 for(const p of projects){const row=el('div',undefined,'childrow');row.append(el('strong',p.label),
  button('Нээх',async()=>{projectId=p.id;await refresh()},!cap.storage_ready),
  button('Устгах',async()=>{if(confirm('Төслийн бүх хувийн зураг, дүр, үзэгдлийг устгах уу?')){await api('/'+p.id+'/delete',{});if(projectId===p.id){projectId=null;$('project').hidden=true}await refreshList()}}));$('projects').append(row)}
 if(!projects.length)$('projects').append(el('p','Төсөл байхгүй.'));
}
async function refresh(){state=await api('/'+projectId);$('project').hidden=false;$('title').textContent=state.label;render()}
function render(){
 const host=$('people'),roster=$('sceneCast'),scenes=$('scenes'),selected=new Set([...roster.querySelectorAll('input:checked')].map(x=>x.value));host.replaceChildren();roster.replaceChildren();scenes.replaceChildren();
 for(const p of state.people){
  const root=pathFor(p.id),tile=el('article',undefined,'tile');
  tile.append(el('h4',p.label+' · '+cap.roles[p.role]),el('p',p.state==='PHOTO_REQUIRED'?'Зураг шаардлагатай':p.state==='APPROVED'?'Эх зурагтай тулган баталсан':p.state==='REVIEW_REQUIRED'?'Хүний хяналт шаардлагатай':'Зураг бэлэн · мастер үүсгэнэ'));
  const refs=el('div',undefined,'tiles');
  for(const r of p.refs){const ref=el('div',undefined,'tile');ref.append(img(base+root+'/refs/'+r.id,'Эх лавлагаа'),button('Зураг устгах',async()=>{if(confirm('Эх зургийг өөрчлөхөд мастер болон дүрийн үзэгдлүүд хүчингүй болно.')){await api(root+'/refs/'+r.id+'/delete',{});await refresh()}}));refs.append(ref)}
  tile.append(refs);
  const f=el('input');f.type='file';f.accept='image/jpeg,image/png,image/webp';f.disabled=p.refs.length>=3;
  const [attest,attested]=check('Тусдаа нэг дүрийн тод зураг; ашиглах зөвшөөрөл хүчинтэй.');
  tile.append(f,attest,button('Зураг нэмэх',async()=>{const file=f.files[0];if(!file||!attested.checked)throw Error('Зураг сонгож, нэг хүний тусдаа зураг гэдгийг батална уу.');if(file.size>5*1024*1024)throw Error('5 MiB-аас бага зураг сонгоно уу.');if(p.master_sha256&&!confirm('Мастер болон өмнөх үзэгдлүүд устахыг зөвшөөрөх үү?'))return;
    const r=await fetch(base+root+'/refs',{method:'POST',credentials:'same-origin',headers:{'X-Story-Local':'1','X-Photo-Single-Subject':'1','Content-Type':file.type},body:file});const d=await r.json();if(!r.ok)throw Error(d.error);await refresh()},p.refs.length>=3));
  if(!p.master_sha256)tile.append(button('Зурагнаас дүр үүсгэх',async()=>{msg('Локал AI дүр боловсруулж байна…');await api(root+'/render',{confirm_local_render:true});await refresh()},!p.refs.length||!cap.render_ready));
  else{
   tile.append(img(base+root+'/master','3D хэв маягийн мастер дүр'));
   if(!p.approved){const [l1,c1]=check('Эх зурагтай нь ижил төрхтэй, нүдний шил зэрэг таних шинжийг хадгалсан.');const [l2,c2]=check('Зөвхөн энэ дүр байна.');const [l3,c3]=check('Аюулгүй дүрслэл.');tile.append(l1,l2,l3,button('Мастер дүр батлах',async()=>{await api(root+'/approve',{sha256:p.master_sha256,matches_photo:c1.checked,only_this_subject:c2.checked,safe:c3.checked});await refresh()}))}
   else tile.append(download(base+root+'/master','Баталсан зураг татах'));
   tile.append(button('Мастер устгаж дахин үүсгэх',async()=>{if(confirm('Мастер болон өмнөх үзэгдлүүд устахыг зөвшөөрөх үү?')){await api(root+'/reset',{});await refresh()}}));
  }
  tile.append(button('Дүр ба эх зургуудыг устгах',async()=>{if(confirm('Энэ дүрийн бүх зураг болон төслийн үзэгдлүүдийг устгах уу?')){await api(root+'/delete',{});await refresh()}}));host.append(tile);
  const [label,input]=check(p.label+' · '+cap.roles[p.role]+(p.approved?'':' · зураг/баталгаа шаардлагатай'));
  input.value=p.id;input.disabled=!p.approved;input.checked=Boolean(p.approved&&selected.has(p.id));roster.append(label)
 }
 $('createScene').disabled=!cap.render_ready||!state.people.length||state.people.some(p=>!p.approved);
 for(const s of state.scenes){
   const path='/'+projectId+'/scenes/'+s.id,tile=el('article',undefined,'tile');
   tile.append(img(base+path+'/image','Үзэгдэл'),el('p',s.action),el('p','Дүр: '+s.character_ids.map(id=>state.people.find(x=>x.id===id)?.label||'—').join(', ')));
   if(!s.approved){const [l1,c1]=check('Сонгосон дүр бүр эхтэйгээ таарч байна.');const [l2,c2]=check('Илүү, давхардсан, солигдсон хүн/амьтан байхгүй.');const [l3,c3]=check('Аюулгүй дүрслэл.');tile.append(l1,l2,l3,button('Үзэгдлийг батлах',async()=>{await api(path+'/approve',{sha256:s.sha256,all_selected_match:c1.checked,no_extra_people_or_pets:c2.checked,safe:c3.checked});await refresh()}))}
   else tile.append(download(base+path+'/image','Баталсан үзэгдэл татах'));
   tile.append(button('Үзэгдэл устгах',async()=>{await api(path+'/delete',{});await refresh()}));scenes.append(tile);
 }
}
$('newProject').onsubmit=run(async()=>{const p=await api('',{label:$('projectName').value,local_consent:$('localConsent').checked});$('newProject').reset();projectId=p.id;await refreshList();await refresh()});
$('addPerson').onsubmit=run(async()=>{await api('/'+projectId+'/people',{label:$('personName').value,role:$('role').value,authorized:$('rights').checked,single_subject:$('oneSubject').checked});$('addPerson').reset();await refresh()});
$('deleteProject').onclick=run(async()=>{if(!confirm('Бүх хувийн эх зураг, үүсгэсэн дүр, үзэгдлийг устгах уу?'))return;await api('/'+projectId+'/delete',{});projectId=null;$('project').hidden=true;await refreshList()});
$('sceneForm').onsubmit=run(async()=>{const ids=[...$('sceneCast').querySelectorAll('input:checked')].map(x=>x.value);if(!ids.length||ids.length>cap.max_scene_people)throw Error('Баталсан 1–4 дүр сонгоно уу.');if(!$('completeCast').checked)throw Error('Бүх оролцогчийг батална уу.');msg('Локал AI хамтарсан үзэгдэл боловсруулж байна…');await api('/'+projectId+'/scenes',{character_ids:ids,action:$('sceneAction').value,confirm_cast_complete:true,confirm_local_render:true});$('completeCast').checked=false;await refresh()});
(async()=>{try{cap=await api('/status');$('privacyStatus').textContent=cap.render_ready?'Хамгаалагдсан локал зураг боловсруулалт бэлэн.':cap.storage_ready?'Зураг хадгалах боломжтой. Локал Qwen + CUDA бэлэн биш тул AI үүсгэлт хаалттай.':'Хамгаалалттай локал горим идэвхгүй. Зураг оруулах боломжгүй.';$('newProject').hidden=!cap.storage_ready;for(const [key,label] of Object.entries(cap.roles)){const o=el('option',label);o.value=key;$('role').append(o)}await refreshList()}catch(e){msg('Хувийн урланд хэрэглэгчээр нэвтэрч, зөвшөөрөгдсөн локал горим ашиглана уу. '+e.message,true)}})();
})();
