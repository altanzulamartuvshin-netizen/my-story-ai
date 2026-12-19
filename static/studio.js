'use strict';
const $=x=>document.getElementById(x);let me=null,currentChild=null,topicData=[],sourceData=[],health=null,orderRefreshTimer=null;
const STYLES={A:'A · Тод 2D',B:'B · Зөөлөн усан будаг',C:'C · Дулаан 3D'};
function node(tag,txt,cls){let e=document.createElement(tag);if(txt!==undefined)e.textContent=txt;if(cls)e.className=cls;return e;}
function msg(s,error=false){$('message').textContent=s;$('message').className=error?'error':'';}
async function api(path,body){let opts={credentials:'same-origin'};if(body!==undefined)Object.assign(opts,{method:'POST',headers:{'Content-Type':'application/json','X-Story-Local':'1'},body:JSON.stringify(body)});let r=await fetch('/api'+path,opts);let d=await r.json();if(!r.ok)throw Error(d.error||r.status);return d;}
function run(fn){return async e=>{if(e)e.preventDefault();let b=e?.currentTarget;if(b?.tagName==='BUTTON')b.disabled=true;try{msg('');await fn();}catch(err){msg(err.message,true);}finally{if(b?.tagName==='BUTTON')b.disabled=false;}}}
function button(text,fn,secondary=false){let b=node('button',text,secondary?'secondary':'');b.type='button';b.onclick=run(fn);return b;}
function section(id,txt){let el=node('div',undefined,'tile');el.dataset.id=id;el.append(node('h3',txt));return el;}
function image(order,key,label){let d=node('div',undefined,'tile');let img=node('img');img.src=`/api/orders/${order.id}/asset/${key}`;img.alt=label;img.loading='lazy';d.append(img,node('strong',label));return d;}
function link(order,key,label,inline=false){let a=node('a',label,'download secondary');a.href=`/api/orders/${order.id}/asset/${key}`+(inline?'?inline=1':'');if(inline){a.target='_blank';a.rel='noopener';}else a.download=key==='book'?'story.pdf':key==='guide'?'parent-guide.pdf':key==='preview'?'story-preview.pdf':key==='print'?'story-print.pdf':key==='printproof'?'story-print-technical-proof.pdf':'story.html';return a;}
function characterRevisionPanel(o, action) {
    const info=o.character_revision||{}, panel=node('section',undefined,'tile');
    if(!info.available&&!info.used)return panel;
    panel.append(node('h4','Дүрийн хувилбар ба засвар'));
    if(info.available){
        panel.append(node('p','Туршилтад нэг удаа төрх засна (нийт хоёр хувилбар). Зөвхөн сонгосон төрх өөрчлөгдөнө. Хуучин зураг хадгалагдана. Fixture нь бодит AI төрх биш.','small'));
        const fields={hair_color:'Үсний өнгө',hair_style:'Үсний засалт',eye_color:'Нүдний өнгө',skin_tone:'Арьсны өнгө',face_shape:'Царай',outfit_style:'Хувцас'};
        const selects={};
        for(const [key,label] of Object.entries(fields)){
            const l=node('label',label),select=node('select'),blank=node('option','Өөрчлөхгүй');blank.value='';select.append(blank);
            for(const opt of $(key).options)if(opt.value){const choice=node('option',opt.textContent);choice.value=opt.value;select.append(choice);}
            l.append(select);panel.append(l);selects[key]=select;
        }
        panel.append(button('Засвар хүсэх',async()=>{
            const changes=Object.fromEntries(Object.entries(selects).filter(([,x])=>x.value).map(([k,x])=>[k,x.value]));
            if(!Object.keys(changes).length)throw Error('Өөрчлөх төрхөө сонгоно уу.');
            if(!confirm('Нэг засварын оролдлогыг ашиглана. Өмнөх дүр хадгалагдана.'))return;
            await action('request_character_revision',{changes,revision:o.revision,master_sha256:info.master_sha256,confirm_api_calls:o.mode!=='DEMO_FIXTURE'})();
        },true));
    }
    if(info.used){
        panel.append(node('p','Засварын оролдлого 1/1 ашигласан. Анхны дүрд буцахад дахин AI дуудлага хийхгүй.','small'));
        const alternate=info.active==='original'?'revised':'original';
        const tiles=node('div',undefined,'tiles');
        for(const key of info.archived?.[alternate]||[])tiles.append(image(o,alternate+key,(alternate==='original'?'Анхны дүр':'Зассан дүр')+' · '+(key==='master'?'мастер':'хоёр дахь өнцөг')));
        panel.append(tiles);
        if(info.can_restore)panel.append(button('Анхны дүрдээ буцах',async()=>{if(confirm('Анхны дүрээ сэргээх үү? Зассан зураг хадгалагдана.'))await action('restore_character_original',{revision:o.revision,restore:true})();},true));
    }
    return panel;
}
function characterBible(approve) {
    const form=node('form',undefined,'tile');
    form.append(node('h4','Дүрийн дэлгэрэнгүй мэдээллийг батлах'));
    const inputs={};
    for (const [key, text, length] of [
        ['hair','Үсний өнгө, урт, засалт',140],
        ['eyes','Нүдний өнгө, хэлбэр, нүдний шил',100],
        ['mark','Мэнгэ, сэвх, бусад онцлог. Байхгүй бол «байхгүй» гэж бичнэ',100],
        ['outfit','Үндсэн хувцас, гутал, дагалдах хэрэгсэл',200],
    ]) {
        const label=node('label',text), input=node('input');
        input.required=true;
        input.maxLength=length;
        label.append(input);
        form.append(label);
        inputs[key]=input;
    }
    const submit=node('button','Дүрийн мэдээллийг батлах');
    submit.type='submit';
    form.append(submit);
    form.onsubmit=run(async()=>{
        const details=Object.fromEntries(Object.entries(inputs).map(([key,input])=>[key,input.value.trim()]));
        submit.disabled=true;
        try { await approve(details); } finally { submit.disabled=false; }
    });
    return form;
}
function sceneContractEditor(order) {
    const panel=node('details',undefined,'scene-contract-editor');
    panel.append(node('summary','Үзэгдлийн гэрээ үүсгэх, засах'));
    if(me?.role!=='admin'||order.state!=='BOOK_REVIEW')return panel;
    const info=order.scene_contract;
    const context={revision:order.revision,story_sha256:order.story_sha256};
    panel.append(node('p','Ноорог нь эх, дүрийн хувилбарт холбогдоно. Батлах болон зураг үйлдвэрлэх зөвшөөрөл олгохгүй.','small'));
    panel.append(node('p',`Одоогийн эхийн SHA-256: ${order.story_sha256} · Дүрийн хувилбар: ${order.revision}`,'small'));
    if(!info){
        panel.append(button('Үзэгдлийн гэрээний ноорог үүсгэх',async()=>{
            await api(`/orders/${order.id}/action`,{action:'create_scene_contract',...context,contract_revision:0});await refresh();
        }));
    }
    const form=node('form'), label=node('label','Гэрээний JSON өгөгдөл'), input=node('textarea');
    input.setAttribute('aria-label','Гэрээний JSON өгөгдөл');input.rows=18;input.spellcheck=false;
    input.value=JSON.stringify(info?.contract||{},null,2);input.maxLength=49152;
    label.append(input);form.append(label,node('p',info?`Нооргийн хувилбар: ${info.contract_revision} · ${info.binding_status==='CURRENT'?'Одоогийн эх':'Хуучирсан: одоогийн эхийн хэш, дүрийн хувилбартай тулган шинэчилнэ үү.'}`:'Ноорог үүсгэх эсвэл бэлэн гэрээний JSON өгөгдлийг оруулна уу.','small'));
    const save=node('button','Үзэгдлийн гэрээ хадгалах');save.type='submit';form.append(save);
    form.onsubmit=run(async()=>{
        let contract;try{contract=JSON.parse(input.value);}catch{throw Error('JSON бүтцээ шалгана уу.');}
        save.disabled=true;
        try{await api(`/orders/${order.id}/action`,{action:'save_scene_contract',...context,contract_revision:info?.contract_revision||0,contract});await refresh();}
        finally{save.disabled=false;}
    });
    panel.append(form);return panel;
}
function offlineVisualPanel(order,key) {
    const panel=node('details',undefined,'offline-visual-qa'), info=order.scene_contract;
    panel.append(node('summary','Офлайн харааны QA'));
    if(me?.role!=='admin'||!info||info.binding_status!=='CURRENT'||order.state!=='BOOK_REVIEW'){
        panel.append(node('p','Одоогийн үзэгдлийн гэрээ, номын үнэлгээ шаардлагатай.','small'));return panel;
    }
    const report=order.offline_visual_qa?.[key];
    const context={revision:order.revision,story_sha256:order.story_sha256,review_digest:order.review_digest,
        contract_revision:info.contract_revision,page_id:key,qa_revision:report?.qa_revision||0};
    panel.append(node('p','Автомат утгын дүн: UNKNOWN · Тодорхойгүй. Пикселийн үзүүлэлт болон операторын ажиглалт тусдаа.','small'),
        button('Зургийг офлайн харьцуулах',async()=>{await api(`/orders/${order.id}/action`,{action:'run_offline_visual_qa',...context});await refresh();},true));
    if(!report)return panel;
    panel.append(node('p',report.current?'Одоогийн харьцуулалт':'Хуучирсан харьцуулалт · Дахин харьцуулна уу.','qa-binding'),
        node('p','Лавлагаа: '+(report.reference_status==='VERIFIED_SHA256_ONLY'?'Баталсан файлын хэш таарсан. Дүрийн ижил байдал UNKNOWN.':'UNKNOWN · Баталсан лавлагаа тодорхойгүй.'),'small'));
    const references=node('div',undefined,'qa-references');
    for(const [id,label] of [['master','Үндсэн дүрийн лавлагаа'],['angle','Хоёр дахь өнцгийн лавлагаа']])if(order.assets.includes(id))references.append(image(order,id,label));
    panel.append(references);
    const technical=report.technical;
    panel.append(node('p','Техникийн шалгалт: '+({CHECKED:'Тооцоолсон',ISSUE:'Зөрүү илэрсэн',UNKNOWN:'Тодорхойгүй'}[technical.status])));
    if(technical.width){panel.append(node('p',`${technical.width} × ${technical.height} · Хоосон зураг: ${technical.blank_image?'Тийм':'Үгүй'} · Цэнхэр пиксел: ${Math.round(technical.blue_pixel_fraction*100)}%`,'small'),node('p','Бүх зургийн харьцуулалтын зай: '+Object.entries(technical.whole_image_dhash_distance).map(([k,v])=>`${k}: ${v}`).join(', ')+' · Утгын дүгнэлт UNKNOWN.','small'));}
    if(technical.exact_reference_reuse)panel.append(node('p','Хуудасны файл лавлагааны зурагтай яг ижил байна.','small'));
    panel.append(node('p','Оператор: '+({NOT_REVIEWED:'Шалгаагүй',UNKNOWN:'Тодорхойгүй',OPERATOR_OBSERVED_ISSUE:'Зөрүү ажигласан',OPERATOR_REVIEWED:'Оператор шалгасан'}[report.operator_status]),'qa-operator-status'));
    if(!report.current)return panel;
    const form=node('form'), fields={}, note=node('textarea');note.rows=3;note.maxLength=400;note.value=report.admin_note||'';
    for(const check of report.checks){
        const wrapper=node('label',check.label), select=node('select');select.setAttribute('aria-label',check.label);
        for(const [value,label] of [['UNKNOWN','UNKNOWN · Тодорхойгүй'],['MATCH','Хүлээлттэй таарсан · оператор'],['MISMATCH','Зөрүү ажигласан · оператор']]){
            const option=node('option',label);option.value=value;select.append(option);
        }
        select.value=check.operator_observation;fields[check.check_id]=select;wrapper.append(select);form.append(wrapper);
    }
    const label=node('label','Админы дотоод тэмдэглэл');note.setAttribute('aria-label','Админы дотоод тэмдэглэл');label.append(note);form.append(label);
    const save=node('button','Харааны ажиглалт хадгалах');save.type='submit';form.append(save);
    form.onsubmit=run(async()=>{
        save.disabled=true;
        try{await api(`/orders/${order.id}/action`,{action:'save_offline_visual_review',...context,binding_sha256:report.binding_sha256,
            checks:Object.fromEntries(Object.entries(fields).map(([id,field])=>[id,field.value])),note:note.value});await refresh();}
        finally{save.disabled=false;}
    });
    panel.append(form);return panel;
}
function sceneExpectations(order, key) {
    const info=order.scene_contract, panel=node('details',undefined,'scene-expectations');
    panel.append(node('summary','Үзэгдлийн хүлээлт ба засварын ноорог'));
    if(!info){panel.append(node('p','Үзэгдлийн гэрээ хавсаргаагүй. Зургийн агуулга тодорхойгүй.','small'));return panel;}
    const contract=info.contract, page=contract.pages.find(p=>p.page_id===key);
    if(!page){panel.append(node('p','Хавтас нь 12 дотор хуудасны гэрээнд орохгүй.','small'));return panel;}
    const labels=Object.fromEntries([...contract.cast,...contract.places,...contract.objects].map(x=>[x.cast_id||x.place_id||x.object_id,x.label]));
    const names=ids=>ids.map(id=>labels[id]||id).join(', ')||'Байхгүй';
    const saved=info.reviews[key], current=info.binding_status==='CURRENT';
    const observed=saved?.current?saved.observation:'NOT_REVIEWED';
    const statuses={NOT_REVIEWED:'Шалгаагүй',UNKNOWN:'Тодорхойгүй',OPERATOR_OBSERVED_ISSUE:'Операторын ажигласан зөрүү'};
    panel.append(node('p',`Гэрээ: ${contract.status==='DRAFT'?'Ноорог':'Баталсан'} · ${current?'Одоогийн эхтэй холбогдсон':'Эх эсвэл хувилбар хуучирсан'}`,'small'),
        node('p','Хүлээлт нь зургийн пикселийг шалгасан баталгаа биш. Дүрийн 143 шалгуурын үнэлгээ заавал хийгдэнэ.','small'),
        node('p','Ажиглалт: '+statuses[observed],'scene-observation'),
        node('p','Шаардлагатай: '+names(page.required_ids)),
        node('p','Хориотой: '+names(page.forbidden_ids)),
        node('p','Үйлдэл: '+page.scene.action),
        node('p','Газар: '+names([page.scene.place_id])));
    const stateNames={folding:'Эвхэж байгаа',torn:'Урагдсан',repaired:'Нааж зассан',blue_wings:'Цэнхэр далавчны тэмдэглэгээтэй',ready:'Бэлэн',alive:'Амьд'};
    for(const id of page.scene.object_ids){const state=page.scene.state[id];panel.append(node('p',`${names([id])}: ${stateNames[state]||state}`,'small'));}
    if(saved){panel.append(node('p',`${saved.current?'Хадгалсан ноорог':'Хуучирсан ноорог'}: ${saved.reason}`,'small'),node('p','Засварын зорилт: '+names(saved.target_ids),'small'),node('p','Ноорог заавар: '+saved.preview.expected_scene.scene.action,'small'));}
    if(me?.role==='admin'&&current&&order.state==='BOOK_REVIEW'){
        const form=node('form'), observation=node('select'), reason=node('textarea'), target=node('select');
        for(const [value,label] of [['UNKNOWN','Тодорхойгүй'],['OPERATOR_OBSERVED_ISSUE','Операторын ажигласан зөрүү']]){const option=node('option',label);option.value=value;observation.append(option);}
        for(const id of [...page.required_ids,...page.forbidden_ids]){const option=node('option',labels[id]);option.value=id;target.append(option);}
        reason.maxLength=400;reason.required=true;reason.rows=3;
        if(saved?.current){observation.value=saved.observation;reason.value=saved.reason;target.value=saved.target_ids[0];}
        for(const [label,field] of [['Ажиглалтын төлөв',observation],['Засварын зорилт',target],['Ажигласан шалтгаан',reason]]){const wrapper=node('label',label);field.setAttribute('aria-label',label);wrapper.append(field);form.append(wrapper);}
        const save=node('button','Засварын ноорог хадгалах');save.type='submit';form.append(save);
        form.onsubmit=run(async()=>{
            if(!reason.value.trim())throw Error('Ажигласан шалтгаанаа оруулна уу.');
            save.disabled=true;
            try{
                await api(`/orders/${order.id}/action`,{action:'draft_scene_repair',revision:order.revision,
                    story_sha256:order.story_sha256,review_digest:order.review_digest,
                    contract_revision:info.contract_revision,page_id:key,target_ids:[target.value],
                    repair_revision:saved?.repair_revision||0,
                    reason:reason.value,observation:observation.value});
                await refresh();
            }finally{save.disabled=false;}
        });
        panel.append(form,node('p','Зөвхөн хүлээлт ба засварын тайлбар хадгална. Шинэ зураг үүсгэх зөвшөөрөл олгохгүй.','small'));
    }
    if(me?.role==='admin')panel.append(offlineVisualPanel(order,key));
    return panel;
}
function bookOverview(order) {
    const view = node('details');
    view.append(node('summary', 'Бүх зургийг зэрэгцүүлж шалгах'));
    if(me?.role==='admin')view.append(sceneContractEditor(order));
    const checks = node('ul');
    for (const check of [
        'Гол ба туслах дүрүүдийн нүүр, үс, нас, биеийн хэмжээ, хувцас, дагалдах хэрэгслийг лавлагаатай тулга. Гар, хөл, хурууг нягтал.',
        'Ижил газрын цонх, хаалга, тавилга, модны байрлалыг харьцуул. Цаг, цаг агаар, гэрлийн чиглэл, эд зүйлсийн өөрчлөлт бүр түүхтэйгээ нийцэж байгаа эсэхийг шалга.',
        'Зураг бүрийн үйлдэл, чиглэл, нүүрний хувирал, өмнөх үйл явдлын үр дагаврыг доорх эхтэй тулга. Үлгэрийн хуудас дараагийн явдлыг эрт илчлэх эсэхийг нягтал.',
        'Хэв маяг, өнгө, камерын өнцгийг харьцуул. Зурагт санаандгүй бичиг орсон эсэх болон эхийн зай хүрэлцэх эсэхийг PDF дээр шалга.',
    ]) checks.append(node('li', check));
    view.append(checks);
    const grid = node('div', undefined, 'tiles');
    const zoom = node('dialog', undefined, 'book-zoom');
    const canvas = node('div', undefined, 'book-zoom-image');
    const close = button('Хаах', () => zoom.close(), true);
    zoom.append(close, canvas);
    zoom.onclose = () => canvas.replaceChildren();
    function add(key, label, caption) {
        const available = order.assets.includes(key);
        const tile = available ? image(order, key, label) : node('div', undefined, 'tile');
        if (!available) tile.append(node('strong', label));
        tile.append(node('p', available ? caption : 'Зураг байхгүй'));
        if(key==='cover'||/^page\d{2}$/.test(key))tile.append(sceneExpectations(order,key));
        if (available) {
            tile.append(button('200% томруулж үзэх', () => {
                const zoomed = node('img');
                zoomed.alt = label;
                zoomed.onload = () => { zoomed.width = zoomed.naturalWidth * 2; };
                zoomed.src = tile.querySelector('img').src;
                canvas.replaceChildren(zoomed);
                zoom.showModal();
            }, true));
        }
        grid.append(tile);
    }
    const reference = order.assets.includes('sheet') ? 'sheet' : 'master';
    add(reference, 'Баталсан дүрийн лавлагаа', 'Номын бүх зурагтай харьцуулна.');
    add('cover', 'Хавтас', order.plan.title);
    for (const [index, page] of order.plan.pages.entries()) {
        const number = index + 1;
        add('page' + String(number).padStart(2, '0'), 'Үлгэрийн хуудас ' + number, page.text);
    }
    view.append(grid, zoom);
    return view;
}
async function loadScene3dPilot(){
    const panel=$('scene3dPilot');panel.replaceChildren();panel.hidden=!(me?.role==='admin'&&health?.scene3d_preview_enabled);
    if(panel.hidden)return;
    panel.append(node('h2','3D дүрийн үйлдлийн туршилт'),node('p','Зөвхөн зохиомол дүр. Үйлдвэрлэлд ашиглах зөвшөөрөл биш.','small'));
    try{
        const data=await api('/admin/scene3d-pilot');
        if(!data.jobs.length)panel.append(node('p','Үүсгэсэн туршилт байхгүй.','small'));
        const labels={REVIEW_REQUIRED:'Харааны үнэлгээ шаардлагатай',PASS_RESEARCH_ONLY:'Судалгааны шалгалт тэнцсэн',FAILED_QUALITY:'Чанарын шалгалт унасан',NOT_COMPLETED:'Дуусаагүй',INVALID_PREVIEW:'Баталгаажсан үр дүн байхгүй'};
        for(const job of data.jobs){
            if(!/^[a-f0-9]{32}$/.test(job.job_id))continue;
            const tile=node('div',undefined,'tile');tile.append(node('p',(labels[job.state]||'Тодорхойгүй')+' · '+job.frames+' кадр'));
            if(job.frames>0){const a=node('a','3D бичлэг, кадр үзэх','download secondary');a.href='/api/admin/scene3d-pilot/'+job.job_id+'/preview';tile.append(a);}
            panel.append(tile);
        }
    }catch(e){panel.append(node('p','Туршилтын үр дүнг уншиж чадсангүй.','small'));}
}
async function enter(){try{me=await api('/me');}catch{me=null;}$('auth').hidden=!!me;$('workspace').hidden=!me;$('logout').hidden=!me;$('productQuality').hidden=me?.role!=='admin';$('scene3dPilot').hidden=true;$('scene3dPilot').replaceChildren();if(me?.role!=='admin')$('productQuality').replaceChildren();if(me){$('welcome').textContent=me.role==='admin'?'Админ · Туршилтын зөвшөөрөл':'Миний урлан · '+me.username;$('customer').hidden=me.role!=='customer';$('orderHeading').textContent=me.role==='admin'?'Захиалгын хяналт':'03 · Миний захиалга, номын сан';health=await api('/health');$('photoType').querySelector('[value=real]').disabled=!health.real_photo_storage_ready||!!health.description_only;$('profileMode').querySelector('[value=photo]').disabled=!!health.description_only;if(health.description_only){$('photoType').value='synthetic';$('profileMode').value='description';}$('photoStatus').textContent=health.real_photo_storage_ready?'Хамгаалсан локал хадгалалтын операторын тохиргоо батлагдсан.':'Бодит хүүхдийн мэдээлэл хадгалах горим идэвхгүй. Операторын хамгаалсан хадгалалтын баталгаа шаардлагатай.';$('modeSelect').querySelector('[value=FREE_CF_BOOK]').disabled=!health.live_ready;$('providerStatus').textContent=health.live_ready?'Free горим тохируулсан. Бодит account quota ба нөхцөлийг оператор шалгасан байх ёстой.':'Бодит AI BLOCKED · Cloudflare Free эрх болон 15+ image attempt шаардлагатай.';await refresh();if(me.role==='admin'){await loadProductQuality();await loadScene3dPilot();}}}
$('authForm').onsubmit=run(async()=>{await api('/login',{username:$('username').value,password:$('password').value});$('password').value='';await enter();});
$('signup').onclick=run(async()=>{await api('/signup',{username:$('username').value,password:$('password').value});await api('/login',{username:$('username').value,password:$('password').value});$('password').value='';await enter();});
$('logout').onclick=run(async()=>{await api('/logout',{});currentChild=null;clearTimeout(orderRefreshTimer);$('ideaPanel').hidden=true;$('photoList').replaceChildren();$('photoFiles').value='';$('ideas').replaceChildren();$('children').replaceChildren();$('orders').replaceChildren();$('childForm').reset();await enter();});
$('refresh').onclick=run(refresh);
function updateCastIntake(){let kind=$('companionKind').value;$('companionRole').disabled=$('companionName').disabled=!kind;$('companionLook').disabled=kind!=='personalized';if($('companionLook').disabled)$('companionLook').value='';}
$('companionKind').onchange=updateCastIntake;updateCastIntake();
$('childForm').onsubmit=run(async()=>{let m=Number($('ageMonths').value);let q={age_months:m,profile_mode:$('profileMode').value,guardian:$('consent').checked,local_processing_consent:$('localConsent').checked,interest:$('profileInterest').value,language:$('language').value,pages:Number($('pageCount').value)};for(let k of ['toy','animal','color','clothing','goal','daily_context','practice','setting','interests','appearance'])q[k]=$(k).value.trim();if(q.profile_mode==='description')for(let k of ['gender','hair_color','hair_style','eye_color','skin_tone','face_shape','outfit_style'])q[k]=$(k).value;if($('companionKind').value)q.companion={kind:$('companionKind').value,role:$('companionRole').value,nickname:$('companionName').value.trim(),look:$('companionKind').value==='personalized'?$('companionLook').value:''};let c=await api('/children',{nickname:$('nickname').value,age:Math.floor(m/12),consent:$('consent').checked,fictional:$('photoType').value==='synthetic',questionnaire:q});$('childForm').reset();updateCastIntake();await refresh();await selectChild(c);});
async function freshChild(id){return (await api('/children')).find(c=>c.id===id);}
function configureModes(c){let photo=c.questionnaire?.profile_mode==='photo',real=c.questionnaire?.fictional===false;let allowed={DEMO_FIXTURE:!photo&&!real,FREE_CF_BOOK:health.live_ready&&!health.cloud_image_only_pilot&&!real&&c.questionnaire?.answers?.pages!==13,LOCAL_QWEN:!real&&health.local_qwen_ready,LOCAL_FLUX:!real&&health.local_flux_ready&&(!health.local_comfy_requested||(!photo&&c.questionnaire?.fictional===true&&c.questionnaire?.answers?.pages===13&&!!c.questionnaire?.answers?.hair_color))};if(health.description_only&&(photo||real))for(let k of Object.keys(allowed))allowed[k]=false;let cast=c.questionnaire?.answers?.companion;if(cast)for(let k of Object.keys(allowed))allowed[k]=k==='DEMO_FIXTURE'&&!photo&&!real&&c.questionnaire?.answers?.pages===13&&cast.kind==='general';for(let opt of $('modeSelect').options)opt.disabled=!allowed[opt.value];if(!allowed[$('modeSelect').value])$('modeSelect').value=Object.keys(allowed).find(k=>allowed[k])||'';$('providerStatus').textContent=Object.values(allowed).some(Boolean)?'Сонгосон горимын эрх, лимитийг оператор шалгана. Fixture/ template нь AI биш.':'Бодит зураг үйлдвэрлэх provider BLOCKED. Мэдээлэл, лавлагаа, судалгааны санааг хадгалж болно.';if(real)$('providerStatus').textContent='Бодит зурагтай олон дүрийг Бодит зурагтай дүрүүд урлангаар бүртгэнэ. Хуучин номын урсгал хаалттай.';if(cast)$('providerStatus').textContent=cast.kind==='general'?'Нэг ерөнхий нэмэлт дүр · 11-р өгүүлэмж · зөвхөн fixture.':'Хувьчилсан нэмэлт дүр бүртгэгдсэн. Үйлдвэрлэл BLOCKED.';}
function renderPhotos(c){$('photoPanel').hidden=c.questionnaire?.profile_mode!=='photo'||!!health.description_only;let panel=$('photoList');panel.replaceChildren();if($('photoPanel').hidden)return;for(let r of c.photos){let tile=node('div',undefined,'tile'),im=node('img');im.src=`/api/children/${c.id}/photos/${r.id}`;im.alt='Хувийн лавлагаа';tile.append(im,node('p',`${r.quality.width}×${r.quality.height} · metadata арилгасан · харааны баталгаа шаардлагатай`,'small'),button('Эх зураг устгах',async()=>{await api(`/children/${c.id}/photos/${r.id}/delete`,{});await selectChild(await freshChild(c.id));},true));panel.append(tile);}}
$('uploadPhotos').onclick=run(async()=>{let c=currentChild;if(!c||!$('singleChild').checked)throw Error('Нэг хүүхэд, зөвшөөрөл, харагдацыг батална уу.');let fs=Array.from($('photoFiles').files);if(!fs.length||fs.length+c.photos.length>3)throw Error('1–3 зураг сонгоно.');try{for(let f of fs){if(f.size>5*1024*1024)throw Error('5 MiB-аас бага зураг оруулна.');let r=await fetch(`/api/children/${c.id}/photos`,{method:'POST',credentials:'same-origin',headers:{'X-Story-Local':'1','X-Photo-Single-Child':'1','Content-Type':f.type},body:f});let d=await r.json();if(!r.ok)throw Error(d.error);}}finally{$('photoFiles').value='';$('singleChild').checked=false;await selectChild(await freshChild(c.id));}});
function showEvidence(){let t=topicData.find(x=>x.topic_id===$('topicSelect').value);let el=$('topicEvidence');el.replaceChildren();if(!t)return;el.append(node('strong',t.objective),node('p',t.story_rule),node('p',t.visual_rule),node('p',t.limitations,'small'));for(let id of t.source_ids){let s=sourceData.find(x=>x.source_id===id);if(s){let a=node('a',s.title);a.href=s.url;a.target='_blank';a.rel='noreferrer noopener';let p=node('p');p.append(a);el.append(p);}}}
async function selectChild(c){currentChild=c;$('ideaPanel').hidden=false;renderPhotos(c);configureModes(c);let el=$('ideas');el.replaceChildren();let r=await api('/topics?age='+c.age);topicData=r.topics;sourceData=r.sources;$('topicSelect').replaceChildren();for(let t of topicData){let opt=node('option',t.name);opt.value=t.topic_id;$('topicSelect').append(opt);}let rec=c.recommendation;if(rec?.recommended_topic_id)$('topicSelect').value=rec.recommended_topic_id;else if(topicData.length){let opt=node('option','Хөгжлийн сэдэв сонгоно уу');opt.value='';$('topicSelect').prepend(opt);$('topicSelect').value='';}$('recommendation').textContent=rec?.recommended_topic_id?'Асуулгын зорилгод тохирох эхний сэдэв. Мэргэжлийн хяналт хүлээгдэж буй.':rec?.question||'';$('generateIdeas').disabled=!topicData.length;if(c.questionnaire?.answers?.interest)$('interestSelect').value=c.questionnaire.answers.interest;if(!topicData.length){$('topicEvidence').replaceChildren();el.append(node('p','Энэ насанд баталгаажуулах эхний сэдэв хүрэлцэхгүй. Зөвлөгөө зохиохгүй.'));return;}showEvidence();}
$('topicSelect').onchange=()=>{showEvidence();$('ideas').replaceChildren();};$('modeSelect').onchange=()=>{$('ideas').replaceChildren();};$('interestSelect').onchange=()=>{$('ideas').replaceChildren();};$('generateIdeas').onclick=run(generateIdeas);
async function generateIdeas(){let c=currentChild;if(!c||!topicData.length)return;let el=$('ideas');el.replaceChildren();let topic=$('topicSelect').value,mode=$('modeSelect').value,interest=$('interestSelect').value;if(!topic)throw Error('Хөгжлийн нэг сэдэв сонгоно уу.');let live=mode==='FREE_CF_BOOK',local=mode==='LOCAL_FLUX'&&health.local_comfy_requested,draft=live||local;if(draft&&!$('liveConsent').checked)throw Error('Насанд хүрсэн операторын зөвшөөрөл шаардлагатай.');let result=await api(`/children/${c.id}/${local?'local-ideas':live?'live-ideas':'ideas'}`,{topic_id:topic,interest,external_consent:live,confirm_api_calls:draft});let ideas=draft?result.ideas:result;for(let idea of ideas){let d=section(idea.id,idea.title);d.append(node('p',idea.summary),node('p',idea.objective,'small'),node('p',local?'Локал AI ноорог · хүний хяналт хүлээж буй':live?'AI draft · хүний хяналт хүлээж буй':'Template · AI биш','small'),button('Энэ санааг сонгох',async()=>{if(!mode)throw Error('Зураг үүсгэгчийн эрх BLOCKED.');if(c.questionnaire?.profile_mode==='photo'&&!c.photos.length)throw Error('Эхлээд 1–3 лавлагаа зураг оруулна уу.');let ai=mode!=='DEMO_FIXTURE';if(ai&&(!$('liveConsent').checked||!confirm('Сонгосон AI горимоор preview үйлдвэрлэхийг зөвшөөрөх үү?')))return;let idem=crypto.randomUUID().replaceAll('-','');let o=await api('/orders',{child_id:c.id,topic_id:topic,idea:idea.id,interest,mode,idempotency:idem,draft_id:draft?result.draft_id:null,external_consent:live,confirm_api_calls:ai});if(o.state==='PHOTO_UPLOADED')await api(`/orders/${o.id}/job`,{action:'styles',confirm_api_calls:ai});msg(ai?'AI preview ажил бүртгэгдлээ.':'Техникийн fixture ажил бүртгэгдлээ.');await refresh();}));el.append(d);}}
async function refresh(){if(!me)return;if(me.role==='customer'){let children=await api('/children');let el=$('children');el.replaceChildren();for(let c of children){let r=node('div',undefined,'childrow');r.append(node('strong',`${c.nickname} · ${c.questionnaire?.age_months??c.age*12} сар · ${c.questionnaire?.profile_mode==='photo'?'зурагтай':'зохиомол суурь дүр'}`),button('Санаа харах',()=>selectChild(c)),button('Устгах',async()=>{await api(`/children/${c.id}/delete`,{});if(currentChild?.id===c.id){currentChild=null;clearTimeout(orderRefreshTimer);$('ideaPanel').hidden=true;}await refresh();},true));el.append(r);}}
let os=await api('/orders');let el=$('orders');el.replaceChildren();if(!os.length)el.append(node('p','Захиалга байхгүй.'));for(let o of os)el.append(renderOrder(o));
clearTimeout(orderRefreshTimer);
if (me.role==='customer' && os.some(o=>['QUEUED','RUNNING'].includes(o.job?.state))) {
    orderRefreshTimer=setTimeout(()=>refresh().catch(e=>msg(e.message,true)),2000);
}}
const CAN_BUILD=['PILOT_AUTHORIZED','SANDBOX_PAID','PAID'];
const PAY_MN={UNPAID:'Төлбөр хүлээгдэж байна',OPEN:'Нэхэмжлэх нээлттэй',PAID:'Банк баталгаажсан',SANDBOX_PAID:'Sandbox баталгаажсан',PILOT_AUTHORIZED:'Туршилтын зөвшөөрөл, мөнгө аваагүй',REFUNDED:'Буцаалт бүртгэгдсэн',REFUND_REQUESTED:'Буцаалт хүсэгдсэн'};
// Voice contracts are deliberately not inferred from dialogue punctuation.
// This editor saves assignments only; the private operator audition is a
// separate, explicitly approved workflow, never a customer-side API spend.
const VOICE_ROLES={narrator:'Өгүүлэгч',girl:'Охин',boy:'Хүү',mother:'Ээж',father:'Аав',
    grandmother:'Эмээ',grandfather:'Өвөө',rabbit:'Туулай · үеийн хөгжилтэй найз',animal:'Амьтан',friend:'Найз',
    older_brother:'Ах',older_sister:'Эгч',younger_sibling:'Дүү'};
