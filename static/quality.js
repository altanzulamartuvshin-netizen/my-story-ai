'use strict';
const QUALITY_LABELS={face:'Нүүр',hair_context:'Үсний орчим',clothing:'Хувцас',body:'Биеийн харьцаа',people_count:'Дүрийн тоо',torn_paper:'Урагдсан цаас',adult_woman:'Насанд хүрсэн туслах дүр',adhesive_tape:'Наалддаг тууз',bird_material:'Шувууны материал',blue_wings:'Цэнхэр далавч',joint_paper_repair:'Хамтдаа цаас засах',adult_child_interaction:'Хүүхэд ба ээжийн харилцаа'};
const QUALITY_VALUES={UNKNOWN:'UNKNOWN · Тодорхойгүй',ISSUE:'Зөрүүтэй',NONISSUE:'Зөрүүгүй',CONSISTENT:'Төстэй',INCONSISTENT:'Зөрүүтэй'};
let qualityLoadVersion=0;
function qImage(key,label){const tile=node('div',undefined,'q-image'),im=node('img');im.src='/api/admin/quality/image/'+key;im.alt=label;tile.append(node('strong',label),im);return {tile,im};}
async function loadProductQuality(selected){
    const root=$('productQuality');if(me?.role!=='admin'){root.hidden=true;root.replaceChildren();return;}
    const actor=me.id,ticket=++qualityLoadVersion;root.hidden=false;const data=await api('/admin/quality');
    if(me?.role!=='admin'||me.id!==actor){root.hidden=true;root.replaceChildren();return;}if(ticket!==qualityLoadVersion)return;
    root.replaceChildren(node('h2','Номын чанарын хяналт'));
    root.append(node('p','Наран · Өмнөх бодит AI зургууд · Туршилтын лавлагаа, production approval биш. Identity UNKNOWN.','notice'));
    if(!data.imported){root.append(node('p','58 хүлээгдэж буй үнэлгээг хуудсаар бүлэглэж нээнэ. Загвар дахин ажиллуулахгүй.'),button('58 үнэлгээ импортлох',async()=>{await api('/admin/quality/import',{});await loadProductQuality();}));return;}
    root.append(node('p',`${data.case_count} бүртгэл · ${data.pending} PENDING/STALE · 20/20 · Production NOT_READY`,'q-summary'));
    if(!data.current)root.append(node('p','STALE · Эх зураг, гэрээ эсвэл receipt өөрчлөгдсөн. Хуучин үнэлгээг ашиглахгүй.','error'));
    const nav=node('label','Шалгах хуудас'),select=node('select');select.id='qualityPage';
    const fromHash=location.hash.replace('#quality-','');let key=selected||fromHash||'page07';if(!data.pages.some(p=>p.page_id===key))key='page07';
    for(const page of data.pages){const option=node('option',`${page.page_id==='cover'?'Хавтас':'Хуудас '+Number(page.page_id.slice(4))} · ${page.cases.length} үнэлгээ · ${page.review_status}`);option.value=page.page_id;select.append(option);}
    select.value=key;nav.append(select);root.append(nav);select.onchange=run(async()=>{location.hash='quality-'+select.value;await loadProductQuality(select.value);});
    const page=data.pages.find(p=>p.page_id===key),grid=node('div',undefined,'q-images');
    const master=qImage('master','Баталсан мастер'),angle=qImage('angle','Баталсан өнцөг'),art=qImage(key,'Шалгах хуудас');
    const crop=node('div',undefined,'q-image'),canvas=node('canvas');canvas.id='qualityCrop';canvas.setAttribute('aria-label','Сонгосон шалгах хэсэг');
    const cropTitle=node('strong','Шалгах хэсэг');crop.append(cropTitle,canvas);grid.append(master.tile,angle.tile,art.tile,crop);root.append(grid);
    const boxSelect=node('div',undefined,'q-regions');const regions=page.cases.filter(c=>c.box);
    const draw=region=>{if(!art.im.complete||!art.im.naturalWidth)return;const box=region?.box||[0,0,1024,1024];canvas.width=box[2]-box[0];canvas.height=box[3]-box[1];canvas.getContext('2d').drawImage(art.im,...box.slice(0,2),canvas.width,canvas.height,0,0,canvas.width,canvas.height);cropTitle.textContent=region?QUALITY_LABELS[region.feature]+' · шалгах хэсэг':'Бүтэн хуудас';canvas.dataset.region=region?.feature||'full';};
    for(const region of regions)boxSelect.append(button(QUALITY_LABELS[region.feature]||region.feature,()=>draw(region),true));
    art.im.onload=()=>draw(regions.find(r=>r.feature==='face')||regions[0]);if(art.im.complete)draw(regions[0]);root.append(boxSelect);
    if(page.expected_scene){const expectations=node('details');expectations.append(node('summary','Үзэгдлийн хүлээлт · ноорог'));
        expectations.append(node('p','Шаардлагатай: '+page.expected_scene.required_ids.map(id=>data.entity_labels[id]||id).join(', ')),node('p','Үйлдэл: '+page.expected_scene.scene.action));root.append(expectations);}
    const form=node('form',undefined,'q-form'),fields={};form.append(node('h3','Хүний ажиглалт'),node('p','AI оноо, таамгийг энэ хуудасны үнэлгээг хадгалсны дараа харуулна.','q-blind'));
    for(const item of page.cases){const label=node('label',`${QUALITY_LABELS[item.feature]||item.feature} · ${item.kind==='CHARACTER'?'дүрийн бүс':'үзэгдэл'}`),field=node('select');field.dataset.caseId=item.id;
        field.setAttribute('aria-label',`${QUALITY_LABELS[item.feature]||item.feature} · ${item.kind==='CHARACTER'?'дүрийн бүс':'үзэгдэл'}`);
        for(const value of item.allowed_labels){const option=node('option',QUALITY_VALUES[value]||value);option.value=value;field.append(option);}field.value=item.human_label;field.disabled=!page.current;fields[item.id]=field;label.append(field);form.append(label);}
    const sceneLabel=node('label','Үзэгдлийн нэмэлт ажиглалт'),scene=node('select');scene.setAttribute('aria-label','Үзэгдлийн нэмэлт ажиглалт');for(const value of ['UNKNOWN','ISSUE','NONISSUE']){const option=node('option',QUALITY_VALUES[value]);option.value=value;scene.append(option);}scene.value=page.scene_verdict;sceneLabel.append(scene);form.append(sceneLabel);
    const noteLabel=node('label','Админы дотоод тэмдэглэл'),note=node('textarea');note.rows=2;note.maxLength=400;note.value=page.note;noteLabel.append(note);form.append(noteLabel);
    const save=node('button','Хуудасны үнэлгээ хадгалах');save.type='submit';save.disabled=!page.current;form.append(save);
    form.onsubmit=run(async()=>{save.disabled=true;try{await api('/admin/quality/review',{page_id:key,binding_sha256:page.binding_sha256,version:page.version,labels:Object.fromEntries(Object.entries(fields).map(([id,field])=>[id,field.value])),scene_verdict:scene.value,note:note.value});await loadProductQuality(key);}finally{save.disabled=!page.current;}});root.append(form);
    if(page.comparison){const comparison=node('section',undefined,'q-comparison');comparison.append(node('h3','Хадгалсан хүний үнэлгээ ба AI харьцуулалт'));
        comparison.append(node('p',`Хүний баталсан зөрүү: ${page.comparison.human_confirmed_issues.length} · Үзэгдэл: ${QUALITY_VALUES[page.comparison.human_scene_verdict]} · Identity UNKNOWN`));
        const auto=node('ul');for(const check of page.comparison.automatic?.checks||[])auto.append(node('li',`${QUALITY_LABELS[check.feature]||check.feature}: ${check.status==='UNKNOWN'?'UNKNOWN':check.status==='EXPERIMENTAL_ISSUE'?'Автомат зөрүүний таамаг':'Таарсан таамаг'} · ${check.observed}`));comparison.append(auto);
        const scores=page.comparison.character?.cosine_to_approved_references;if(scores){const details=node('details');details.append(node('summary','Калибрацгүй төстэй байдлын оноо · identity баталгаа биш'));for(const [part,refs] of Object.entries(scores))details.append(node('p',`${QUALITY_LABELS[part]||part}: `+Object.entries(refs).map(([ref,score])=>`${ref} ${score.toFixed(3)}`).join(' · ')));comparison.append(details);}
        const receipts=node('details');receipts.append(node('summary','Холболт ба receipt хэш'));receipts.append(node('pre',JSON.stringify({contract_revision:data.contract_revision,binding:page.binding_sha256,review_digest:page.review_digest,receipts:page.comparison.receipt_sha256},null,2)));comparison.append(receipts);root.append(comparison);
        const models=node('fieldset'),legend=node('legend','Шалгалтын төлөвлөгөө · хадгалсан receipts ашиглана');models.append(legend);const modelFields={};
        for(const [id,title] of [['moondream2','Moondream2 · хурдан анхан шат'],['florence2','Florence-2 · шаардлагатай хэсэг'],['dinov2','DINOv2 · дүрийн бүс']]){const label=node('label',title),input=node('input');input.type='checkbox';input.checked=id==='moondream2';input.disabled=id==='moondream2';modelFields[id]=input;label.prepend(input);models.append(label);}root.append(models);
        const actions=node('div',undefined,'actions'),output=node('pre',undefined,'q-draft');
        actions.append(button('Шалгах төлөвлөгөө бэлтгэх',async()=>{const result=await api('/admin/quality/plan',{page_id:key,review_digest:page.review_digest,models:Object.keys(modelFields).filter(id=>modelFields[id].checked)});output.textContent=JSON.stringify(result,null,2);}),button('Засварын DRAFT бэлтгэх',async()=>{const result=await api('/admin/quality/draft',{page_id:key,review_digest:page.review_digest});output.textContent=JSON.stringify(result,null,2);}));root.append(actions,output);
        for(const draft of page.drafts)root.append(node('p',`${draft.kind} · ${draft.current?'DRAFT':'STALE'} · Generation зөвшөөрөлгүй`,'q-draft-status'));
    }
}
