'use strict';
const form=document.getElementById('cast-pilot-review');
if(form)form.addEventListener('submit',async event=>{
  event.preventDefault();
  const button=form.querySelector('button');const status=document.getElementById('cast-pilot-status');
  const criteria={};
  for(const field of form.querySelectorAll('fieldset[data-criterion]')){
    const selected=field.querySelector('select').value;const observation=field.querySelector('textarea').value.trim();
    if(!['pass','fail'].includes(selected)||observation.length<3){status.textContent='Бүх үнэлгээ, нотолгоог бөглөнө үү.';return;}
    criteria[field.dataset.criterion]={pass:selected==='pass',observation};
  }
  button.disabled=true;status.textContent='Хадгалж байна…';
  try{
    const response=await fetch(location.pathname+'/review',{method:'POST',headers:{'Content-Type':'application/json','X-Story-Local':'1'},body:JSON.stringify({stage:form.dataset.stage,report_sha256:form.dataset.binding,criteria})});
    if(!response.ok)throw new Error('Хадгалж чадсангүй. Хуудасны төлөвийг шалгана уу.');
    location.reload();
  }catch(error){status.textContent=error.message;button.disabled=false;}
});
