"""Build an offline review screen for one private draft without embedding the movie."""
import argparse
import html
import json
import hashlib
from pathlib import Path

TEMPLATE = """<!doctype html>
<html lang="mn"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; media-src blob:; connect-src 'none'; base-uri 'none'; form-action 'none'">
<title>My Story · Ярианы шалгалт</title>
<style>
*{box-sizing:border-box}body{margin:auto;max-width:1320px;padding:3vw;background:#f6f2ea;color:#1f3838;font:16px/1.5 system-ui,sans-serif}
header,.bar{display:flex;align-items:center;justify-content:space-between;flex-wrap:wrap;gap:10px}header{border-bottom:1px solid #bfc9c4;padding:0 0 16px}
header strong{font:700 25px Georgia;color:#20685e}h1{font-size:clamp(24px,3vw,40px);letter-spacing:-.03em;margin:22px 0 6px}
p{margin:6px 0 18px}small{color:#4b6560}button,select,label.pick{font:inherit;background:#fffdf9;color:inherit;border:1px solid #adc0b8;border-radius:12px;padding:10px 14px;cursor:pointer}
button:hover,select:hover,.pick:hover{border-color:#175e54}button:focus-visible,select:focus-visible,.pick:focus-within{outline:3px solid #df9929}
.pick input{width:1px;height:1px;position:absolute;opacity:0}label.pick,button.primary{color:white;background:#155e55}
main{display:grid;grid-template-columns:minmax(0,1.55fr) minmax(300px,1fr);gap:24px;margin-top:14px}
video{width:100%;display:block;aspect-ratio:16/9;background:#122525;border-radius:18px;margin-bottom:15px}
aside{display:grid;gap:8px;max-height:72vh;overflow:auto;align-content:start;padding:3px}
.line{text-align:left;display:grid;grid-template-columns:55px 1fr;gap:4px 12px;padding:13px}
.line span{grid-column:2}.line time{font-variant-numeric:tabular-nums;color:#59736c}
.line[aria-current=true]{background:#d4ebe1;border-color:#176457}.line[data-mark=bad]{border-left:5px solid #b34923}
.line[data-mark=ok]{border-left:5px solid #21816a}
#status{min-height:24px;color:#745220}#caption{min-height:64px;font-size:19px;margin:18px 0 8px}
footer{margin-top:22px;border-top:1px solid #bfc9c4;padding-top:15px}
@media(max-width:800px){main{display:block}section+section{margin-top:24px}aside{margin-top:16px;max-height:50vh}.bar{justify-content:flex-start}button,select,label.pick{font-size:14px}#caption{font-size:16px}}
#scenes{padding:12px 0;border-top:1px solid #c5cdc4;margin-top:14px}
#scenes select{max-width:100%;min-width:0}
#pins{display:flex;gap:6px;flex-wrap:wrap;margin-top:10px;max-height:138px;overflow:auto}
#pins button{font-size:14px;padding:7px}
#pinCount{font-weight:600}
#sceneTitle{display:block;font-weight:600;margin-bottom:8px}
</style>
<header><strong>My Story</strong><small>Хувийн ноорог · 24 кадр/с</small><label class="pick">Кино сонгох<input id="open" type="file" accept="video/mp4"></label></header>
<h1>Яриа ба амны хөдөлгөөн</h1>
<p id="status" role="status">__FILE__ файлыг сонгоно уу. Бичлэг зөвхөн таны төхөөрөмж дээр нээгдэнэ.</p>
<main><section>
<video id="film" controls playsinline preload="metadata"></video>
<div class="bar"><button id="all">Эхнээс үзэх</button><button id="again">Мөр давтах</button><select id="speed" aria-label="Хурд"><option value="1">1× хурд</option><option value=".75">0.75× хурд</option><option value=".5">0.5× хурд</option></select></div>
<div class="bar" style="margin-top:12px"><button id="prevFrame" aria-label="Өмнөх кадр">−1 кадр</button><small id="frameNo" style="font-variant-numeric:tabular-nums">Кадр сонгох</small><button id="nextFrame" aria-label="Дараагийн кадр">+1 кадр</button></div>
<div id="scenes" hidden>
<label id="sceneTitle" for="jump">Үзэгдэл сонгох</label>
<div class="bar"><select id="jump"></select><button id="jumpStart">Эхэнд очих</button></div>
<div class="bar" style="margin-top:10px">
<select id="kind" aria-label="Засах зүйл"><option value="pose">Гар, тэврэлт</option><option value="step">Хөлийн тулалт</option><option value="eyes">Харц, нүүр</option><option value="camera">Камер</option><option value="speech">Дуу, дуудлага</option><option value="sync">Амны хөдөлгөөн</option></select>
<button id="pin">Кадр тэмдэглэх</button></div>
<div class="bar" style="margin-top:10px"><small id="pinCount"></small><button id="unpin">Энэ тэмдэглэгээг арилгах</button></div>
<div id="pins"></div></div>
<div id="caption" aria-live="polite"></div>
<div class="bar"><button id="ok">Таарсан</button><button id="bad">Засах</button><button id="clear">Тэмдэглэгээ арилгах</button></div>
</section>
<section><div class="bar"><b id="count"></b><select id="role" aria-label="Дүр"><option value="">Бүх дүр</option><option value="girl">Мөнхнаран</option><option value="mother">Ээж</option><option value="rabbit">Туулай</option></select></div><aside id="rows" aria-label="Ярианы мөрүүд"></aside></section></main>
<footer class="bar"><small>Тэмдэглэгээгээ татаж аваад дараа нь энэ кинотой хамт нээж үргэлжлүүлээрэй.</small><label class="pick">Дүнг нээх<input id="restore" type="file" accept=".json,application/json"></label><button id="next">Дараагийн шалгаагүй мөр</button><button class="primary" id="save">Дүнг татах</button></footer>
<script>
'use strict'
const $=id=>document.getElementById(id), v=$('film'), data=__DATA__, names={girl:'Мөнхнаран',mother:'Ээж',rabbit:'Туулай'}
const marks={}, flagged={}, nodes=[]
let active=-1, stop=null, objectURL=null, ready=false, seq=0, last=0
function select(i){
 active=i
 if(i>=0)last=i
 nodes.forEach((el,k)=>el.setAttribute('aria-current',String(k===i)))
 $('caption').textContent=i<0?'':names[data.lines[i].role]+' · '+data.lines[i].text
}
function show(){
 $('count').textContent=Object.keys(marks).length+' / '+nodes.length+' шалгасан'
 nodes.forEach((el,i)=>{
 const l=data.lines[i]
 el.style.display=$('role').value && l.role!==$('role').value?'none':'grid'
 el.dataset.mark=marks[i]||''
 el.querySelector('b').textContent=names[l.role]+(marks[i]==='ok'?' · Таарсан':marks[i]==='bad'?' · Засах'+(flagged[i]?' #'+flagged[i]:''):'')
 })
}
async function play(i){
 if(!ready){$('status').textContent='Эхлээд тохирох MP4 файлаа сонгоно уу.';return}
 v.pause();stop=null;select(i)
 v.currentTime=i<0?0:data.lines[i].start/24
 stop=i<0?null:(data.lines[i].start+data.lines[i].frames)/24
 try{await v.play()}catch(e){if(e.name!=='AbortError')$('status').textContent='Тоглуулах товчийг дарна уу.'}
}
data.lines.forEach((l,i)=>{
 const el=document.createElement('button');el.className='line'
 const t=document.createElement('time');t.textContent=new Date(l.start*1000/24).toISOString().slice(14,19)
 const b=document.createElement('b'), span=document.createElement('span');span.textContent=l.text
 el.append(t,b,span);el.onclick=()=>play(i);nodes.push(el);$('rows').append(el)
})
const frame=()=>Math.min(data.frames-1,Math.max(0,Math.floor(v.currentTime*24+.00001)))
const pins=new Map(),kinds=new Map(Array.from($('kind').options,o=>[o.value,o.text]))
const sceneAt=n=>data.scenes.find(s=>s.start<=n && n<s.end)
const keyFor=p=>p.frame_1based+'-'+p.kind
function seekTo(n){
 if(!ready)return
 v.pause();stop=null;v.currentTime=(n+.5)/24;updateFrame()
}
function showPins(){
 $('pinCount').textContent='Засахаар тэмдэглэсэн · '+pins.size
 $('pins').replaceChildren()
 for(const p of Array.from(pins.values()).sort((a,b)=>a.frame_1based-b.frame_1based)){
  const b=document.createElement('button')
  b.textContent='#'+p.frame_1based+' · '+kinds.get(p.kind)
  b.onclick=()=>{$('kind').value=p.kind;seekTo(p.frame_1based-1)}
  $('pins').append(b)
 }
}
if(data.scenes.length){
 $('scenes').hidden=false
 for(const s of data.scenes)$('jump').add(new Option(s.id+' · '+s.title,s.start))
 $('jumpStart').onclick=()=>seekTo(Number($('jump').value))
 $('jump').onchange=$('jumpStart').onclick
 $('pin').onclick=()=>{
  if(!ready)return
  v.pause()
  const n=frame(),p={shot:sceneAt(n).id,frame_1based:n+1,kind:$('kind').value}
  if(pins.size>=250){$('status').textContent='250 тэмдэглэгээгээ татаж хадгална уу.';return}
  pins.set(keyFor(p),p);showPins()
 }
 $('unpin').onclick=()=>{
  if(!ready)return
  pins.delete((frame()+1)+'-'+$('kind').value);showPins()
 }
 showPins()
}
function updateFrame(){
 const n=frame()
 if(data.scenes.length && document.activeElement!==$('jump'))$('jump').value=sceneAt(n).start
 $('frameNo').textContent='Кадр '+(n+1)+' / '+data.frames
 if(v.paused && stop===null){
  const i=data.lines.findIndex(l=>l.start<=n&&n<l.start+l.frames)
  if(i!==active)select(i)
 }
}
function step(delta){
 if(!ready)return
 v.pause();stop=null
 const n=Math.min(data.frames-1,Math.max(0,frame()+delta))
 v.currentTime=(n+.5)/24
 updateFrame()
}
$('prevFrame').onclick=()=>step(-1)
$('nextFrame').onclick=()=>step(1)
v.onseeked=()=>{if(ready)updateFrame()}
function tick(){
 if(ready&&!v.paused)updateFrame()
 if(ready&&!v.paused){
 const f=v.currentTime*24
 if(stop!==null&&v.currentTime>=stop){v.pause();v.currentTime=stop-.5/24;stop=null}
 else if(stop===null){const k=data.lines.findIndex(l=>l.start<=f&&f<l.start+l.frames);if(k!==active)select(k)}
 }
 requestAnimationFrame(tick)
}
$('open').onchange=async e=>{
 const f=e.target.files[0];if(!f)return
 const ticket=++seq
 ready=false;stop=null;v.pause();select(-1);$('frameNo').textContent='Кадр сонгох'
 if(objectURL)URL.revokeObjectURL(objectURL)
 v.removeAttribute('src');v.load()
 if(f.size!==data.size){$('status').textContent='Файлын хэмжээ зөрж байна.';return}
 $('status').textContent='Бичлэгийг шалгаж байна…'
 try{
 const hash=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',await f.arrayBuffer())),x=>x.toString(16).padStart(2,'0')).join('')
 if(ticket!==seq)return
 if(hash!==data.sha){$('status').textContent='Киноны хувилбар таарахгүй байна.';return}
 objectURL=URL.createObjectURL(f);v.src=objectURL
 }catch{$('status').textContent='Файл шалгах боломжгүй байна. Chrome эсвэл Edge дээр нээнэ үү.'}
}
v.onseeking=()=>{
 if(stop!==null && active>=0 && (v.currentTime< data.lines[active].start/24-.02 || v.currentTime>=stop))stop=null
}
v.onloadedmetadata=()=>{ready=Math.abs(v.duration-data.frames/24)<.05;v.playbackRate=Number($('speed').value);$('status').textContent=ready?'Бэлэн. Мөр сонгож тоглуулаад тэмдэглэнэ үү.':'Киноны хугацаа зөрж байна.'}
v.onerror=()=>{ready=false;$('status').textContent='Энэ төхөөрөмж дээр бичлэг нээгдсэнгүй.'}
$('speed').onchange=()=>v.playbackRate=Number($('speed').value)
$('all').onclick=()=>play(-1);$('again').onclick=()=>play(active<0?last:active)
$('role').onchange=show
for(const mark of ['ok','bad','clear'])$(mark).onclick=()=>{
 if(!ready||active<0)return
 if(mark==='bad'){
  v.pause()
  const l=data.lines[active]
  flagged[active]=Math.max(l.start,Math.min(frame(),l.start+l.frames-1))+1
 }else delete flagged[active]
 if(mark==='clear')delete marks[active];else marks[active]=mark
 show()
}
$('next').onclick=()=>{
 for(let n=1;n<=nodes.length;n++){
  const i=(active+n)%nodes.length
  if(!marks[i] && nodes[i].style.display!=='none'){
   nodes[i].scrollIntoView({block:'nearest'});play(i);return
  }
 }
 $('status').textContent='Сонгосон дүрийн бүх мөрийг тэмдэглэсэн байна.'
}
$('restore').onchange=async e=>{
 const file=e.target.files[0];e.target.value=''
 if(!file)return
 if(!ready){$('status').textContent='Эхлээд кино сонгоно уу.';return}
 const ticket=seq
 try{
  if(file.size>65536)throw Error()
  const report=JSON.parse(await file.text())
  if(ticket!==seq||!ready)return
  if(report.schema!==1||report.release_allowed!==false||report.movie_sha256!==data.sha||
     !Array.isArray(report.results)||report.results.length!==nodes.length)throw Error()
  const updated={}, frames={}
  report.results.forEach((r,i)=>{
   if(r.line!==data.lines[i].line||r.role!==data.lines[i].role||
      !['ok','bad','unchecked'].includes(r.review))throw Error()
   if(r.frame_1based!==undefined){
    const l=data.lines[i],n=r.frame_1based
    if(r.review!=='bad'||!Number.isInteger(n)||n<=l.start||n>l.start+l.frames||
       (flagged[i]&&flagged[i]!==n))throw Error()
    frames[i]=n
   }
   if(r.review==='unchecked')return
   if(marks[i] && marks[i]!==r.review)throw Error()
   updated[i]=r.review
  })
  const combined=new Map(pins)
  const issues=report.issues===undefined?[]:report.issues
  if(!Array.isArray(issues)||issues.length>250)throw Error()
  for(const p of issues){
   const n=p.frame_1based
   if(!Number.isInteger(n)||!kinds.has(p.kind)||!Number.isInteger(p.shot)||sceneAt(n-1)?.id!==p.shot)throw Error()
   combined.set(keyFor(p),{frame_1based:n,shot:p.shot,kind:p.kind})
  }
  if(combined.size>250)throw Error()
  for(const [k,p] of combined)pins.set(k,p)
  showPins()
  Object.assign(marks,updated);Object.assign(flagged,frames);show()
  $('status').textContent='Тэмдэглэгээг сэргээсэн. Үргэлжлүүлж болно.'
 }catch{
  $('status').textContent='Дүн таарахгүй эсвэл зөрчилтэй байна. Тэмдэглэгээг өөрчлөөгүй.'
 }
}
$('save').onclick=()=>{
 const report={schema:1,release_allowed:false,movie_sha256:data.sha,issues:Array.from(pins.values()),results:data.lines.map((l,i)=>({line:l.line,role:l.role,review:marks[i]||'unchecked',frame_1based:flagged[i]}))}
 const a=document.createElement('a');a.download='MyStory-review.json';a.href=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:'application/json'}));a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)
}
show();tick()
</script></html>"""


