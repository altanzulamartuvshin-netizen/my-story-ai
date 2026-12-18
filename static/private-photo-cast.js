'use strict';
(() => {
const $=id=>document.getElementById(id),base='/api/private-photo-cast';
let state=null,projectId=null,busy=false,cap=null,story=null,loadedStoryKey=null,editingApprovedRevision=null,media=null,mediaEditing=false;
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
  button('Нээх',async()=>{projectId=p.id;mediaEditing=false;await refresh()},!cap.storage_ready),
  button('Устгах',async()=>{if(confirm('Төслийн бүх хувийн зураг, дүр, үзэгдлийг устгах уу?')){await api('/'+p.id+'/delete',{});if(projectId===p.id){projectId=null;story=null;loadedStoryKey=null;$('project').hidden=true}await refreshList()}}));$('projects').append(row)}
 if(!projects.length)$('projects').append(el('p','Төсөл байхгүй.'));
}
async function refresh(){state=await api('/'+projectId);story=await api('/'+projectId+'/story');media=story?.approved&&!story.stale?await api('/'+projectId+'/story/media'):null;$('project').hidden=false;$('title').textContent=state.label;render();renderStory()}
function render(){
 const host=$('people'),roster=$('sceneCast'),scenes=$('scenes'),selected=new Set([...roster.querySelectorAll('input:checked')].map(x=>x.value));host.replaceChildren();roster.replaceChildren();scenes.replaceChildren();
 for(const p of state.people){
  const root=pathFor(p.id),tile=el('article',undefined,'tile');
  tile.append(el('h4',p.label+' · '+cap.roles[p.role]),el('p',p.state==='PHOTO_REQUIRED'?'Зураг шаардлагатай':p.state==='APPROVED'?'Эх зурагтай тулган баталсан':p.state==='REVIEW_REQUIRED'?'Хүний хяналт шаардлагатай':'Зураг бэлэн · мастер үүсгэнэ'));
  const refs=el('div',undefined,'tiles');
  for(const r of p.refs){const ref=el('div',undefined,'tile');ref.append(img(base+root+'/refs/'+r.id,'Эх лавлагаа'),button('Зураг устгах',async()=>{if(confirm('Эх зургийг өөрчлөхөд мастер болон дүрийн үзэгдлүүд хүчингүй болно.')){await api(root+'/refs/'+r.id+'/delete',{});await refresh()}}));refs.append(ref)}
  tile.append(refs);
  if(p.fictional_animal)tile.append(el('p','Зохиомол амьтан · '+p.fictional_animal.appearance));
  if(!p.fictional_animal){
  const f=el('input');f.type='file';f.accept='image/jpeg,image/png,image/webp';f.disabled=p.refs.length>=3;
  const [attest,attested]=check('Тусдаа нэг дүрийн тод зураг; ашиглах зөвшөөрөл хүчинтэй.');
  tile.append(f,attest,button('Зураг нэмэх',async()=>{const file=f.files[0];if(!file||!attested.checked)throw Error('Зураг сонгож, нэг хүний тусдаа зураг гэдгийг батална уу.');if(file.size>5*1024*1024)throw Error('5 MiB-аас бага зураг сонгоно уу.');if(p.master_sha256&&!confirm('Мастер болон өмнөх үзэгдлүүд устахыг зөвшөөрөх үү?'))return;
    const r=await fetch(base+root+'/refs',{method:'POST',credentials:'same-origin',headers:{'X-Story-Local':'1','X-Photo-Single-Subject':'1','Content-Type':file.type},body:file});const d=await r.json();if(!r.ok)throw Error(d.error);await refresh()},p.refs.length>=3));
  }
  if(!p.master_sha256)tile.append(button(p.fictional_animal?'Зохиомол амьтны дүр үүсгэх':'Зурагнаас дүр үүсгэх',async()=>{msg('Локал AI дүр боловсруулж байна…');await api(root+'/render',{confirm_local_render:true});await refresh()},(!p.fictional_animal&&!p.refs.length)||!cap.render_ready));
  else{
   tile.append(img(base+root+'/master','3D хэв маягийн мастер дүр'));
   if(!p.approved){const [l1,c1]=check(p.fictional_animal?'Зохиомол амьтны батлах төрхтэй нийцсэн.':'Эх зурагтай нь ижил төрхтэй, нүдний шил зэрэг таних шинжийг хадгалсан.');const [l2,c2]=check('Зөвхөн энэ дүр байна.');const [l3,c3]=check('Аюулгүй дүрслэл.');tile.append(l1,l2,l3,button('Мастер дүр батлах',async()=>{await api(root+'/approve',{sha256:p.master_sha256,matches_photo:c1.checked,only_this_subject:c2.checked,safe:c3.checked});await refresh()}))}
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
function storyPath(suffix=''){return '/'+projectId+'/story'+suffix}
function storyBinding(){return {revision:story.revision,plan_sha256:story.plan_sha256}}
function pageName(i){return i===0?'Хавтас':i+'-р хуудас'}
async function checkAndRepair(d,allowRepair=true){
 msg('Бүтэн санаа, шалтгаан, төгсгөлийг локал редактороор шалгаж байна…');
 try{
   let audited=await api(storyPath('/review'),{revision:d.revision,plan_sha256:d.plan_sha256,confirm_local_text:true});
   if(allowRepair&&!audited.audit_pass&&(audited.receipt.repair_count||0)<1){
     msg('Дутуу агуулгыг оллоо. Санааг хадгалж бүтэн зохиолыг нэг удаа засаж байна…');
     const corrected=await api(storyPath('/repair'),{revision:audited.revision,plan_sha256:audited.plan_sha256,audit_sha256:audited.audit_sha256,confirm_local_text:true});
     msg('Зассан зохиолыг дахин шалгаж байна…');
     await api(storyPath('/review'),{revision:corrected.revision,plan_sha256:corrected.plan_sha256,confirm_local_text:true})
   }
 }finally{await refresh()}
}

function textInput(value,max,rows=3){
 const t=el('textarea');t.value=value;t.maxLength=max;t.rows=rows;return t
}
function labeled(label,input){const l=el('label',label);l.append(input);return l}
function castEditor(ids){
 const root=el('div');const sorted=[...ids.map(id=>state.people.find(p=>p.id===id)).filter(Boolean),...state.people.filter(p=>!ids.includes(p.id))];for(const p of sorted){const [l,c]=check(p.label+' · '+cap.roles[p.role]);c.value=p.id;c.checked=ids.includes(p.id);root.append(l)}
 return {root,values:()=>[...root.querySelectorAll('input:checked')].map(x=>x.value)}
}
function renderStory(){
 const host=$('storyResult');host.replaceChildren();
 const key=projectId+':'+(story?.revision||'new'),changed=key!==loadedStoryKey;
 const currentHero=changed?story?.intake.hero_id:$('hero').value;
 $('hero').replaceChildren();
 for(const p of state.people){const o=el('option',p.label+' · '+cap.roles[p.role]);o.value=p.id;$('hero').append(o)}
 if(state.people.some(p=>p.id===currentHero))$('hero').value=currentHero;
 if(changed){
   $('idea').value=story?.intake.idea||'';$('requirements').value=(story?.intake.requirements||[]).map(x=>x.text).join('\n');
   $('storyAge').value=String(story?.intake.age||3);$('storyLength').value=String(story?.intake.page_count||9);
   $('storyCastConfirmed').checked=false;$('storyLocalConfirmed').checked=false;loadedStoryKey=key
 }
 const ready=state.people.length>0&&state.people.every(p=>p.approved),textReady=cap.story_text_enabled&&cap.render_ready;
 $('makeStory').disabled=!ready||!textReady;
 $('storyAvailability').textContent=!ready?'Дүр бүрийн зураг, мастерийг эхлээд батална.':!textReady?'Локал Qwen зураг болон Ollama бичвэрийн тохиргоо шаардлагатай. Гаднын AI-р орлуулахгүй.':'Санаагаа бүтнээр оруулж, заавал тусгах зүйлсээ мөрөөр бичнэ үү.';
 if(!story)return;
 host.append(el('h3',story.plan.title),el('p','Хэрэглэгчийн санаа: '+story.intake.idea),el('p','Зохиолын хувилбар · '+(story.stale?'Зураг өөрчлөгдсөн':story.approved?'Баталсан':story.audit_pass?'Хяналт тэнцсэн':story.audit?'Засвар шаардлагатай':'Ноорог')));
 if(story.stale){host.append(el('p','Эх санаа хадгалагдсан. Дүрийн зураг өөрчлөгдсөн тул бүтэн үлгэрийг шинээр холбож үүсгэнэ үү.','notice'));return}
 const editable=!story.approved||editingApprovedRevision===story.revision,plan=story.plan,editor=el('div',undefined,'story-editor');
 if(story.approved){
   if(editable)host.append(el('p','Засвар хадгалбал өмнөх бүх зураг болон баталгаа хүчингүй болно.','notice'),button('Засвар цуцлах',async()=>{editingApprovedRevision=null;renderStory()}));
   else host.append(button('Баталсан зохиолоо засах',async()=>{editingApprovedRevision=story.revision;renderStory()}));
 }
 const titleInput=textInput(plan.title,75,1);
 if(editable)editor.append(labeled('Гарчиг',titleInput));
 const coverAction=textInput(plan.cover.action,350),coverCast=castEditor(plan.cover.character_ids);
 if(editable){const ct=el('article',undefined,'tile');ct.append(el('h4','Хавтас'),labeled('Зургийн үйлдэл',coverAction),coverCast.root);editor.append(ct)}
 const pageEditors=[];
 for(const p of plan.pages){
   const t=el('article',undefined,'tile');t.append(el('h4',pageName(p.number)+' · '+story.beat_labels[p.beat]));
   const text=textInput(p.text,190),action=textInput(p.action,350),cast=castEditor(p.character_ids);
   if(editable)t.append(labeled('Үлгэрийн өгүүлэмж',text),labeled('Зургийн үйлдэл',action),cast.root);
   else t.append(el('p',p.text),el('p','Дүрүүд: '+p.character_ids.map(id=>state.people.find(x=>x.id===id)?.label||'—').join(', '),'small'));
   pageEditors.push({p,text,action,cast});editor.append(t);
 }
 if(editable){
   editor.append(button('Зохиолын засварыг хадгалах',async()=>{
     await api(storyPath('/edit'),{...storyBinding(),plan:{title:titleInput.value,cover:{action:coverAction.value,character_ids:coverCast.values()},
       pages:pageEditors.map(({p,text,action,cast})=>({number:p.number,beat:p.beat,text:text.value,action:action.value,character_ids:cast.values()}))}});editingApprovedRevision=null;await refresh()
   }));
 }
 host.append(editor);
 if(!story.audit&&!story.approved){
   host.append(button('Бүтэн агуулга, шалтгаан, төгсгөлийг AI-аар шалгах',async()=>{
     if(pageEditors.some(x=>x.text.value!==x.p.text||x.action.value!==x.p.action||JSON.stringify(x.cast.values())!==JSON.stringify(x.p.character_ids))||titleInput.value!==plan.title||coverAction.value!==plan.cover.action||JSON.stringify(coverCast.values())!==JSON.stringify(plan.cover.character_ids))throw Error('Эхлээд зохиолын засвараа хадгална уу.');
     await checkAndRepair(story)
   },!textReady));
 }
 if(story.audit){
   const panel=el('section',undefined,'story-audit');panel.append(el('h3',story.audit_pass?'Агуулгын хяналт тэнцсэн · хэрэглэгч батална':'Агуулга дутуу · засвар шаардлагатай'));
   for(const [group,checks] of Object.entries(story.audit)){
     for(const [id,v] of Object.entries(checks)){
       const label=group==='criteria'?story.criteria[id]:story.intake.requirements.find(x=>x.id===id)?.text;
       const card=el('article',undefined,'tile');card.append(el('strong',(v.pass?'✓ ':'✗ ')+label),el('p',v.reason));
       for(const e of v.evidence)card.append(el('p',pageName(e.page)+': «'+e.quote+'»','small'));
       panel.append(card)
     }
   }
   if(!story.approved&&story.audit_pass){
     const fields={idea_complete:'Хэрэглэгчийн бүх санаа, шаардлага бүтэн орсон.',cause_clear:'Яагаад үйлдэл нь үр дүнтэйг ойлгомжтой харуулсан.',ending_complete:'Дутуу үлдээгүй, бүрэн төгссөн.',cast_correct:'Зөвхөн баталсан зурагтай дүрүүд оролцсон.',safe:'Насанд тохирсон, аюулгүй.'};
     const inputs={};for(const [k,v] of Object.entries(fields)){const [l,c]=check(v);panel.append(l);inputs[k]=c}
     panel.append(button('Үлгэрийн эцсийн эхийг батлах',async()=>{
       const changed=pageEditors.some(x=>x.text.value!==x.p.text||x.action.value!==x.p.action||JSON.stringify(x.cast.values())!==JSON.stringify(x.p.character_ids))||titleInput.value!==plan.title||coverAction.value!==plan.cover.action||JSON.stringify(coverCast.values())!==JSON.stringify(plan.cover.character_ids);
       if(changed)throw Error('Шалгасан хувилбарт өөрчлөлт орсон. Засвараа хадгалж дахин шалгана уу.');
       await api(storyPath('/approve'),{...storyBinding(),audit_sha256:story.audit_sha256,...Object.fromEntries(Object.entries(inputs).map(([k,c])=>[k,c.checked]))});await refresh()
     }))
   }
   if(!story.audit_pass&&!story.approved&&(story.receipt.repair_count||0)<1)panel.append(button('AI-аар дутуу агуулгыг засах',async()=>{
     const corrected=await api(storyPath('/repair'),{...storyBinding(),audit_sha256:story.audit_sha256,confirm_local_text:true});await refresh();await checkAndRepair(corrected,false)
   },!textReady));
   if(!story.audit_pass)panel.append(el('p','Засварын дараа ч шаардлага дутуу бол ном гаргахгүй. Санаагаа хадгалж зохиолоо засна уу.','notice'));
   host.append(panel);
 }
 if(!story.approved||editable)return;
 const gallery=el('section',undefined,'story-art');gallery.append(el('h3','3. Үлгэрийн зурагт ном'));
 const existing=new Map(story.art.map(x=>[x.page,x]));
 const numbers=[0,...plan.pages.map(p=>p.number)],missing=numbers.filter(i=>!existing.has(i));
 gallery.append(el('p',story.art.filter(x=>x.approved).length+' / '+numbers.length+' зураг баталсан.'));
 if(missing.length)gallery.append(button('Үлдсэн бүх хуудасны зураг үүсгэх',async()=>{
   if(!confirm(missing.length+' хуудасны зургийг локал AI-аар үүсгэх үү?'))return;
   // Persist one page per request; on interruption completed pages are retained.
   try{for(const i of missing){msg(pageName(i)+' боловсруулж байна…');await api(storyPath('/pages/'+i+'/render'),{...storyBinding(),confirm_local_render:true})}}finally{await refresh()}
 },!cap.render_ready));
 for(const i of numbers){
   const content=i===0?{...plan.cover,text:plan.title}:plan.pages[i-1],a=existing.get(i),tile=el('article',undefined,'tile');
   tile.append(el('h4',pageName(i)),el('p',content.text),el('p','Дүр: '+content.character_ids.map(id=>state.people.find(x=>x.id===id)?.label||'—').join(', '),'small'));
   if(!a){tile.append(button('Энэ хуудасны зураг үүсгэх',async()=>{await api(storyPath('/pages/'+i+'/render'),{...storyBinding(),confirm_local_render:true});await refresh()},!cap.render_ready))}
   else{
     tile.append(img(base+storyPath('/pages/'+i+'/image'),pageName(i)+' · үлгэрийн зураг'));
     if(!a.approved){
       const fields={matches_text:'Зураг энэ хуудасны үйлдэл, бичвэртэй нийцсэн.',all_selected_match:'Сонгосон хүн бүр эх зурагтай таарч байна.',no_extra_people_or_pets:'Илүү, давхардсан хүн/амьтан алга.',safe:'Аюулгүй дүрслэл.'},inputs={};
       for(const [k,v] of Object.entries(fields)){const [l,c]=check(v);tile.append(l);inputs[k]=c}
       tile.append(button('Зураг батлах',async()=>{await api(storyPath('/pages/'+i+'/approve'),{...storyBinding(),sha256:a.sha256,...Object.fromEntries(Object.entries(inputs).map(([k,c])=>[k,c.checked]))});await refresh()}))
     }else tile.append(el('p','Баталсан зураг'));
     tile.append(button('Зураг устгаж засах',async()=>{if(confirm('Зөвхөн энэ хуудасны зургийг дахин үүсгэхээр устгах уу?')){await api(storyPath('/pages/'+i+'/reset'),{...storyBinding(),sha256:a.sha256});await refresh()}}))
   }gallery.append(tile)
 }
 if(story.book_ready){const a=el('a','Бүх хуудсыг агуулсан зурагт ном PDF татах','download');a.href=base+storyPath('/book.pdf');a.download='my-story.pdf';gallery.append(a)}
 else gallery.append(el('p','Бүх өгүүлэмж, зураг батлагдсаны дараа л бүтэн PDF гарна.'));
 host.append(gallery);renderMedia(host)
}

function mediaPath(suffix=''){return storyPath('/media'+suffix)}
function mediaBinding(){return {binding:media.binding}}
function mediaPlayer(kind,path){const a=el(kind);a.controls=true;a.preload='none';a.src=base+path;return a}
function splitExact(text){
 const pieces=text.match(/“[^”]*”|«[^»]*»|[^“«]+|[“«]/gu)||[text],out=[];
 for(let part of pieces){
   while(part.length>110){let at=part.lastIndexOf(' ',100)+1;if(at<1)at=100;out.push(part.slice(0,at));part=part.slice(at)}
   if(part)out.push(part)
 }
 // A fragment containing only whitespace cannot be spoken: preserve it on its neighbour.
 for(let i=out.length-1;i>=0;i--)if(!out[i].trim()&&out.length>1){if(i)out[i-1]+=out[i];else out[1]=out[i]+out[1];out.splice(i,1)}
 return out
}
function renderMedia(host){
 if(!media)return;
 const area=el('section',undefined,'story-art');area.append(el('h3','4. Дуут ном · ElevenLabs v4'),el('p','Зөвхөн баталсан үлгэрийн унших мөрийг ElevenLabs-д илгээнэ. Зураг болон эх санааг илгээхгүй. Дүрийн хоолой бүрийг сонгож сонсоно.'));
 const plan=story.plan,pages=[{text:plan.title,...plan.cover},...plan.pages],names=media.roles;
 const has=media.status==='CONFIGURED',editing=!has||mediaEditing;
 if(has&&!editing)area.append(button('Яригч, хоолой, дуудлагыг засах',async()=>{mediaEditing=true;renderStory()}));
 if(editing){
   const holder=el('div'),rows=[],voiceFields={};
   const current=has?media.contract.pages.map(p=>p.lines.map(x=>({role:x.role,text:x.text}))):pages.map((p,i)=> (i===0?[p.text]:splitExact(p.text)).map(t=>({text:t,role:i===0?'narrator':''})));
   function showAssignments(assignments){
     holder.replaceChildren();rows.length=0;
     pages.forEach((p,i)=>{
       const card=el('article',undefined,'tile'),lineHost=el('div'),list=[];card.append(el('strong',pageName(i)),el('p',p.text));
       const allowed=['narrator',...p.character_ids.map(id=>'p_'+id)];
       function addLine(part,index=list.length){
         const root=el('div',undefined,'tile'),t=textInput(part.text,150,2),role=el('select');
         const empty=el('option','Яригчийг сонго');empty.value='';role.append(empty);
         for(const r of (i===0?['narrator']:allowed)){const o=el('option',names[r]);o.value=r;role.append(o)}
         role.value=part.role||'';if(i===0)role.disabled=true;
         root.append(labeled('Эх зохиолын яг энэ хэсэг',t),labeled('Яригч',role));
         const item={root,t,role};list.splice(index,0,item);
         if(i!==0){
           root.append(button('Энэ мөрийг хуваах',async()=>{
             const at=t.selectionStart>0&&t.selectionStart<t.value.length?t.selectionStart:Math.floor(t.value.length/2);
             if(!at||at===t.value.length)throw Error('Хуваах байр сонгоно уу.');
             const rest=t.value.slice(at);t.value=t.value.slice(0,at);addLine({text:rest,role:''},list.indexOf(item)+1)
           }),button('Мөр устгах',async()=>{if(list.length<=1)throw Error('Хоосон хуудас байж болохгүй.');list.splice(list.indexOf(item),1);root.remove()}));
         }
         lineHost.insertBefore(root,lineHost.children[index]||null);
       }
       assignments[i].forEach(part=>addLine(part));card.append(lineHost);holder.append(card);rows.push(list);
     });
   }
   showAssignments(current);
   area.append(button('AI-аар яригчийн санал авах (локал)',async()=>{
     const v=await api(mediaPath('/suggest'),{...storyBinding(),confirm_local_text:true});showAssignments(v.assignments);
     msg('Яригчийн саналыг үг бүрээр хянаж, тохирох хоолойг сонгоно уу.')
   },!cap.story_text_enabled),holder);
   const voicebox=el('div',undefined,'tile');voicebox.append(el('h4','Яригчийн ElevenLabs voice ID ба дуудлага'));
   for(const [role,name] of Object.entries(names)){
     const id=el('input');id.maxLength=20;id.placeholder='20 тэмдэгт voice ID';id.value=has?media.contract.cast[role]?.voice_id||'':'';
     const label=el('input');label.maxLength=128;label.placeholder='Хоолойн нэр';label.value=has?media.contract.cast[role]?.label||'':'';
     const [effect,fx]=check('Зохиомол хүүхэдлэг өнгө (сонсож батлах)');fx.checked=has&&media.contract.voice_effects?.[role]==='cartoon_young_v1';
     const tile=el('div',undefined,'tile');tile.append(el('strong',name),labeled('Voice ID',id),labeled('Хоолойн нэр',label));if(role!=='narrator')tile.append(effect);voicebox.append(tile);voiceFields[role]={id,label,fx};
   }
   const pron=textInput(has?(media.contract.pronunciations||[]).map(r=>r.source+' → '+r.spoken).join('\n'):'',1600,3);
   voicebox.append(labeled('Дуудлага засах (нэг мөр: эх үг → дуугарах үг)',pron),button('Яриа, хоолойны хувилбар хадгалах',async()=>{
     const assignments=rows.map(list=>list.map(x=>({role:x.role.value,text:x.t.value})));
     const used=new Set(assignments.flat().map(x=>x.role));if(used.has(''))throw Error('Яригч бүрийг сонгоно уу.');
     const voices={},voice_effects={};for(const role of used){const f=voiceFields[role];voices[role]={voice_id:f.id.value.trim(),label:f.label.value.trim()};if(role!=='narrator'&&f.fx.checked)voice_effects[role]='cartoon_young_v1'}
     const pronunciations=pron.value.split(/\r?\n/).filter(s=>s.trim()).map(s=>{const p=s.split('→');if(p.length!==2)throw Error('Дуудлагыг эх үг → дуугарах үг хэлбэрээр бичнэ.');return {source:p[0].trim(),spoken:p[1].trim()}});
     await api(mediaPath('/setup'),{...storyBinding(),assignments,voices,pronunciations,voice_effects,replace_binding:has?media.binding:null});mediaEditing=false;await refresh()
   }));area.append(voicebox);if(has)area.append(button('Засвар цуцлах',async()=>{mediaEditing=false;renderStory()}));host.append(area);return
 }
 const all=media.contract.pages.flatMap(p=>p.lines.map(l=>({...l,page:p.page}))),done=new Map(media.lines.map(x=>[x.line,x]));
 area.append(el('p',media.characters+' тэмдэгт · '+media.lines.filter(x=>x.reviewed).length+' / '+all.length+' мөр баталсан.'));
 if(!media.approved){
   const [a,aa]=check('Эх зохиол, яригч, хоолойн ID, дуудлагын хувилбарыг шалгасан.');const [b,bb]=check('Зөвхөн энэ хувилбарын унших бичвэрийг ElevenLabs-д илгээхийг зөвшөөрнө.');const [c,cc]=check('Байгаа кредитээ шалгасан; шинэ төлбөр/багц авахгүй.');
   area.append(a,b,c,button('Дууны хувилбар батлах',async()=>{await api(mediaPath('/approve'),{...mediaBinding(),exact_speakers:aa.checked,text_only_consent:bb.checked,existing_credits:cc.checked,characters:media.characters});await refresh()}));
 }else{
   const uncertain=media.lines.some(x=>x.state==='RESERVED');
   const targets=(media.auditions_ready?all.map(l=>l.id):media.audition_lines).filter(i=>!done.has(i));
   if(!cap.voice_enabled)area.append(el('p','ElevenLabs ажиллуулах операторын тохиргоо болон FFmpeg шаардлагатай.','notice'));
   if(uncertain)area.append(el('p','Өмнөх дууны хүсэлт тодорхойгүй. Оператор кредитийг шалгах хүртэл зогссон.','notice'));
   if(targets.length)area.append(button(media.auditions_ready?'Үлдсэн бүх яриаг уншуулах':'Дүр бүрийн дууны дээж үүсгэх',async()=>{
     if(!confirm('Байгаа кредит ашиглан '+targets.length+' мөрийг яг баталсан хоолойгоор уншуулах уу?'))return;
     try{for(const i of targets){msg('Дууны мөр '+i+' боловсруулж байна…');await api(mediaPath('/lines/'+i+'/render'),{...mediaBinding(),confirm_existing_credits:true})}}finally{await refresh()}
   },!cap.voice_enabled||uncertain));
   for(const l of all){
     const r=done.get(l.id),tile=el('article',undefined,'tile');tile.append(el('strong',pageName(l.page)+' · '+names[l.role]+' · '+media.contract.cast[l.role].label),el('p',l.text));
     if(l.spoken!==l.text.trim())tile.append(el('p','Унших дуудлага: '+l.spoken,'small'));
     if(r?.state==='COMPLETE'){
       tile.append(mediaPlayer('audio',mediaPath('/lines/'+l.id+'/audio')));
       if(!r.reviewed){const [a,aa]=check('Бичвэр бүтнээрээ зөв уншсан.'),[b,bb]=check('Яг сонгосон дүрийн хоолой.');tile.append(a,b,button('Энэ мөрийг батлах',async()=>{await api(mediaPath('/lines/'+l.id+'/review'),{...mediaBinding(),sha256:r.sha256,text_match:aa.checked,speaker_match:bb.checked});await refresh()}))}
       else tile.append(el('p','Сонсож баталсан','small'));
     }else tile.append(el('p',r?'Тодорхойгүй хүсэлт':'Хүлээгдэж буй','small'));
     area.append(tile)
   }
 }
 if(media.audio_ready)area.append(download(base+mediaPath('/audiobook.mp3'),'Бүтэн дуут ном MP3 татах'));
 host.append(area);
 const film=el('section',undefined,'story-art');film.append(el('h3','5. Хөдөлгөөнт хүүхэлдэйн кино'),el('p','Баталсан хуудасны зургаас хөдөлгөөнт үзэгдэл үүсгэнэ. Дүрүүд ярьж, өгүүлэгчийн мөрүүдийг дуугүй үйлдлээр харуулна. Уруулын нарийн синк болон 3D модель автоматаар батлагдаагүй.'));
 if(!media.audio_ready)film.append(el('p','Бүх яриа, хоолойгоо сонсож батална уу.'));
 else if(media.film_blocker)film.append(el('p',media.film_blocker,'notice'));
 else {
   if(!cap.motion_configured)film.append(el('p','Локал Wan 2.2 GPU орчин тохируулах шаардлагатай. Статик зураг хөдөлгөөн гэж орлуулахгүй.','notice'));
   const unknown=media.shots.some(s=>s.state==='RUNNING'),remaining=media.shots.filter(s=>s.state==='PENDING');
   if(unknown)film.append(el('p','Өмнөх үзэгдлийн үр дүн тодорхойгүй. Оператор шалгана.','notice'));
   if(remaining.length)film.append(button('Үлдсэн '+remaining.length+' хөдөлгөөнт үзэгдэл үүсгэх',async()=>{
     if(!confirm('Баталсан зураг болон ярианаас локал GPU дээр үзэгдлүүд үүсгэх үү?'))return;
     try{for(const s of remaining){msg('Киноны үзэгдэл '+s.shot+' боловсруулж байна…');await api(mediaPath('/shots/'+s.shot+'/render'),{...mediaBinding(),shot_binding:s.binding,confirm_local_motion:true})}}finally{await refresh()}
   },!cap.motion_configured||unknown));
   for(const s of media.shots){
     const t=el('article',undefined,'tile');t.append(el('strong','Үзэгдэл '+s.shot+' · '+pageName(s.page)+' · '+(s.kind==='DIALOGUE'?s.actor:'Үйлдэл')),el('p',s.action));if(s.spoken)t.append(el('p',s.spoken));
     if(s.state==='COMPLETE'){
       t.append(mediaPlayer('video',mediaPath('/shots/'+s.shot+'/video')));
       if(!s.reviewed){const inputs={};for(const [key,label] of Object.entries({action_match:'Үйл явдал, сургамжтай нийцсэн бодит хөдөлгөөн.',identity_match:'Баталсан дүр, төрхийг хадгалсан, илүү хүнгүй.',speaker_match:'Зөв дүр ярьж, үйлдлийн хэсэг яриагүй; дуу дүрс таарсан.',safe:'Аюулгүй.'})){const [l,c]=check(label);t.append(l);inputs[key]=c}
         t.append(button('Үзэгдлийг батлах',async()=>{await api(mediaPath('/shots/'+s.shot+'/review'),{...mediaBinding(),sha256:s.sha256,...Object.fromEntries(Object.entries(inputs).map(([k,c])=>[k,c.checked]))});await refresh()}))}
       else t.append(el('p','Баталсан'));
       t.append(button('Энэ үзэгдлийг дахин үүсгэх',async()=>{if(confirm('Энэ үзэгдэл болон бүтэн киноны баталгаа устах уу?')){await api(mediaPath('/shots/'+s.shot+'/reset'),{...mediaBinding(),sha256:s.sha256});await refresh()}}));
     }else if(s.state==='FAILED'){
       t.append(el('p','Үүсгэлт амжилтгүй.'),button('Дахин үүсгэхээр бэлтгэх',async()=>{await api(mediaPath('/shots/'+s.shot+'/reset'),{...mediaBinding(),sha256:null});await refresh()}))
     }else t.append(el('p',s.state==='RUNNING'?'Тодорхойгүй':'Хүлээгдэж буй'));
     film.append(t)
   }
   if(media.movie_assemble_ready&&!media.movie_preview_sha256)film.append(button('Бүтэн кино угсрах',async()=>{await api(mediaPath('/movie/assemble'),{...mediaBinding(),confirm_assemble:true});await refresh()}));
   if(media.movie_preview_sha256){
     film.append(el('h4','Бүтэн киног үзэж хянах'),mediaPlayer('video',mediaPath('/film-preview.mp4')));
     if(!media.movie_ready){const inputs={};for(const [key,label] of Object.entries({idea_complete:'Эх санаа бүрэн илэрхийлэгдсэн.',cause_clear:'Яагаад, хэрхэн үр дүнд хүрснийг ойлгомжтой үзүүлсэн.',ending_complete:'Үйл явдал бүрэн төгссөн.',visual_continuity:'Хөдөлгөөн, дүрийн төрх, үзэгдлийн холбоо зөв.',voices_correct:'Дүрүүд өөрсдөө ярьж, дуу дүрс таарч байна.',safe:'Насанд тохирсон, аюулгүй.'})){const [l,c]=check(label);film.append(l);inputs[key]=c}
       film.append(button('Бүтэн кино батлах',async()=>{await api(mediaPath('/movie/approve'),{...mediaBinding(),sha256:media.movie_preview_sha256,...Object.fromEntries(Object.entries(inputs).map(([k,c])=>[k,c.checked]))});await refresh()}))}
   }
   if(media.movie_ready)film.append(download(base+mediaPath('/film.mp4'),'Бүтэн хөдөлгөөнт кино MP4 татах'))
 }
 host.append(film)
}
$('storyForm').onsubmit=run(async()=>{
 const requirements=$('requirements').value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
 if(!requirements.length||requirements.length>10)throw Error('Заавал тусгах 1–10 санаа бичнэ үү.');
 if(story&&!confirm('Өмнөх зохиол болон бүх зураг шинэ хувилбараар солигдоно. Үргэлжлүүлэх үү?'))return;
 msg('Локал AI таны санаагаар бүтэн үлгэр зохиож байна…');
 const draft=await api(storyPath('/generate'),{idea:$('idea').value,requirements,age:Number($('storyAge').value),page_count:Number($('storyLength').value),hero_id:$('hero').value,
   confirm_all_cast:$('storyCastConfirmed').checked,confirm_local_text:$('storyLocalConfirmed').checked,replace_revision:story?.revision||null});await refresh();
 await checkAndRepair(draft)
});
$('newProject').onsubmit=run(async()=>{const p=await api('',{label:$('projectName').value,local_consent:$('localConsent').checked});$('newProject').reset();projectId=p.id;await refreshList();await refresh()});
$('addFictional').onsubmit=run(async()=>{await api('/'+projectId+'/fictional-animal',{label:$('animalName').value,species:$('animalSpecies').value,appearance:$('animalAppearance').value,confirm_fictional:$('animalConfirm').checked});$('addFictional').reset();await refresh()});
$('addPerson').onsubmit=run(async()=>{await api('/'+projectId+'/people',{label:$('personName').value,role:$('role').value,authorized:$('rights').checked,single_subject:$('oneSubject').checked});$('addPerson').reset();await refresh()});
$('deleteProject').onclick=run(async()=>{if(!confirm('Бүх хувийн эх зураг, үүсгэсэн дүр, үзэгдлийг устгах уу?'))return;await api('/'+projectId+'/delete',{});projectId=null;$('project').hidden=true;await refreshList()});
$('sceneForm').onsubmit=run(async()=>{const ids=[...$('sceneCast').querySelectorAll('input:checked')].map(x=>x.value);if(!ids.length||ids.length>cap.max_scene_people)throw Error('Баталсан 1–4 дүр сонгоно уу.');if(!$('completeCast').checked)throw Error('Бүх оролцогчийг батална уу.');msg('Локал AI хамтарсан үзэгдэл боловсруулж байна…');await api('/'+projectId+'/scenes',{character_ids:ids,action:$('sceneAction').value,confirm_cast_complete:true,confirm_local_render:true});$('completeCast').checked=false;await refresh()});
(async()=>{try{cap=await api('/status');$('privacyStatus').textContent=cap.render_ready?'Хамгаалагдсан локал зураг боловсруулалт бэлэн.':cap.storage_ready?'Зураг хадгалах боломжтой. Локал Qwen + CUDA бэлэн биш тул AI үүсгэлт хаалттай.':'Хамгаалалттай локал горим идэвхгүй. Зураг оруулах боломжгүй.';$('newProject').hidden=!cap.storage_ready;for(const [key,label] of Object.entries(cap.roles)){const o=el('option',label);o.value=key;$('role').append(o)}await refreshList()}catch(e){msg('Хувийн урланд хэрэглэгчээр нэвтэрч, зөвшөөрөгдсөн локал горим ашиглана уу. '+e.message,true)}})();
})();
