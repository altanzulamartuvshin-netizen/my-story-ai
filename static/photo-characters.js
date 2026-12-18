'use strict';
/* Private, on-device photo-to-textured-mesh prototype. No network, storage or identity recognition. */
(() => {
const $=id=>document.getElementById(id), MAX=8*1024*1024;
const ROLES={
 boy:['Хүү / эрэгтэй найз','🧒','short','#357d78',.92,1.00],girl:['Охин / эмэгтэй найз','👧','braids','#9e70ae',.92,1.00],
 younger_sibling:['Бага дүү','👶','short','#e7a858',.68,1.05],older_brother:['Ах','🧑','swept','#3a83a2',1.04,.95],older_sister:['Эгч','👩','long','#bb758a',1.04,.95],
 father:['Аав','👨','short','#497d68',1.12,.90],mother:['Ээж','👩','bob','#b56b83',1.08,.91],
 grandmother:['Эмээ','👵','bob','#8c75a6',1.03,.94],grandfather:['Өвөө','👴','short','#7b8261',1.08,.92],animal:['Амьтан','🐰','none','#68a7c9',.74,1.1]
};
const defaults=(role='boy')=>({nickname:'Миний баатар',role,skin:role==='animal'?'#eee4d1':'#dca783',hair:role==='grandmother'||role==='grandfather'?'#c2c0b5':'#4c3329',hairStyle:ROLES[role][2],outfit:ROLES[role][3],faceShape:'round',glasses:false,stylize:.45,consent:false,refs:[],active:0,cropZoom:1,cropX:0,cropY:0,texture:null,dirty:false});
let cast=[defaults()], selected=0, model=[],yaw=0, drag=null, buildSerial=0, texture=null, gl=null,program=null, loc=null;
const current=()=>cast[selected], ready=c=>Boolean(c.consent&&c.refs.length&&c.texture&&!c.dirty), clamp=(v,a,b)=>Math.min(b,Math.max(a,v)), rad=v=>v*Math.PI/180;
function status(t,error=false){$('status').textContent=t;$('status').className=error?'error':''}
function rgba(h){ if(!/^#[a-f0-9]{6}$/i.test(h))h='#dca783';return [1,3,5].map(i=>parseInt(h.slice(i,i+2),16)/255).concat(1)}
function mix(a,b,q){return a+(b-a)*q}
function norm(v){let l=Math.hypot(...v)||1;return v.map(x=>x/l)}
function dot(a,b){return a.reduce((s,x,i)=>s+x*b[i],0)}
function sub(a,b){return a.map((x,i)=>x-b[i])}
function cross(a,b){return [a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]]}
function mul(a,b){let o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)for(let k=0;k<4;k++)o[c*4+r]+=a[k*4+r]*b[c*4+k];return o}
function perspective(fov,aspect,n,f){let q=1/Math.tan(fov/2);return new Float32Array([q/aspect,0,0,0,0,q,0,0,0,0,(f+n)/(n-f),-1,0,0,2*f*n/(n-f),0])}
function lookAt(eye,target){let z=norm(sub(eye,target)),x=norm(cross([0,1,0],z)),y=cross(z,x);return new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,eye),-dot(y,eye),-dot(z,eye),1])}
function mesh(name,center,color,p,n,uv,i,tex=false,stage=false){return {name,center,color:typeof color==='string'?rgba(color):color,p:new Float32Array(p),n:new Float32Array(n),uv:new Float32Array(uv),i:new Uint16Array(i),tex,stage}}
function ellipsoid(name,center,radius,color,angle=0,stage=false){
 let p=[],n=[],uv=[],ids=[],S=36,R=24,c=Math.cos(angle),s=Math.sin(angle);
 for(let j=0;j<=R;j++){let a=Math.PI*j/R;
  for(let k=0;k<=S;k++){let b=k/S*2*Math.PI, x=Math.sin(a)*Math.cos(b),y=Math.cos(a),z=Math.sin(a)*Math.sin(b);
   let px=x*radius[0],py=y*radius[1],pz=z*radius[2],nn=norm([x/radius[0],y/radius[1],z/radius[2]]);
   p.push(px*c-py*s,px*s+py*c,pz);n.push(nn[0]*c-nn[1]*s,nn[0]*s+nn[1]*c,nn[2]);uv.push(k/S,j/R);
   if(j<R&&k<S){let o=j*(S+1)+k;ids.push(o,o+1,o+S+1,o+1,o+S+2,o+S+1)}
  }}
 return mesh(name,center,color,p,n,uv,ids,false,stage)
}
function tube(name,a,b,r,col){let m=a.map((x,j)=>(x+b[j])/2),d=sub(b,a),h=Math.hypot(...d)/2;return ellipsoid(name,m,[r,h+r*.55,r],col,-Math.atan2(d[0],d[1]))}
function facePatch(center,radius){
 let p=[],n=[],uv=[],ids=[],S=36; // true curved mesh on frontal portion of a rounded head
 for(let j=0;j<=S;j++)for(let k=0;k<=S;k++){
  let u=k/S,v=j/S,x=(u-.5)*1.88,y=(.5-v)*1.88,z=Math.sqrt(Math.max(.018,1-x*x-y*y));
  let nv=norm([x/radius[0],y/radius[1],z/radius[2]]);
  p.push(x*radius[0],y*radius[1],z*radius[2]+.013);n.push(...nv);uv.push(u,v);
  if(j<S&&k<S){let o=j*(S+1)+k;ids.push(o,o+S+1,o+1,o+1,o+S+1,o+S+2)}
 }
 return mesh('Face texture surface',center,[1,1,1,1],p,n,uv,ids,true)
}
function makeModel(c){
 const parts=[],add=(...args)=>parts.push(ellipsoid(...args)),seg=(...args)=>parts.push(tube(...args));
 const role=ROLES[c.role],animal=c.role==='animal',h=role[4],headScale=role[5],skin=c.skin,hair=c.hair,out=c.outfit;
 const headY=1.46*h+.50,hrx=(c.faceShape==='wide'?.52:c.faceShape==='oval'?.43:.48)*headScale,hry=(c.faceShape==='oval'?.56:.52)*headScale,hrz=.40*headScale;
 const center=[0,headY,.025],r=[hrx,hry,hrz];
 // Separate smooth body, joint/limb and facial meshes; local part centers are distinct GLB nodes.
 add('Torso',[0,.96*h+.12,0],[.34*h,.44*h,.25*h],out);
 add('Collar',[0,1.38*h+.10,.01],[.205*h,.115,.169*h],animal?out:skin);
 add('Hip',[0,.58*h+.03,0],[.285*h,.23*h,.23*h],out);
 for(let side of [-1,1]){
  const tag=side<0?'L':'R';
  const A=[side*.30*h,1.19*h+.12,0],B=[side*.46*h,.91*h+.11,.00],C=[side*.52*h,.68*h+.09,.05];
  add('Shoulder.'+tag,A,[.115*h,.13*h,.115*h],out);
  seg('UpperArm.'+tag,A,B,.104*h,out);seg('Forearm.'+tag,B,C,.088*h,skin);
  add('Hand.'+tag,C,[.108*h,.13*h,.085*h],skin);
  const H=[side*.15*h,.57*h+.03,.00],K=[side*.17*h,.31*h+.025,.01],F=[side*.18*h,.12,.03];
  seg('UpperLeg.'+tag,H,K,.132*h,'#38515c');seg('LowerLeg.'+tag,K,F,.114*h,'#38515c');
  add('Shoe.'+tag,[F[0],.095,.077],[.14*h,.095,.22*h],'#354650');
 }
 add('Head',center,r,skin);
 for(let side of [-1,1]){
  add('Ear.'+(side<0?'L':'R'),[side*hrx*.94,headY-.07,.005],[.116,.147,.078],skin);
  add('Ear detail',[side*(hrx+.025),headY-.065,.069],[.047,.091,.025],'#c58e73')
 }
 if(animal){
  // Cute generic rabbit anatomy; choose a real pet's cropped face as texture if desired.
  for(let side of [-1,1]){
   add('Rabbit ear',[side*.19,headY+hry+.26,.018],[.115,.34,.10],skin,side*-.15);
   add('Rabbit inner ear',[side*.19,headY+hry+.26,.097],[.071,.256,.025],'#dfadba',side*-.15)
  }
  add('Tail',[0,.62,-.31],[.16,.15,.17],skin)
 } else if(c.hairStyle!=='none'){
  add('Hair cap',[0,headY+hry*.53,-.056],[hrx*1.01,hry*.58,hrz*.98],hair);
  add('Hair back',[0,headY+.03,-.20],[hrx*.98,hry*.91,hrz*.65],hair);
  // Swept rounded locks leave the textured central face visible.
  let count=c.hairStyle==='swept'?6:5;
  for(let k=0;k<count;k++){
   let x=(k-(count-1)/2)*hrx*.34,y=headY+hry*(.72+.16*Math.sin(k*Math.PI/(count-1)));
   add('Fringe '+k,[x,y,.20],[hrx*.28,hry*.25,hrz*.43],hair,-.35+.12*k)
  }
  if(['bob','long','braids'].includes(c.hairStyle)){
   for(let side of [-1,1]){
    let len=c.hairStyle==='bob'?.39:c.hairStyle==='long'?.72:.55;
    add('Side hair',[side*hrx*.90,headY-len*.32,-.052],[.17,len,.20],hair);
    if(c.hairStyle==='braids'){
     for(let j=0;j<4;j++)add('Braid segment',[side*(hrx*.94+.017*j),headY-.17-j*.12,.06],[.115,.105,.11],hair);
     add('Braid ribbon',[side*(hrx+.03),headY-.58,.09],[.12,.05,.095],'#e6c56c')
    }
   }
  }
 }
 if(c.texture){
  parts.push(facePatch(center,r))
 } else {
  // Model-only fictional preview: three-dimensional eyes, iris, nose and cheeks.
  for(let side of [-1,1]){
   let x=side*hrx*.36,y=headY+.058,z=.025+hrz*.90;
   add('Eye white',[x,y,z],[.108,.139,.048],'#fff7ea');
   add('Iris',[x+.012,y+.002,z+.041],[.066,.093,.030],'#644a39');
   add('Pupil',[x+.012,y+.002,z+.064],[.034,.059,.016],'#283632');
   add('Eye highlight',[x+.033,y+.029,z+.076],[.019,.026,.009],'#ffffff');
   add('Eyebrow',[x,y+.172,z-.008],[.105,.024,.018],hair,side*-.12);
   add('Cheek',[side*hrx*.60,headY-.106,z-.04],[.087,.04,.018],'#e6a18e')
  }
  add('Nose',[0,headY-.045,.025+hrz*.99],[.065,.058,.068],animal?'#c995a1':skin);
  // Smile made from a short series of tiny rounded pieces.
  for(let i=0;i<=10;i++){let x=(i-5)*.016,y=headY-.168+.045*Math.pow(x/.08,2);add('Smile',[x,y,.025+hrz*.94],[.018,.015,.015],'#914f4b')}
 }
 if(c.glasses){
  for(let side of [-1,1])for(let i=0;i<30;i++){
   let a=2*Math.PI*i/30;add('Glasses rim',[side*hrx*.36+.124*Math.cos(a),headY+.055+.105*Math.sin(a),.025+hrz*1.05],[.016,.016,.018],'#3b4549')
  }
  add('Glasses bridge',[0,headY+.065,.025+hrz*1.05],[.075,.016,.017],'#3b4549')
 }
 // Scarf and outfit details on the actual mesh.
 add('Scarf collar',[0,1.34*h+.10,.03],[.255*h,.09,.20*h],'#efca76');
 add('Scarf end',[.11*h,1.13*h+.11,.225*h],[.07*h,.18*h,.035],'#e7b95a',-.30)
 for(let j=0;j<2;j++)add('Button',[0,.86*h+.06+j*.19*h,.255*h],[.028,.028,.022],'#e9d4a4')
 // Staging objects are deliberately not included in GLB.
 add('Stage',[0,-.085,0],[1.13,.085,1.03],'#c9d9bf',0,true);
 add('Contact shadow',[0,.004,0],[.53,.007,.30],'#aabda6',0,true)
 return parts
}
function shader(type,source){let s=gl.createShader(type);gl.shaderSource(s,source);gl.compileShader(s);if(!gl.getShaderParameter(s,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(s));return s}
function initGL(){
 gl=$('viewport').getContext('webgl',{alpha:false,antialias:true,preserveDrawingBuffer:true});
 if(!gl)throw Error('WebGL дэмжлэггүй байна. GLB экспорт боломжтой.');
 program=gl.createProgram();
 gl.attachShader(program,shader(gl.VERTEX_SHADER,`
 attribute vec3 aPosition;attribute vec3 aNormal;attribute vec2 aUV;uniform mat4 uVP;uniform vec3 uCenter;varying vec3 vNormal;varying vec2 vUV;varying vec3 vPosition;void main(){vNormal=aNormal;vUV=aUV;vPosition=aPosition+uCenter;gl_Position=uVP*vec4(vPosition,1.0);}`));
 gl.attachShader(program,shader(gl.FRAGMENT_SHADER,`
 precision mediump float;varying vec3 vNormal;varying vec2 vUV;varying vec3 vPosition;uniform vec4 uColor;uniform bool uTextured;uniform sampler2D uTexture;uniform vec3 uEye;
 void main(){vec4 base=uTextured?texture2D(uTexture,vUV):uColor;if(base.a<0.015)discard;vec3 n=normalize(vNormal);vec3 l=normalize(vec3(-1.2,2.0,2.4));vec3 fill=normalize(vec3(1.3,1.2,-1.0));float a=max(dot(n,l),0.0);float b=max(dot(n,fill),0.0);vec3 view=normalize(uEye-vPosition);vec3 halfway=normalize(l+view);float gloss=pow(max(dot(n,halfway),0.0),28.0)*(uTextured?0.05:0.12);vec3 rgb=base.rgb*(0.63+0.34*a+0.15*b)+vec3(gloss);gl_FragColor=vec4(rgb,base.a);}`));
 gl.linkProgram(program);if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw Error(gl.getProgramInfoLog(program));gl.useProgram(program);
 loc={p:gl.getAttribLocation(program,'aPosition'),n:gl.getAttribLocation(program,'aNormal'),uv:gl.getAttribLocation(program,'aUV'),vp:gl.getUniformLocation(program,'uVP'),center:gl.getUniformLocation(program,'uCenter'),color:gl.getUniformLocation(program,'uColor'),textured:gl.getUniformLocation(program,'uTextured'),texture:gl.getUniformLocation(program,'uTexture'),eye:gl.getUniformLocation(program,'uEye')};
 gl.enable(gl.DEPTH_TEST);gl.clearColor(.91,.944,.90,1);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);
}
function releaseBuffers(){if(!gl)return;for(let m of model)if(m.gpu)for(let b of Object.values(m.gpu))gl.deleteBuffer(b);if(texture){gl.deleteTexture(texture);texture=null}}
function buffer(a,index=false){let b=gl.createBuffer(),k=index?gl.ELEMENT_ARRAY_BUFFER:gl.ARRAY_BUFFER;gl.bindBuffer(k,b);gl.bufferData(k,a,gl.STATIC_DRAW);return b}
function rebuild(reset=false){
 releaseBuffers();model=current().consent&&current().refs.length&&current().texture?makeModel(current()):[];
 if(gl){for(let m of model)m.gpu={p:buffer(m.p),n:buffer(m.n),uv:buffer(m.uv),i:buffer(m.i,true)};
  {
   texture=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,texture);
   gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL,false);if(current().texture)gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,gl.RGBA,gl.UNSIGNED_BYTE,current().texture);else gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([255,255,255,255]));
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.LINEAR);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.LINEAR);
   gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE)
  }
 }
 if(reset)yaw=0;
 $('stageName').textContent=current().nickname||ROLES[current().role][0];
 $('stageType').textContent=current().texture?'Зурагтай 3D mesh · туршилт':'Тусдаа лавлагаа зураг шаардлагатай';
 $('exportGLB').disabled=!ready(current());
 $('exportPNG').disabled=!gl||$('exportGLB').disabled;
 render()
}
function render(){
 if(!gl)return;
 const c=$('viewport'),q=rad(yaw),eye=[5.0*Math.sin(q),1.82,5.0*Math.cos(q)],center=[0,1.32,0];
 const VP=mul(perspective(rad(37),c.width/c.height,.1,50),lookAt(eye,center));
 gl.viewport(0,0,c.width,c.height);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.uniformMatrix4fv(loc.vp,false,VP);gl.uniform3fv(loc.eye,eye);gl.uniform1i(loc.texture,0);
 const draw=m=>{
  for(const [name,size] of [['p',3],['n',3],['uv',2]]){gl.bindBuffer(gl.ARRAY_BUFFER,m.gpu[name]);gl.enableVertexAttribArray(loc[name]);gl.vertexAttribPointer(loc[name],size,gl.FLOAT,false,0,0)}
  gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,m.gpu.i);gl.uniform3fv(loc.center,m.center);gl.uniform4fv(loc.color,m.color);gl.uniform1i(loc.textured,m.tex?1:0);
  if(m.tex){if(!texture)return;gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,texture);gl.enable(gl.BLEND);gl.depthMask(false)}
  gl.drawElements(gl.TRIANGLES,m.i.length,gl.UNSIGNED_SHORT,0);
  if(m.tex){gl.depthMask(true);gl.disable(gl.BLEND)}
 };
 model.filter(m=>!m.tex).forEach(draw);model.filter(m=>m.tex).forEach(draw);
}
function syncCast(){
 $('castList').replaceChildren();$('castCount').textContent=cast.length+' / 10';$('add').disabled=cast.length>=10;
 cast.forEach((a,i)=>{let b=document.createElement('button');b.type='button';b.className='cast-item'+(i===selected?' active':'');b.setAttribute('aria-pressed',String(i===selected));
  let icon=document.createElement('span');icon.textContent=ROLES[a.role][1];let info=document.createElement('span'),name=document.createElement('strong'),sub=document.createElement('small');
  name.textContent=a.nickname||ROLES[a.role][0];sub.textContent=ready(a)?'Зурагтай · бэлэн':a.refs.length?a.refs.length+' зураг · баталгаажуулна':'Зураг шаардлагатай';info.append(name,sub);b.append(icon,info);
  b.addEventListener('click',()=>{selected=i;loadForm();rebuild(true)});$('castList').append(b)
 })
}
function loadForm(){
 let c=current();for(let id of ['nickname','role','skin','hair','hairStyle','outfit','faceShape','stylize','cropZoom','cropX','cropY'])$(id).value=c[id];$('glasses').checked=c.glasses;$('consent').checked=c.consent;
 $('role').disabled=!!c.refs.length; $('voiceRole').textContent='Дууны ангилал: '+ROLES[c.role][0];$('file').disabled=!c.consent||c.refs.length>=3;
 $('deleteRef').disabled=!c.refs.length;syncCast();showRefs();showCrop()
}
function showRefs(){
 const c=current();$('refs').replaceChildren();c.refs.forEach((ref,i)=>{let b=document.createElement('button');b.className='ref'+(c.active===i?' active':'');b.dataset.label='Зураг '+(i+1);b.title='Лавлагаа '+(i+1);let im=document.createElement('img');im.src=ref.toDataURL('image/png');im.alt='Сонгосон лавлагаа '+(i+1);b.append(im);b.onclick=()=>{c.active=i;c.cropZoom=1;c.cropX=0;c.cropY=0;dirty();loadForm()};$('refs').append(b)})
}
function cropRect(c){
 let im=c.refs[c.active];if(!im)return null;let size=Math.min(im.width,im.height)/c.cropZoom;
 return [clamp((c.cropX+1)/2,0,1)*(im.width-size),clamp((c.cropY+1)/2,0,1)*(im.height-size),size]
}
function rawCrop(c,size=384){
 let im=c.refs[c.active],r=cropRect(c);if(!im||!r)return null;
 let canvas=document.createElement('canvas');canvas.width=canvas.height=size;canvas.getContext('2d').drawImage(im,r[0],r[1],r[2],r[2],0,0,size,size);return canvas
}
function showCrop(){
 let c=current();$('cropArea').hidden=!c.refs.length;if(!c.refs.length)return;
 let im=rawCrop(c,240),ctx=$('crop').getContext('2d');ctx.clearRect(0,0,240,240);ctx.drawImage(im,0,0);
 ctx.fillStyle='rgba(18,34,28,.26)';ctx.beginPath();ctx.rect(0,0,240,240);ctx.ellipse(120,120,111,111,0,0,Math.PI*2,true);ctx.fill('evenodd');
 ctx.strokeStyle='#fff';ctx.lineWidth=2;ctx.beginPath();ctx.ellipse(120,120,111,111,0,0,Math.PI*2);ctx.stroke()
}
function textureFromPhoto(c){
 let src=rawCrop(c,512);if(!src)return null;
 let out=document.createElement('canvas');out.width=out.height=512;let ctx=out.getContext('2d',{willReadFrequently:true});
 ctx.filter='blur('+String(.8+1.4*c.stylize)+'px) saturate('+String(1+.20*c.stylize)+')';ctx.drawImage(src,0,0);ctx.filter='none';
 let original=src.getContext('2d').getImageData(0,0,512,512).data,img=ctx.getImageData(0,0,512,512),p=img.data;
 let step=5+18*c.stylize;
 for(let y=0;y<512;y++)for(let x=0;x<512;x++){
   let k=(y*512+x)*4,nx=(x+.5-256)/256,ny=(y+.5-256)/256,d=Math.hypot(nx,ny);
   let alpha=clamp((.97-d)/.19,0,1);alpha=alpha*alpha*(3-2*alpha);
   for(let j=0;j<3;j++){let blended=mix(original[k+j],p[k+j],c.stylize*.78);p[k+j]=clamp(mix(blended,Math.round(blended/step)*step,c.stylize*.55),0,255)}
   p[k+3]=Math.round(alpha*255)
 }
 ctx.putImageData(img,0,0);src.width=src.height=1;return out
}
// Parse headers before decoding. Bound bytes, dimensions, animation and format; filenames/metadata are never retained.
function dimensions(buf,type){
 let a=new Uint8Array(buf),v=new DataView(buf),str=(p,n)=>String.fromCharCode(...a.slice(p,p+n)),w=0,h=0;
 if(type==='image/png'&&a.length>=33&&str(1,3)==='PNG'&&a[0]===137&&str(12,4)==='IHDR'){
  w=v.getUint32(16);h=v.getUint32(20);
  for(let p=8;p+12<=a.length;){let n=v.getUint32(p),tag=str(p+4,4);if(tag==='acTL')throw Error('Хөдөлгөөнт PNG зөвшөөрөхгүй.');if(n>a.length-p-12)throw Error('Зураг эвдэрсэн байна.');p+=12+n;if(tag==='IEND')break}
 }else if(type==='image/jpeg'&&a.length>8&&a[0]===255&&a[1]===216){
  let p=2;while(p+4<a.length){if(a[p++]!==255)throw Error('JPEG формат буруу.');while(a[p]===255)p++;let mark=a[p++];if(mark===0xd9||mark===0xda)break;
   if(mark===1||(mark>=0xd0&&mark<=0xd7))continue;if(p+2>a.length)break;let n=v.getUint16(p);if(n<2||p+n>a.length)throw Error('JPEG формат буруу.');
   if([0xc0,0xc1,0xc2,0xc3,0xc5,0xc6,0xc7,0xc9,0xca,0xcb,0xcd,0xce,0xcf].includes(mark)){if(n<8)throw Error('JPEG хэмжээ буруу.');h=v.getUint16(p+3);w=v.getUint16(p+5);break}p+=n
  }
 }else if(type==='image/webp'&&a.length>=30&&str(0,4)==='RIFF'&&str(8,4)==='WEBP'){
  let t=str(12,4);if(t==='VP8X'){if(a[20]&2)throw Error('Хөдөлгөөнт WebP зөвшөөрөхгүй.');w=1+a[24]+256*a[25]+65536*a[26];h=1+a[27]+256*a[28]+65536*a[29]}
  else if(t==='VP8 '&&a[23]===0x9d&&a[24]===0x01&&a[25]===0x2a){w=v.getUint16(26,true)&0x3fff;h=v.getUint16(28,true)&0x3fff}
  else if(t==='VP8L'&&a[20]===0x2f){let b=v.getUint32(21,true);w=(b&0x3fff)+1;h=((b>>14)&0x3fff)+1}
 }
 if(Math.min(w,h)<256||Math.max(w,h)>4096||w*h>16_000_000)throw Error('Зураг 256–4096 px, 16 мегапикселээс бага, JPEG/PNG/WebP байна.');
 return {w,h}
}
async function decodeImage(file){
 if(!file||file.size<32||file.size>MAX||!['image/png','image/jpeg','image/webp'].includes(file.type))throw Error('JPG, PNG, WebP, 8 MB-аас бага зураг сонгоно уу.');
 dimensions(await file.arrayBuffer(),file.type);
 let image=await createImageBitmap(file,{imageOrientation:'from-image'});
 try{
   if(Math.min(image.width,image.height)<256||Math.max(image.width,image.height)>4096||image.width*image.height>16_000_000)throw Error('Зургийн хэмжээ зөвшөөрөгдөхгүй.');
   let scale=Math.min(1,1200/Math.max(image.width,image.height));let can=document.createElement('canvas');
   can.width=Math.round(image.width*scale);can.height=Math.round(image.height*scale);can.getContext('2d').drawImage(image,0,0,can.width,can.height);
   return can
 }finally{image.close()}
}
function wipeOne(c){
 for(let r of c.refs)r.width=r.height=1;c.refs=[];c.active=0;c.cropZoom=1;c.cropX=c.cropY=0;
 if(c.texture)c.texture.width=c.texture.height=1;c.texture=null;c.dirty=false;
}
function dirty(){current().dirty=true;$('exportGLB').disabled=true;$('exportPNG').disabled=true;status('Тохиргоогоо дуусгаад 3D дүр үүсгэх / шинэчлэх товчийг дарна уу.')}
$('file').addEventListener('change',async()=>{
 let c=current(),ticket=++buildSerial,files=Array.from($('file').files);$('file').value='';
 if(!c.consent){status('Зөвшөөрөл баталгаажуулах шаардлагатай.',true);return}
 if(c.refs.length+files.length>3){status('Нэг дүрд хамгийн ихдээ 3 зураг.',true);return}
 const decoded=[];
 try{
  for(let f of files)decoded.push(await decodeImage(f));
  if(ticket!==buildSerial||!cast.includes(c)||!c.consent){for(let d of decoded)d.width=d.height=1;return}
  const existing=new Set(cast.flatMap(a=>a.refs).map(r=>r.toDataURL('image/png')));
  for(const d of decoded){const key=d.toDataURL('image/png');if(existing.has(key))throw Error('Давхардсан зураг. Дүр бүрийн тусдаа зургийг сонгоно уу.');existing.add(key)}
  c.refs.push(...decoded);if(c.refs.length===decoded.length)c.active=0;c.dirty=true;
  if(c===current()){loadForm();dirty()}
  status('Зургийг төхөөрөмж дээр уншлаа. Нүүрээ хүрээнд тохируулж 3D дүр үүсгэнэ үү.')
 }catch(e){for(let d of decoded)d.width=d.height=1;status(e.message||'Зураг уншиж чадсангүй.',true)}
});
$('consent').addEventListener('change',()=>{let c=current();c.consent=$('consent').checked;++buildSerial;if(!c.consent){wipeOne(c);status('Зургийг энэ хуудасны санах ойгоос арилгалаа.');rebuild()}loadForm()});
$('nickname').addEventListener('input',()=>{current().nickname=$('nickname').value;$('stageName').textContent=current().nickname||ROLES[current().role][0];syncCast()});
$('role').addEventListener('change',()=>{let c=current();c.role=$('role').value;c.hairStyle=ROLES[c.role][2];c.outfit=ROLES[c.role][3];if(['grandmother','grandfather'].includes(c.role))c.hair='#c2c0b5';if(c.role==='animal')c.skin='#eee4d1';loadForm();dirty()});
for(let id of ['skin','hair','hairStyle','outfit','faceShape','glasses','stylize','cropZoom','cropX','cropY']){
 $(id).addEventListener('input',()=>{let c=current();c[id]=id==='glasses'?$(id).checked:['stylize','cropZoom','cropX','cropY'].includes(id)?Number($(id).value):$(id).value;if(id.startsWith('crop'))showCrop();dirty()})
}
$('add').onclick=()=>{if(cast.length>=10)return;cast.push(defaults('girl'));selected=cast.length-1;loadForm();rebuild(true);status('Шинэ дүр нэмэгдлээ. Зөвхөн тухайн дүрийн зургийг оруулна уу.')};
$('deleteRef').onclick=()=>{let c=current();if(!c.refs.length)return;++buildSerial;c.refs[c.active].width=c.refs[c.active].height=1;c.refs.splice(c.active,1);c.active=Math.max(0,Math.min(c.active,c.refs.length-1));c.cropZoom=1;c.cropX=c.cropY=0;if(c.texture)c.texture.width=c.texture.height=1;c.texture=null;c.dirty=!!c.refs.length;loadForm();rebuild();status('Зургийг арилгалаа.')};
$('clearAll').onclick=()=>{if(!window.confirm('Энэ хуудасны бүх зургийг арилгах уу? Татаж авсан файлууд хэвээр үлдэнэ.'))return;++buildSerial;for(let c of cast){wipeOne(c);c.consent=false}loadForm();rebuild(true);status('Бүх зураг, нүүрний texture-г хуудасны санах ойгоос арилгалаа.')};
$('apply').onclick=()=>{let c=current();if(!c.refs.length||!c.consent){status('Тухайн дүрийн тусдаа зураг болон зөвшөөрөл шаардлагатай.',true);return}
 try{let tex=textureFromPhoto(c);if(!tex)throw Error('Нүүрний лавлагаа шаардлагатай.');if(c.texture)c.texture.width=c.texture.height=1;c.texture=tex;c.dirty=false;rebuild(true);syncCast();status('Зурагтай 3D дүр бэлэн. Өнцгийг эргүүлж шалгаад GLB татна уу.')}catch(e){status('Дүр үүсгэж чадсангүй: '+e.message,true)}
};
for(let b of document.querySelectorAll('.angle'))b.addEventListener('click',()=>{yaw=Number(b.dataset.yaw);render()});
const viewport=$('viewport');viewport.addEventListener('pointerdown',e=>{drag={x:e.clientX,yaw};viewport.setPointerCapture(e.pointerId)});viewport.addEventListener('pointermove',e=>{if(drag){yaw=drag.yaw+(e.clientX-drag.x)*.65;render()}});
for(let evt of ['pointerup','pointercancel','lostpointercapture'])viewport.addEventListener(evt,()=>{drag=null});
function saveBlob(blob,name){let url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000)}
function blobCanvas(canvas,type='image/png'){return new Promise((resolve,reject)=>canvas.toBlob(b=>b?resolve(b):reject(Error('Зураг хөрвүүлэх боломжгүй.')),type))}
async function glb(parts,c){
 // Valid glTF 2.0 buffer layout. All exported objects have separate meshes/nodes.
 const j={asset:{version:'2.0',generator:'MY STORY AI local procedural photo character pilot'},scene:0,scenes:[{nodes:[0]}],nodes:[{name:'MyStoryCharacter',children:[]}],meshes:[],materials:[],accessors:[],bufferViews:[],buffers:[{byteLength:0}],extras:{role_id:c.role,photo_texture:!!c.texture,rigged:false}};
 const chunks=[];let size=0;
 function put(data,target){let pad=(4-size%4)%4;if(pad){chunks.push(new Uint8Array(pad));size+=pad}let a=data instanceof Uint8Array?data:new Uint8Array(data.buffer,data.byteOffset,data.byteLength),o={buffer:0,byteOffset:size,byteLength:a.byteLength};if(target)o.target=target;let idx=j.bufferViews.push(o)-1;chunks.push(a);size+=a.byteLength;return idx}
 function access(data,type,component,count,target,bounds=false){const out={bufferView:put(data,target),componentType:component,count,type};if(bounds){let mins=[Infinity,Infinity,Infinity],maxs=[-Infinity,-Infinity,-Infinity];for(let i=0;i<data.length;i++){let k=i%3;mins[k]=Math.min(mins[k],data[i]);maxs[k]=Math.max(maxs[k],data[i])}out.min=mins;out.max=maxs}return j.accessors.push(out)-1}
 let imageIndex=null;
 if(c.texture){let png=new Uint8Array(await (await blobCanvas(c.texture)).arrayBuffer());j.images=[{bufferView:put(png),mimeType:'image/png'}];j.samplers=[{magFilter:9729,minFilter:9729,wrapS:33071,wrapT:33071}];j.textures=[{source:0,sampler:0}];imageIndex=0}
 const materials=new Map();
 for(let p of parts.filter(p=>!p.stage)){
   const key=p.tex?'face-texture':p.color.join(',');
   if(!materials.has(key)){let m={name:key,pbrMetallicRoughness:{baseColorFactor:p.color,metallicFactor:0,roughnessFactor:.83},doubleSided:true};if(p.tex){m.pbrMetallicRoughness.baseColorTexture={index:imageIndex};m.alphaMode='BLEND'}materials.set(key,j.materials.push(m)-1)}
   let attrs={POSITION:access(p.p,'VEC3',5126,p.p.length/3,34962,true),NORMAL:access(p.n,'VEC3',5126,p.n.length/3,34962),TEXCOORD_0:access(p.uv,'VEC2',5126,p.uv.length/2,34962)};
   let i=access(p.i,'SCALAR',5123,p.i.length,34963),mi=j.meshes.push({name:p.name,primitives:[{attributes:attrs,indices:i,material:materials.get(key)}]})-1;
   let ni=j.nodes.push({name:p.name,translation:p.center,mesh:mi})-1;j.nodes[0].children.push(ni)
 }
 let end=(4-size%4)%4;if(end){chunks.push(new Uint8Array(end));size+=end}j.buffers[0].byteLength=size;
 let json=new TextEncoder().encode(JSON.stringify(j)),jp=(4-json.length%4)%4,jLen=json.length+jp;
 let header=new ArrayBuffer(20),hv=new DataView(header);hv.setUint32(0,0x46546c67,true);hv.setUint32(4,2,true);hv.setUint32(8,12+8+jLen+8+size,true);hv.setUint32(12,jLen,true);hv.setUint32(16,0x4e4f534a,true);
 let bh=new Uint8Array(8),bv=new DataView(bh.buffer);bv.setUint32(0,size,true);bv.setUint32(4,0x004e4942,true);
 return new Blob([header,json,new Uint8Array(jp).fill(32),bh,...chunks],{type:'model/gltf-binary'})
}
$('exportGLB').onclick=async()=>{let c=current();if(!ready(c))return;
 let b=$('exportGLB'),ticket=buildSerial;b.disabled=true;try{let out=await glb(model,c);if(ticket!==buildSerial||current()!==c||!ready(c))return;saveBlob(out,'my-story-'+c.role+'.glb');status('GLB файл бэлэн. Зурагтай бол хувийн файл болгон хадгална уу.')}catch(e){status(e.message,true)}finally{b.disabled=!ready(current())}};
$('exportPNG').onclick=async()=>{if(!gl||!ready(current()))return;let c=current(),ticket=buildSerial;render();try{let out=await blobCanvas(viewport);if(ticket!==buildSerial||current()!==c||!ready(c))return;saveBlob(out,'my-story-'+c.role+'.png');status('PNG зураг бэлэн.')}catch(e){status(e.message,true)}};
window.addEventListener('pagehide',()=>{++buildSerial;for(let c of cast)wipeOne(c);releaseBuffers()});
try{initGL()}catch(e){gl=null;$('webglError').hidden=false;$('webglError').textContent=e.message}
loadForm();rebuild(true)
})();
