'use strict';
const CONTINUITY_FIELDS={face:'Нүүрний шинж',hair:'Үс',outfit:'Хувцас',proportions:'Биеийн харьцаа',material:'Материал',shape:'Хэлбэр',color:'Өнгө',fold_pattern:'Эвхээсний батлагдсан хийц',room:'Өрөө / орчны төрөл',window_structure:'Цонхны хийц',furniture:'Тавилга'};
function continuityPanel(bookKey,pageKey='cover',reviewDigest=null){
    const panel=node('details',undefined,'continuity-panel');panel.append(node('summary','W08 · Дүр, эд зүйл, орчин ба үйл явдлын түгжээ'));
    const body=node('div');panel.append(body);let loading=false,data=null;
    const imageURL=key=>bookKey==='naran-w05'?'/api/admin/quality/image/'+key:`/api/orders/${bookKey.slice(6)}/asset/${key}`;
    async function fetchData(){data=await api('/admin/continuity/'+bookKey);render();}
    function render(){
        body.replaceChildren(node('p','Зөвхөн ноорог ба лавлахын баталгаажуулалт. Зураг үүсгэхгүй. Хүний өмнөх үнэлгээ, төлбөр, хэрэглээний бүртгэлд хүрэхгүй.','notice'));
        body.append(node('p',`Хувилбар ${data.version} · Үйл явдлын түгжээ ${data.story_lock_status} · Ээж, эд зүйл, өрөөний лавлах батлагдаагүй бол PENDING · Production NOT_READY`));
        const editor=node('textarea');editor.rows=14;editor.className='continuity-editor';editor.setAttribute('aria-label','Continuity бүртгэлийн JSON');editor.value=JSON.stringify(data.registry,null,2);
        const advanced=node('details');advanced.append(node('summary','Бүх хуудасны төлөв, шилжилт, байршил, үйлдлийг засах'),node('p','Тогтвортой entity_id-г хадгална. states нь зөвшөөрсөн хэлбэр/өнгөний төлөв; transitions нь from/to шилжилт. placements-ийн өөрчлөлтийг allowed_moves-д зарлана. action нь монгол тайлбар; prompt_action нь хувийн мэдээлэлгүй англи дүрслэлийн заавар. Эх өгүүлбэр гадаад provider prompt-д орохгүй. Хавтасны source_page_id-г тусад нь сонгоно.'),editor);body.append(advanced);
        const cards=node('div',undefined,'continuity-cards');const forms=[];
        for(const entity of data.registry.entities){
            const card=node('fieldset');card.append(node('legend',entity.label+' · '+entity.entity_id),node('p',data.lock_status[entity.entity_id]==='APPROVED_DECLARATION'?'Оператор лавлах ба шинжийг баталсан · release зөвшөөрөл биш':'Лавлах дүр / эд зүйл / орчин батлагдаагүй · PENDING','continuity-status'));
            const promptLabel=node('input');promptLabel.value=entity.prompt_label;promptLabel.maxLength=80;const promptCaption=node('label','Provider-д очих ерөнхий нэр · англи, хувийн мэдээлэлгүй');promptCaption.append(promptLabel);card.append(promptCaption);
            const fields={};for(const [key,value] of Object.entries(entity.attributes)){const label=node('label',CONTINUITY_FIELDS[key]||key),input=node('input');input.maxLength=180;input.value=value;input.setAttribute('aria-label',entity.entity_id+' '+key);label.append(input);fields[key]=input;card.append(label);}
            const refs=node('div',undefined,'continuity-refs'),selected={};
            for(const [key,asset] of Object.entries(data.catalog)){
                const label=node('label',key+(asset.provenance_hold?' · provenance HOLD':'')),checkbox=node('input');checkbox.type='checkbox';checkbox.checked=entity.references.some(r=>r.asset_key===key);checkbox.disabled=!asset.verified||asset.provenance_hold;label.prepend(checkbox);selected[key]=checkbox;refs.append(label);
                if(checkbox.checked){const im=node('img');im.src=imageURL(key);im.alt=entity.label+' · '+key;im.loading='lazy';refs.append(im);}
            }
            const picker=node('details');picker.append(node('summary','Одоо байгаа лавлах зургуудаас сонгох'),refs);card.append(picker);
            const approve=button('Энэ лавлах ба шинжийг батлах',async()=>{
                if(!data.imported)throw Error('Эхлээд нооргийг хадгална уу.');
                if(JSON.stringify(JSON.parse(editor.value))!==JSON.stringify(data.registry)||forms.some(f=>f.promptLabel.value!==f.entity.prompt_label||JSON.stringify(Object.fromEntries(Object.entries(f.fields).map(([k,v])=>[k,v.value])))!==JSON.stringify(f.entity.attributes)||Object.entries(f.selected).some(([k,v])=>v.checked!==f.entity.references.some(r=>r.asset_key===k))))throw Error('Зассан нооргийг эхлээд хадгална уу.');
                if(!confirm('Сонгосон зохиомол лавлах зураг, материал/хэлбэр/өнгө болон тогтвортой шинжүүдийг бодитоор шалгасан гэж батлах уу? Энэ нь зураг үүсгэх эсвэл ном гаргах зөвшөөрөл биш.'))return;
                await api('/admin/continuity/'+bookKey,{action:'approve',version:data.version,binding_sha256:data.binding_sha256,entity_id:entity.entity_id,confirm_reference_and_traits:true});await fetchData();
            },true);card.append(approve);cards.append(card);forms.push({entity,fields,selected,promptLabel});
        }
        body.append(cards,button('Continuity ноорог хадгалах',async()=>{
            const registry=JSON.parse(editor.value);
            // Advanced JSON owns scene/state edits. Card fields own attributes/references.
            for(const form of forms){const entity=registry.entities.find(e=>e.entity_id===form.entity.entity_id);if(!entity)continue;
                const changed=Object.entries(form.fields).some(([k,v])=>v.value!==form.entity.attributes[k]);
                if(changed)entity.attributes=Object.fromEntries(Object.entries(form.fields).map(([k,v])=>[k,v.value]));
                if(form.promptLabel.value!==form.entity.prompt_label)entity.prompt_label=form.promptLabel.value;
                if(Object.entries(form.selected).some(([k,v])=>v.checked!==form.entity.references.some(r=>r.asset_key===k)))entity.references=Object.entries(form.selected).filter(([,v])=>v.checked).map(([k])=>({asset_key:k,sha256:data.catalog[k].sha256}));
            }
            await api('/admin/continuity/'+bookKey,{action:'save',version:data.version,binding_sha256:data.binding_sha256,registry});await fetchData();
        }));
        body.append(button('Үйл явдлын үргэлжлэлийг батлах',async()=>{
            if(!data.imported||JSON.stringify(JSON.parse(editor.value))!==JSON.stringify(data.registry)||forms.some(f=>f.promptLabel.value!==f.entity.prompt_label||Object.entries(f.fields).some(([k,v])=>v.value!==f.entity.attributes[k])||Object.entries(f.selected).some(([k,v])=>v.checked!==f.entity.references.some(r=>r.asset_key===k))))throw Error('Зассан бүх нооргийг эхлээд хадгална уу.');
            if(!confirm('Хуудас бүрийн үйлдэл, өмнөх үйл явдал, төлөвийн шилжилт, зөвшөөрсөн байрлал ба хавтасны мөчийг эх зохиолтой тулгаж батлах уу? Зураг үүсгэхгүй.'))return;
            await api('/admin/continuity/'+bookKey,{action:'approve_story',version:data.version,binding_sha256:data.binding_sha256,confirm_story_continuity:true});await fetchData();
        },true));
        const packet=data.compiled.inputs[pageKey],preview=node('details');preview.append(node('summary','Энэ хуудасны offline generation input'),node('p',packet.ready?'Лавлахын нөхцөл хангагдсан ноорог · гүйцэтгэл зөвшөөрөөгүй':'UNKNOWN/PENDING/BLOCKED · '+packet.blockers.join('; ')));
        const pre=node('pre',JSON.stringify(packet,null,2));preview.append(pre);body.append(preview);
        body.append(node('p','Цонхны хийц, тавилгын шинжийг тогтвортой шалгана. Камер, байрлалын зөвшөөрсөн өөрчлөлт зөрчил болохгүй. Харааны нотолгоо байхгүй бол UNKNOWN.'));
        if(reviewDigest&&bookKey==='naran-w05'){
            const region=node('input');region.value='[0.1,0.1,0.9,0.9]';region.setAttribute('aria-label','Засах хэсгийн normalized box');
            const targets=node('input');targets.placeholder='object_paper_bird';targets.setAttribute('aria-label','Засах entity ID');
            const output=node('pre');body.append(node('h4','Зөвхөн алдаатай хэсгийн засварын DRAFT'),targets,region,button('Хэсэгчилсэн засварын DRAFT бэлтгэх',async()=>{output.textContent=JSON.stringify(await api('/admin/continuity/'+bookKey,{action:'repair',version:data.version,binding_sha256:data.binding_sha256,page_id:pageKey,review_digest:reviewDigest,targets:targets.value.split(',').map(s=>s.trim()).filter(Boolean),region:JSON.parse(region.value)}),null,2);}),output);
        }
    }
    panel.ontoggle=async()=>{if(!panel.open||loading||data)return;loading=true;try{await fetchData();}catch(err){body.replaceChildren(node('p',err.message,'error'));}finally{loading=false;}};
    return panel;
}
