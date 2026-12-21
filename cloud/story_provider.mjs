// Server-only provider guard. No network transport is enabled by default.
/**
 * @param {{ownerId:string,apiKey:string,authorize:Function,reserve:Function,
 * transport:(request:Record<string,unknown>)=>Promise<string>,audit?:Function,
 * retries?:number,timeoutMs?:number,signal?:AbortSignal}} options
 */
export function createStoryProvider({ownerId, authorize, reserve, transport, apiKey, timeoutMs=30000, retries=1, signal, audit=()=>{}}){
 if(typeof ownerId!=='string'||!ownerId||typeof authorize!=='function'||typeof reserve!=='function'||typeof transport!=='function'||typeof apiKey!=='string'||!apiKey)throw new Error('PROVIDER_NOT_CONFIGURED');
 if(!Number.isInteger(retries)||retries<0||retries>2||!Number.isInteger(timeoutMs)||timeoutMs<1||timeoutMs>120000)throw new Error('INVALID_LIMITS');
 let busy=false;
 const record=event=>{
  try{Promise.resolve(audit(event)).catch(()=>{})}catch{} // Never replay a successful request for telemetry.
 };
 return async ({stage,prompt,system='',schema})=>{
  if(busy)throw new Error('RATE_LIMIT');
  if(typeof stage!=='string'||!/^[a-zA-Z0-9 _:-]{1,100}$/.test(stage)||typeof prompt!=='string'||prompt.length>100000)throw new Error('INVALID_REQUEST');
  busy=true;
  try{
   for(let attempt=0;attempt<=retries;attempt++){
    if(signal?.aborted)throw new Error('CANCELLED');
    const policy=await Promise.resolve().then(()=>authorize({ownerId,stage})).catch(()=>null);
    if(signal?.aborted)throw new Error('CANCELLED');
    if(policy?.privacyApproved!==true||policy?.freeOnly!==true)throw new Error('PRIVACY_OR_COST_DENIED');
    if(await Promise.resolve().then(()=>reserve({ownerId,stage,units:1})).catch(()=>false)!==true)throw new Error('QUOTA_DENIED');
    const controller=new AbortController();
    let timer, rejectAbort;
    const stopped=new Promise((_,reject)=>{rejectAbort=reject});
    const cancel=()=>{controller.abort();rejectAbort(new Error('CANCELLED'))};
    signal?.addEventListener('abort',cancel,{once:true});
    try{
     if(signal?.aborted)cancel();
     timer=setTimeout(()=>{controller.abort();rejectAbort(new Error('TIMEOUT'))},timeoutMs);
     const output=await Promise.race([stopped,Promise.resolve().then(()=>{if(controller.signal.aborted)throw new Error('CANCELLED');return transport({prompt,system,schema,apiKey,signal:controller.signal,freeOnly:true})})]);
     if(typeof output!=='string'||!output.trim()||output.length>200000)throw new Error('INVALID_RESPONSE');
     record({stage,attempt,status:'ok'});
     return output;
    }catch(e){
     record({stage,attempt,status:'failed'});
     if(signal?.aborted)throw new Error('CANCELLED');
     if(attempt===retries||e?.retryable!==true)throw new Error(e?.message==='TIMEOUT'?'TIMEOUT':'PROVIDER_FAILED');
    }finally{clearTimeout(timer);signal?.removeEventListener('abort',cancel)}
   }
   throw new Error('PROVIDER_FAILED');
  }finally{busy=false}
 };
}