SCENES=dict(intro='Эхлэл',want='Хүсэл',wrong='Андуурал',confused='Ээжийн асуулт',
    rabbit_arrives='Туулай ирлээ',guess='Таавар',hug_rabbit='Туулайг тэврэх',
    breathe_ask='Хүслээ хэлэх',handoff='Бөмбөг өгөх',walk='Гал тогоонд',
    wait_play='Хүлээж тоглох',bedtime='Унтахын өмнө',hug_mother='Ээжийг тэврэх',ending='Төгсгөл')


def scene_index(source,receipt,lines):
    if source is None:
        return []
    from film24_dialogue import assemble
    plan=json.loads((source/'plan.json').read_bytes())
    if assemble(plan,lines,source/'voices')[2]!=receipt:
        raise ValueError('scene timing does not match audio receipt')
    offset=0
    result=[]
    for scene in plan['shots']:
        end=offset+scene['frames']
        result.append(dict(id=scene['id'],title=SCENES[scene['action']],start=offset,end=end))
        offset=end
    return result


def render(movie, receipt, lines,source=None):
    if receipt['fps'] != 24 or receipt['release_allowed'] is not False or len(lines) != len(receipt['lines']):
        raise ValueError('not a 24 fps review draft')
    entries = []
    for slot, line in zip(receipt['lines'], lines):
        if slot['role'] != line['role'] or slot['line'] != line['id']:
            raise ValueError('cast mismatch')
        entries.append(dict(line=line['id'], role=line['role'], text=line['text'],
                            start=slot['start'], frames=slot['frames']))
    data = dict(sha=hashlib.sha256(movie.read_bytes()).hexdigest(),
                size=movie.stat().st_size,frames=receipt['frames'],lines=entries,scenes=scene_index(source,receipt,lines))
    return TEMPLATE.replace('__FILE__', html.escape(movie.name)).replace('__DATA__',
        json.dumps(data,ensure_ascii=False).replace('<', r'\u003c'))


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    for arg in ('movie','receipt','lines','output'):
        ap.add_argument(arg,type=Path)
    ap.add_argument('--source',type=Path)
    a=ap.parse_args()
    page=render(a.movie,json.loads(a.receipt.read_bytes()),json.loads(a.lines.read_bytes()),a.source)
    with a.output.open('x',encoding='utf8') as f:
        f.write(page)

