// Browser client for the same-origin, operator-only draft audio bridge.
// No credentials in client storage, retries, third-party calls or release flags.
const RATE=24000, LIMIT=30*RATE*2+8192;
function check(ok,code){if(!ok) throw new Error(code);}
function readPCM(bytes){
  check(bytes instanceof Uint8Array && bytes.length>=44 && bytes.length<=LIMIT,'WAV_SIZE');
  const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.byteLength);
  const at=i=>view.getUint32(i,true), short=i=>view.getUint16(i,true);
  const tag=i=>String.fromCharCode(...bytes.subarray(i,i+4));
  check(tag(0)==='RIFF' && tag(8)==='WAVE' && at(4)+8===bytes.length,'WAV_HEADER');
  let fmt=false,pcm=null;
  for(let pos=12;pos<bytes.length;){
    check(pos+8<=bytes.length,'WAV_CHUNK');
    const key=tag(pos),size=at(pos+4), start=pos+8;
    check(start+size+(size%2)<=bytes.length,'WAV_LENGTH');
    if(key==='fmt '){
      check(!fmt && size>=16 && short(start)===1 && short(start+2)===1 &&
        at(start+4)===RATE && at(start+8)===RATE*2 && short(start+12)===2 &&
        short(start+14)===16,'WAV_FORMAT');
      fmt=true;
    }else if(key==='data'){
      check(fmt && !pcm && size%2===0 && size>=19200 && size<=RATE*60,'WAV_DATA');
      pcm=bytes.slice(start,start+size);
    }
    pos=start+size+(size%2);
  }
  check(pcm,'WAV_EMPTY');
  return pcm;
}
function encode(bytes){
  let binary='';
  for(let i=0;i<bytes.length;i+=8192)binary+=String.fromCharCode(...bytes.subarray(i,i+8192));
  return btoa(binary);
}
async function digest(bytes){
  const hash=await crypto.subtle.digest('SHA-256',bytes);
  return Array.from(new Uint8Array(hash),n=>n.toString(16).padStart(2,'0')).join('');
}
export async function sampleSpeech(wav,spec,fps=24){
  check([24,30].includes(fps),'FPS');
  const pcm=readPCM(wav), samples=pcm.length/2;
  check(spec?.schema===1 && ['phonetic','manual'].includes(spec.method) && spec.audio_sha256===await digest(wav),'AUDIO_BINDING');
  const cues=spec.mouthCues;
  check(Array.isArray(cues)&&cues.length>0&&cues.length<=500,'CUE_COUNT');
  let previous=0;
  for(const q of cues){
    check(Number.isFinite(q.start)&&Number.isFinite(q.end)&&q.start>=previous&&q.end>q.start&&
      q.end<=samples/RATE+.015&&typeof q.value==='string'&&/^[A-HX]$/.test(q.value),'INVALID_CUE');
    previous=q.end;
  }
  const frames=[], step=RATE/fps, v=new DataView(pcm.buffer,pcm.byteOffset,pcm.byteLength);
  let j=0;
  for(let i=0; i<Math.ceil(samples/step); i++){
    const t=(i+.5)/fps;
    while(j<cues.length && cues[j].end<=t)j++;
    let sum=0;
    const end=Math.min(samples,(i+1)*step);
    for(let k=i*step;k<end;k++)sum+=v.getInt16(k*2,true)**2;
    const silent=Math.sqrt(sum/(end-i*step))<.002*32768;
    frames.push(!silent && j<cues.length && cues[j].start<=t ? cues[j].value : 'X');
  }
  check(new Set(frames.filter(s=>s!=='X')).size>=2 && frames.some(s=>!['X','A'].includes(s)),'REVIEW_SHORT_LINE');
  return frames;
}
export async function prepareDraft(wav,{fps=24,signal,consent=false}={}){
  check(consent===true,'CONSENT_REQUIRED');
  readPCM(wav);
  check([24,30].includes(fps),'FPS');
  const res=await fetch('/api/v6/audio',{method:'POST',credentials:'same-origin',cache:'no-store',
    redirect:'error',headers:{'content-type':'application/json','x-story-operator':'v6'},
    body:JSON.stringify({op:'prepare',wav:encode(wav)}),signal});
  check(res.ok,'AUDIO_HTTP_'+res.status);
  const data=await res.json();
  check(data.release_allowed===false && data.spec?.method==='phonetic' && typeof data.wav==='string' && data.wav.length<2100000,'PREVIEW_ONLY');
  const audio=Uint8Array.from(atob(data.wav),c=>c.charCodeAt(0));
  const frames=await sampleSpeech(audio,data.spec,fps);
  return {audio,frames,spec:data.spec,fps,release_allowed:false};
}