function voiceContractPanel(o,action){
    const info=o.story_voice||{}, panel=node('details',undefined,'tile');
    panel.append(node('summary','Дуут ном ба кино · зохиол, дүрийн хоолой'));
    const status={NOT_CONFIGURED:'Оноогоогүй',STALE:'Зохиол өөрчлөгдсөн. Дахин оноож батална уу.',
        AWAITING_APPROVAL:'Оноолт хадгалсан. Батлах шаардлагатай.',
        APPROVED_FOR_PRIVATE_AUDITION:'Баталсан. Дүр бүрийн дууг тусад нь сонсож шалгана.'};
    panel.append(node('p',status[info.status]||'Оноогоогүй','small'));
    panel.append(node('p','Өгүүлбэр бүрийн дүрийг заавал сонгоно. Хоолойг автоматаар орлуулахгүй. Дүрийн нас, зан төрхөд тохирсон эсэхийг дууны дээжийг сонсож батална. Эхийн үсэг, зай, тэмдэгтийг өөрчилж болохгүй. Энэ хэсэг API дуудлага хийхгүй.','small'));
    const source=[o.plan.title,...o.plan.pages.map(p=>p.text)], pages=[], castInputs={};
    for(const [i,text] of source.entries()){
        const field=node('fieldset'), legend=node('legend',i===0?'Хавтас':'Хуудас '+i), rows=[];
        field.append(legend,node('p',text,'small'));
        const add=(role='',part='')=>{
            const line=node('div',undefined,'actions'), select=node('select'), blank=node('option','Дүр сонгох');
            blank.value='';select.append(blank);
            for(const [value,name] of Object.entries(VOICE_ROLES)){const option=node('option',name);option.value=value;select.append(option);}
            // Preserve existing custom roles admitted by the server.
            if(role&&!VOICE_ROLES[role]){const option=node('option',role);option.value=role;select.append(option);}
            select.value=role;select.setAttribute('aria-label','Унших дүр');
            const area=node('textarea');area.value=part;area.rows=2;area.setAttribute('aria-label','Эхийн яг хэсэг');
            const row={select,area,line};
            line.append(select,area,button('Хэсэг устгах',async()=>{const at=rows.indexOf(row);if(at>=0)rows.splice(at,1);line.remove();},true));
            rows.push(row);field.insertBefore(line,addButton);
        };
        const addButton=button('Хэсэг нэмэх',async()=>add(),true);field.append(addButton);
        const saved=info.contract?.pages?.[i];
        if(saved?.text===text)for(const l of saved.lines)add(l.role,l.text);
        else if(i===0)add('narrator',text);
        else {
            // Only a length split, never an inferred speaker. Retain all whitespace.
            let left=text;
            while(left.length>130){let cut=left.lastIndexOf(' ',120)+1;if(cut<=0)cut=120;add('',left.slice(0,cut));left=left.slice(cut);}
            if(left)add('',left);
        }
        panel.append(field);pages.push(rows);
    }
    const castPanel=node('div',undefined,'tile');castPanel.append(node('h4','ElevenLabs-ийн хоолойн ID'));
    const addedRoles={...VOICE_ROLES};
    for(const role of Object.keys(info.contract?.cast||{}))if(!addedRoles[role])addedRoles[role]=role;
    for(const [role,name] of Object.entries(addedRoles)){
        const row=node('div',undefined,'actions'), label=node('label',name+' · ID'), id=node('input'), voiceLabel=node('input'), effect=node('select');
        id.maxLength=20;id.placeholder='Баталгаажсан 20 тэмдэгттэй ID';id.value=info.contract?.cast?.[role]?.voice_id||'';
        voiceLabel.maxLength=128;voiceLabel.placeholder='Үйлчилгээний хоолойн нэр';voiceLabel.value=info.contract?.cast?.[role]?.label||'';
        const natural=node('option','Байгалийн өнгө');natural.value='';effect.append(natural);
        if(role!=='narrator'){const young=node('option','Хүүхэлдэйн цовоо өнгө (дуу боловсруулалт)');young.value='cartoon_young_v1';effect.append(young);}
        effect.value=info.contract?.voice_effects?.[role]||'';effect.setAttribute('aria-label',name+' · Дууны өнгө');
        label.append(id);row.append(label,voiceLabel,effect);castPanel.append(row);castInputs[role]={id,voiceLabel,effect};
    }
    panel.append(castPanel);
    const pronunciationPanel=node('fieldset'), pronunciationRows=[];
    pronunciationPanel.append(node('legend','Нэр, үгийн зөв дуудлага'),node('p','Номын эх өөрчлөгдөхгүй. Зөвхөн дуу оруулахад яг тохирох үгсийг таны заасан дуудлагаар уншина.','small'));
    const addPronunciation=(source='',spoken='')=>{
        const row=node('div',undefined,'actions'), a=node('input'), b=node('input');
        a.placeholder='Зохиолын яг үг';b.placeholder='Унших дуудлага';a.maxLength=b.maxLength=50;
        a.setAttribute('aria-label','Зохиолын яг үг');b.setAttribute('aria-label','Унших дуудлага');a.value=source;b.value=spoken;
        const record={a,b};pronunciationRows.push(record);
        row.append(a,b,button('Устгах',async()=>{const i=pronunciationRows.indexOf(record);if(i>=0)pronunciationRows.splice(i,1);row.remove();},true));
        pronunciationPanel.insertBefore(row,addPronunciationButton);
    };
    const addPronunciationButton=button('Дуудлага нэмэх',async()=>addPronunciation(),true);
    pronunciationPanel.append(addPronunciationButton);
    for(const rule of info.contract?.pronunciations||[])addPronunciation(rule.source,rule.spoken);
    panel.append(pronunciationPanel);
    if(info.contract?.pronunciations?.length){
        const preview=node('details');preview.append(node('summary','Хадгалсан унших текстийг шалгах'));
        for(const p of info.contract.pages)for(const l of p.lines)if(l.spoken!==l.text.trim())preview.append(node('p',`${l.text.trim()} → ${l.spoken}`,'small'));
        panel.append(preview);
    }
    const collect=()=>{
        const assignments=pages.map((rows,i)=>{
            const lines=rows.map(r=>({role:r.select.value,text:r.area.value}));
            if(!lines.length||lines.some(l=>!l.role||!l.text.trim())||lines.map(l=>l.text).join('')!==source[i])
                throw Error('Хуудас '+i+': бүх үгийг яг эхийн дарааллаар, тодорхой дүрээр онооно.');
            return lines;
        });
        const cast={},voice_effects={};for(const l of assignments.flat()){
            const v=castInputs[l.role]; if(!v||! /^[A-Za-z0-9]{20}$/.test(v.id.value)||!v.voiceLabel.value.trim())
                throw Error('Дүрийн баталгаажсан хоолойн ID болон нэр хэрэгтэй: '+l.role);
            cast[l.role]={voice_id:v.id.value,label:v.voiceLabel.value};
            if(v.effect.value)voice_effects[l.role]=v.effect.value;
        }
        const pronunciations=pronunciationRows.map(r=>({source:r.a.value.trim(),spoken:r.b.value.trim()}));
        if(pronunciations.some(r=>!r.source||!r.spoken))throw Error('Эхийн үг болон дуудлагыг хоёуланг нь оруулна уу.');
        return {assignments,cast,pronunciations,voice_effects};
    };
    panel.append(button('Эх ба дүрийн оноолтыг хадгалах',async()=>{
        const selection=collect();
        await action('stage_voice_contract',{story_sha256:o.story_sha256,...selection})();
    },true));
    if(info.contract){
        panel.append(button('Одоогийн оноолтыг батлах',async()=>{
            const selection=collect(), savedAssignments=info.contract.pages.map(p=>p.lines.map(l=>({role:l.role,text:l.text})));
            const roles=Object.keys(info.contract.cast);
            const priorEffects=info.contract.voice_effects||{};
            if(JSON.stringify(selection.assignments)!==JSON.stringify(savedAssignments)||JSON.stringify(selection.pronunciations)!==JSON.stringify(info.contract.pronunciations||[])||Object.keys(selection.voice_effects).length!==Object.keys(priorEffects).length||Object.keys(selection.voice_effects).some(k=>selection.voice_effects[k]!==priorEffects[k])||roles.length!==Object.keys(selection.cast).length
                ||roles.some(k=>!selection.cast[k]||selection.cast[k].voice_id!==info.contract.cast[k].voice_id||selection.cast[k].label!==info.contract.cast[k].label))
                throw Error('Эхлээд өөрчлөлтөө хадгална уу.');
            if(!confirm('Одоогийн зохиолын өгүүлбэр бүрийн дүр, хоолой, унших дуудлагыг баталж байна уу?'))return;
            if(!confirm('Зөвхөн баталсан үлгэрийн текстийг ElevenLabs-д уншуулахыг зөвшөөрөх үү? Зураг дамжуулахгүй.'))return;
            await action('approve_voice_contract',{binding_sha256:info.contract.binding_sha256,confirm_cast:true,confirm_elevenlabs_text_only:true})();
        }));
        if(info.status==='APPROVED_FOR_PRIVATE_AUDITION')panel.append(button('Баталсан хувилбарыг татах',async()=>{
            const payload={contract:info.contract,approved_binding:info.approved_binding,consent_binding:info.provider_text_consent_binding};
            const url=URL.createObjectURL(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}));
            const a=node('a');a.href=url;a.download='approved-story-voice.json';panel.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
        },true));
    }
    return panel;
}
function renderOrder(o){let d=node('article',undefined,'order');d.id='order-'+o.id;d.dataset.order=o.id;d.append(node('h3',o.title),node('span',o.state,'state'),node('p',`${o.mode==='DEMO_FIXTURE'?'AI БИШ · Зохиомол fixture':o.mode} · ${o.price_mnt}₮ · ${PAY_MN[o.payment_state]||o.payment_state} · ${o.review_state}`,'small'));
if(o.companion)d.append(node('p','Ерөнхий нэмэлт дүр · 11-р өгүүлэмж · AI биш fixture','small'));
if(o.budget)d.append(node('p','Туршилтын үнэ; арилжааны үнэ баталгаажаагүй. Зураг үүсгэлтийн үндсэн ажил: '+o.budget.nominal_image_tasks+' · боломжит дүр засварын нэмэлт ажил: '+o.budget.character_revision_extra_tasks+' · бүртгэсэн AI зураг оролдлого: '+o.budget.image_attempts_reserved+'. Нэмэлт дүр, засварын үнэ тогтоогоогүй.','small'));
const pageCount=o.plan.pages.length;
const extended=pageCount===12;
let busy=o.job&&['QUEUED','RUNNING'].includes(o.job.state);
if (busy&&['build','preview_book'].includes(o.job.action)) {
    const max=o.job.action==='preview_book'?2:pageCount;
    const done=o.assets.filter(key=>/^page[0-9]{2}$/.test(key)).length;
    const status=node('p',done<max?`Хуудас ${done+1}/${max} үүсэж байна`:'PDF бэлтгэж байна');
    status.setAttribute('role','status');
    d.append(status);
}if(o.job)d.append(node('p',`Job: ${o.job.action} · ${o.job.state} · ${o.job.error||''} · Бодит бүртгэсэн алхам ${o.progress}`,'small'));
let acts=node('div',undefined,'actions');let live=o.mode!=='DEMO_FIXTURE';let job=(a)=>async()=>{if(live&&!confirm('Зөвхөн баталгаажсан үнэгүй API-ийн дуудлага хийхийг зөвшөөрөх үү?'))return;await api(`/orders/${o.id}/job`,{action:a,confirm_api_calls:live});await refresh();};let action=(a,extra={})=>async()=>{await api(`/orders/${o.id}/action`,{action:a,...extra});await refresh();};
if(me.role==='customer'&&!busy){if(o.character_revision?.available||o.character_revision?.used)d.append(characterRevisionPanel(o,action));if(['PHOTO_UPLOADED','PREVIEW_FAILED'].includes(o.state)&&o.preview_phase!=='select')acts.append(button('3 загвар үүсгэх',job('styles')));if(['PREVIEW_FAILED','CHARACTER_REVISION_PENDING'].includes(o.state)&&o.preview_phase==='select')acts.append(button(o.character_revision?.used?'Зассан дүр үүсгэх':'Сонгосон загварыг үргэлжлүүлэх',job('style:'+o.style)));if(o.state==='STYLE_PREVIEW'){const needsBible=extended&&o.strict_character&&!o.character_bible_ready;if(needsBible)d.append(characterBible(details=>action('approve_character_bible',{details})()));let livePreview=live;d.append(node('p',livePreview?'Гурван загвар нэг үйл явдал. Сонголт Style Lock.':'Энэ захиалгын fixture зураг, таны хүүхдийн preview биш. Style Lock хадгална.','small'));let tiles=node('div',undefined,'tiles');for(let [s,name] of Object.entries(STYLES)){let t=node('div',undefined,'tile');let img=node('img');img.src=`/api/orders/${o.id}/asset/style${s}`;img.alt=livePreview?name+' · AI ноорог':name+' · загварын чиглэл · preview биш';t.append(img,node('strong',name),node('p',livePreview?'Ижил дүр, үс, хувцас, тоглоом, үйл явдал.':'Энэ зургийг хэрэглэгчийн preview гэж үзэхгүй.'));const choose=button('Сонгох '+s,job('style:'+s));choose.disabled=needsBible;t.append(choose);tiles.append(t);}d.append(tiles);}
if(o.angle_repair?.available)acts.append(button('Зөвхөн лавлах өнцөг засах',async()=>{if(!confirm('Мастер дүрийг өөрчлөхгүйгээр зөвхөн өнцгийг нэг удаа үүсгэнэ. Өмнөх зураг хадгалагдана.'))return;await api(`/orders/${o.id}/job`,{action:'repair_angle',confirm_api_calls:live,revision:o.revision,master_sha256:o.angle_repair.master_sha256,angle_sha256:o.angle_repair.angle_sha256});await refresh();},true));
if(o.state==='PREVIEW_READY')acts.append(button('Мастер дүр ба загварыг батлах',async()=>{let extra={approve:true,revision:o.revision};if(o.character_revision?.used)Object.assign(extra,{character_choice:o.character_revision.active,master_sha256:o.character_revision.master_sha256,angle_sha256:o.character_revision.angle_sha256});if(o.strict_character){if(!confirm(extended?'Бүтэн бие, баяртай, гайхсан, гунигтай дөрвөн дүрслэлийг эх зураг болон баталсан дүрийн мэдээлэлтэй тулгасан уу?':'Урд, 45°, хажуу, бүтэн бие, нүүрний хувирал бүхий master sheet-ийг эх зурагтай харьцуулан үзэж баталсан уу?'))return;extra.sheet_review=true;}if(live){if(!confirm(extended?'Эх лавлагаа, дүрийн ижил төрх, хүүхдэд тохирох дүрслэлийг шалгасан уу?':'Эх лавлагаа, ижил дүр, хүүхдийн аюулгүй байдал, жишээ хуудасны нийцлийг бүгдийг бодитоор шалгаж баталсан уу?'))return;extra.preview_review={source_match:true,same_character:true,safe:true,story_sample:!extended};}await action('approve',extra)();}));if (extended&&o.state==='APPROVED'&&!o.story_ready) {
    const story=node('section',undefined,'tile');
    story.append(node('h4','Үлгэрийн эхийг батлах'));
    story.append(node('p','Зөвхөн өгүүлбэрийн найруулгыг засна. Үйл явдал болон зурагны тайлбарыг өөрчлөхгүй. Өмнөх эх хадгалагдана.','small'));
    const editors=[];
    for (const [i,page] of o.plan.pages.entries()){
        const label=node('label','Хуудас '+(i+1)), input=node('textarea');input.value=page.text;input.maxLength=190;input.rows=2;label.append(input);story.append(label);editors.push(input);
    }
    story.append(button('Найруулга хадгалах',async()=>{await action('edit_story_text',{story_sha256:o.story_sha256,texts:editors.map(x=>x.value)})();},true),
      button('Үлгэрийн эхийг батлах',async()=>{if(editors.some((x,i)=>x.value!==o.plan.pages[i].text))throw Error('Эхлээд засвараа хадгална уу.');await action('approve_story',{story_sha256:o.story_sha256})();}));
    d.append(story);
}
if (o.story_ready&&o.story_voice&&o.state!=='DELETED'){
    if(o.story_voice.status==='MANUSCRIPT_APPROVAL_REQUIRED'){
        if(o.state==='APPROVED')acts.append(button('Дуут номын эхийг батлах',async()=>{await action('approve_story',{story_sha256:o.story_sha256})();},true));
    }else d.append(voiceContractPanel(o,action));
}
if (extended&&o.story_ready&&!o.book_preview_ready&&['APPROVED','BUILD_FAILED'].includes(o.state)&&o.payment_state!=='REFUNDED') {
    acts.append(button('3 хуудаст урьдчилсан ном үүсгэх',job('preview_book')));
}
if (extended&&o.state==='BOOK_PREVIEW_READY') {
    const preview=node('section',undefined,'tile');
    preview.append(node('h4','Урьдчилсан ном'));
    const pages=node('div',undefined,'tiles');
    for(const [key,label] of [['cover','Хавтас'],['page01','1-р өгүүлэмж'],['page02','2-р өгүүлэмж']]){
        if(o.assets.includes(key))pages.append(image(o,key,label));
    }
    preview.append(pages);
    if(o.preview_cover_repair_available&&!busy)preview.append(button('Зөвхөн хавтас засах',job('repair_preview_cover'),true));
    const approval={preview_sha256:o.preview_sha256};
    if(o.mode==='FREE_CF_BOOK'){
        const check=node('input');check.type='checkbox';
        const label=node('label','Нүүр, үс, хувцас, нас, биеийн харьцаа, анатоми, сэтгэл хөдлөл, зургийн хэв маяг болон зохиолтой нийцлийг гурван зурагт тулгаж шалгасан.');
        label.prepend(check);preview.append(label);
        acts.append(link(o,'preview','Урьдчилсан PDF татах'),button('Урьдчилсан номыг батлах',async()=>{
            if(!check.checked)throw Error('Гурван зургийг шалгаж батална уу.');
            await action('approve_book_preview',{...approval,visual_review:true})();
        }));
    }else acts.append(link(o,'preview','Урьдчилсан PDF татах'),button('Урьдчилсан номыг батлах',action('approve_book_preview',approval)));
    d.append(preview);
}
if(['APPROVED','BUILD_FAILED'].includes(o.state)&&CAN_BUILD.includes(o.payment_state)&&(!extended||o.book_preview_ready))acts.append(button(extended?'12 хуудас, хавтастай ном бүтээх':'10 хуудаст ном бүтээх',job('build')));if(o.state==='APPROVED'&&!CAN_BUILD.includes(o.payment_state))d.append(node('p','Төлбөр баталгаажаагүй тул ном үүсэхгүй. Админ банк эсвэл sandbox-ыг батална, эсвэл туршилтын зөвшөөрөл өгнө. Та өөрөө төлбөрийг PAID болгохгүй.'));if(!['PAID','SANDBOX_PAID','PILOT_AUTHORIZED','REFUNDED'].includes(o.payment_state)){acts.append(button('Sandbox нэхэмжлэх',async()=>{await api(`/orders/${o.id}/invoice`,{provider:'SANDBOX'});await refresh();},true),button('Банкны нэхэмжлэх',async()=>{let inv=await api(`/orders/${o.id}/invoice`,{provider:'BANK_TRANSFER'});msg(inv.instructions?`Лавлагаа ${inv.reference}. ${inv.instructions}`:`Нэхэмжлэх ${inv.state}`);await refresh();},true));}if(['PAID','SANDBOX_PAID'].includes(o.payment_state))acts.append(button('Буцаалт хүсэх',async()=>{let reason=prompt('Буцаалтын шалтгаан (3–300 тэмдэгт)');if(!reason)return;let invs=await api('/orders/'+o.id+'/invoice');let live=invs.find(x=>x.state===o.payment_state);if(!live)throw Error('Нэхэмжлэх олдсонгүй');await api('/invoices/'+live.id+'/refund',{reason});await refresh();},true));if(o.state==='READY'&&['PAID','SANDBOX_PAID','PILOT_AUTHORIZED','REFUND_REQUESTED'].includes(o.payment_state)){acts.append(link(o,'flipbook','Номоо унших',true),link(o,'book','PDF татах'));if(['PAID','SANDBOX_PAID','PILOT_AUTHORIZED','REFUND_REQUESTED'].includes(o.payment_state)&&o.print_preflight?.preflight_pass===true&&o.print_preflight?.dpi_ok===true)acts.append(link(o,'printproof','Хэвлэх PDF татах'));else{const disabled=button('Хэвлэх PDF татах',()=>{},true);disabled.disabled=true;acts.append(disabled);}acts.append(link(o,'guide','Эцэг эхийн гарын авлага PDF'));d.append(node('p','Хэвлэлийн газрын баталгаа биш. Хэвлэхээс өмнө хэмжээ, өнгө, ICC болон bleed-ийг тохирно. Ном 30, захиалгын завсрын материал 7 хоног хадгалах саналтай; автомат устгал идэвхгүй.','small'));}acts.append(button('Захиалга устгах',async()=>{if(confirm('Энэ захиалгын бүх локал файлыг устгах уу?'))await action('delete')();},true));}
if(me.role==='admin'&&!busy){if(o.state==='APPROVED'&&!CAN_BUILD.includes(o.payment_state))acts.append(button('Туршилтыг зөвшөөрөх · төлбөргүй',action('authorize_pilot',{confirm_test_only:true})));acts.append(button('Sandbox батлах',async()=>{let invs=await api('/orders/'+o.id+'/invoice');let open=invs.find(x=>x.provider==='SANDBOX'&&x.state==='OPEN');if(!open)throw Error('Нээлттэй sandbox нэхэмжлэх байхгүй');await api('/invoices/'+open.id+'/confirm-sandbox',{});await refresh();},true));if(o.state==='BOOK_REVIEW'&&o.mode==='DEMO_FIXTURE')acts.append(link(o,'book','PDF шалгах'),link(o,'flipbook','Flipbook шалгах'),button('Техникийн fixture ном гаргах',action('finish_fixture',{confirm_fixture_only:true})));}
if(['PREVIEW_READY','APPROVED','BOOK_REVIEW','READY','BUILD_FAILED'].includes(o.state)){let tiles=node('div',undefined,'tiles');for(let [key,label] of [['master','Мастер дүр'],['angle','Хоёр дахь өнцөг'],['sheet','Дүрийн лавлагааны хуудас'],['cover','Хавтас'],['page01','Жишээ хуудас']])if(o.assets.includes(key)&&(!extended||me.role==='admin'||o.state==='READY'||!['cover','page01'].includes(key)))tiles.append(image(o,key,label));d.append(tiles);}
if(me.role==='admin'&&o.state==='BOOK_REVIEW')d.append(bookOverview(o));
if(me.role==='admin'&&!busy&&o.state==='BOOK_REVIEW'&&live){let panel=node('section',undefined,'tile');panel.append(node('h3',(pageCount+1)+' хуудасны харааны үнэлгээ'),link(o,'book','PDF шалгах'),link(o,'flipbook','Flipbook шалгах'),link(o,'guide','Parent Guide шалгах'));const detailed=o.detailed_character_review_required===true||o.strict_character===true; if(detailed){let refs=node('div',undefined,'tiles');refs.append(image(o,'master','Баталсан үндсэн дүр'),image(o,'angle','Баталсан хоёр дахь өнцөг'));if(o.assets.includes('sheet'))refs.append(image(o,'sheet','Дүрийн лавлах хуудас'));panel.append(node('p','Хуудас бүрийг баталсан дүртэй тулган 11 шалгуураар үнэлнэ. Ижил хэш биш байх нь дүрийн ижил байдлыг батлахгүй.','small'),refs);const pairs=o.quality?.technical_signals?.near_duplicate_pairs||[];if(pairs.length){let warning=node('details');warning.append(node('summary','Дүрслэл ойролцоо байж болзошгүй '+pairs.length+' хос · нүдээр шалгах'));let items=node('ul');for(const pair of pairs)items.append(node('li',pair.join(' / ')));warning.append(items);panel.append(warning);}}let pages={},repairs={},charChecks={};let strictLabels={face:'Үндсэн нүүр',eyes_nose_mouth:'Нүд, хамар, ам',hair:'Үс',age:'Нас',body_proportions:'Биеийн харьцаа',clothing:'Хувцас',emotion:'Сэтгэл хөдлөл',style:'Загвар',story_alignment:'Зохиолтой нийцэл',anatomy:'Анатоми',child_safety:'Хүүхдийн аюулгүй байдал'};let labels={likeness:'Төрх',consistency:'Ижил дүр',aesthetics:'Зураг',scene:'Үйл явдал',safety:'Аюулгүй',technical:'Техник'};for(let key of ['cover',...o.plan.pages.map((_,i)=>'page'+String(i+1).padStart(2,'0'))]){let tile=image(o,key,key);const pageIndex=Number(key.slice(4))-1;tile.append(node('p',key==='cover'?o.title:o.plan.pages[pageIndex].text,'small'));if(detailed)tile.append(node('p',o.quality?.human_review?.character_pages?.[key]?.status||'REVIEW_REQUIRED','small'));pages[key]={};for(let [field,label] of Object.entries(labels)){let l=node('label',label);let select=node('select');let blank=node('option','Үнэлээгүй');blank.value='';select.append(blank);for(let n=1;n<=5;n++){let op=node('option',String(n));op.value=String(n);select.append(op);}l.append(select);tile.append(l);pages[key][field]=select;}if(detailed){charChecks[key]={};for(let [field,label] of Object.entries(strictLabels)){let l=node('label',label);let sel=node('select');for(let [v,t] of [['','Шалгаагүй'],['yes','Хангасан'],['no','Зөрүүтэй']]){let opt=node('option',t);opt.value=v;sel.append(opt);}l.append(sel);tile.append(l);charChecks[key][field]=sel;}}if(o.strict_character||!['cover','page01'].includes(key)){let l=node('label',['cover','page01'].includes(key)?'Засах · асран хамгаалагч дахин батална':'Засах');let ch=node('input');ch.type='checkbox';l.append(ch);tile.append(l);repairs[key]=ch;}panel.append(tile);}let lang=node('input'),layout=node('input');lang.type=layout.type='checkbox';let ll=node('label','Монгол хэлний найруулгыг шалгасан');ll.append(lang);let ly=node('label','Бүх хуудасны layout шалгасан');ly.append(layout);panel.append(ll,ly,button('Сонгосон 1–2 хуудсыг засахаар тэмдэглэх',async()=>{let selected=Object.keys(repairs).filter(k=>repairs[k].checked);if(!confirm('Сонгосон хуудсыг дахин үйлдвэрлэхээр тэмдэглэх үү?'))return;await action('repair',{pages:selected,review_digest:o.review_digest,confirm_api_calls:true})();}),button('Зөвхөн pilot номыг хүний үнэлгээгээр гаргах',async()=>{let rated={};for(let [key,fields] of Object.entries(pages)){rated[key]={};for(let [f,select] of Object.entries(fields)){if(!select.value)throw Error('Бүх хуудсыг бүрэн үнэлнэ үү.');rated[key][f]=Number(select.value);}}if(!lang.checked||!layout.checked||!confirm('Бодит үнэлгээг баталж байна. Мэргэжлийн эсвэл арилжааны зөвшөөрөл биш.'))return;let character_review={};if(detailed){for(let [key,fields] of Object.entries(charChecks)){character_review[key]={};for(let [f,sel] of Object.entries(fields)){if(!sel.value)throw Error('Дүрийн 11 шалгуурыг бүх хуудсанд үнэлнэ үү.');character_review[key][f]=sel.value==='yes';}}}await action('finish_live',{confirm_pilot_only:true,review_digest:o.review_digest,review:{pages:rated,language_ok:lang.checked,layout_ok:layout.checked},character_review:detailed?character_review:null})();}));d.append(panel);}
if(o.quality)d.append(node('p',`Файлын QA: ${o.quality.technical_pass?'PASS':'FAIL'} · Хүний харааны үнэлгээ: ${o.quality.visual_status} · Дүрслэлийн чанар батлагдаагүй`,'small'));
d.append(acts);if(me?.role==='admin'){d.append(continuityPanel('order_'+o.id));d.append(illustrationPanel('order_'+o.id));}let dt=node('details');dt.append(node('summary','Үлгэрийн эх ба эцэг эхийн зөвлөмж (хянагдаагүй)'));let story=node('ol');for(let p of o.plan.pages)story.append(node('li',p.text));dt.append(story,node('p',o.guide.objective));let g=node('ul');for(let line of o.guide.guidance)g.append(node('li',line));dt.append(g,node('p',o.guide.limitations,'small'));for(let s of o.guide.sources){let p=node('p',undefined,'small');let a=node('a',s.title);a.href=s.url;a.target='_blank';a.rel='noreferrer noopener';p.append(a,node('span',' · '+s.evidence_grade+' · '+s.limitation));dt.append(p);}d.append(dt);return d;}
enter().catch(e=>msg(e.message,true));
