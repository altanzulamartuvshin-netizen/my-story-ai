// This is an executable JS UI contract test, not a browser, AI or visual test.
import assert from 'node:assert/strict';
import vm from 'node:vm';
import fs from 'node:fs';
import {randomUUID} from 'node:crypto';
import test from 'node:test';
const source=fs.readFileSync(new URL('../static/site.js',import.meta.url),'utf8').replace(/\nboot\(\);\s*$/,'\n');
class Element {
  constructor(tag){this.tagName=tag.toUpperCase();this.children=[];this.value='';this.checked=false;this.disabled=false;this.textContent='';this.dataset={};this.classList={add(){},remove(){},toggle(){},contains(){return false;}};}
  append(...xs){for(const x of xs){this.children.push(x);if(this.tagName==='SELECT'&&this.children.length===1)this.value=x.value;}}
  prepend(...xs){this.children.unshift(...xs);}
  replaceChildren(...xs){this.children=[];this.append(...xs);}
  get options(){return this.children.filter(x=>x.tagName==='OPTION');}
  setAttribute(){}
  addEventListener(){}
}
const baseHealth={live_ready:false,local_qwen_ready:false,local_flux_ready:false,real_local_ready:false};
const child={id:'a'.repeat(32),nickname:'Synthetic',age:3,photos:[{id:'ref'}],questionnaire:{profile_mode:'photo',fictional:true,answers:{interest:'art'}},recommendation:{}};
const topic={topic_id:'TEST-TOPIC',name:'Test',objective:'test',story_rule:'test',visual_rule:'test',review_status:'NOT_REVIEWED',source_ids:['s1']};
const ideas=[0,1,2].map(id=>({id,title:'Idea '+id,summary:'Synthetic',source_ids:['s1']}));
function setup(h=baseHealth){
  const els=new Map(),calls=[];const ctx=vm.createContext({document:{createElement:t=>new Element(t),getElementById:id=>{if(!els.has(id))els.set(id,new Element('div'));return els.get(id);}},window:{addEventListener(){}},location:{hash:'#/create'},crypto:{randomUUID},confirm:()=>true,clearTimeout(){},setTimeout(){},console});
  vm.runInContext(source,ctx);
  ctx.testHealth={...h};ctx.testCalls=calls;ctx.testMe={role:'customer',id:'user'};
  ctx.testApi=async(path,b)=>{calls.push({path,b: b===undefined?undefined:JSON.parse(JSON.stringify(b))});if(path==='/health')return ctx.testHealth;if(path.startsWith('/topics?'))return {topics:[topic],sources:[]};if(path.endsWith('/live-ideas'))return {draft_id:'draft-1',ideas};if(path.endsWith('/ideas'))return ideas;if(path==='/orders'&&b)return {id:'order-1',state:'PHOTO_UPLOADED'};if(path==='/children'&&!b)return [];if(path==='/children'&&b)return {id:'new-child'};if(path.includes('/job')||path.includes('/action'))return {};if(path==='/payments/providers')return {providers:{}};if(path.endsWith('/invoice'))return [];throw Error('unexpected '+path);};
  vm.runInContext('health=testHealth;me=testMe;api=testApi;render=async()=>{};',ctx);
  return {ctx,calls,els,call:(s,vars={})=>{Object.assign(ctx,vars);return vm.runInContext(s,ctx);}};
}
function all(e,p){return [ ...(p(e)?[e]:[]),...e.children.flatMap(x=>all(x,p)) ];}
const id=(e,k)=>all(e,x=>x.id===k)[0];const button=(e,t)=>all(e,x=>x.tagName==='BUTTON'&&x.textContent===t)[0];
async function click(e){assert(e,'button exists');await e.onclick({});}
function normalize(x){return JSON.parse(JSON.stringify(x));}
async function panel(r,c=child){return r.call('ideaPanel(testChild)',{testChild:c});}
function ready(h){return {...baseHealth,...h};}

test('Mode matrix: no fixture for photo, no cloud for real, local requires readiness',()=>{
 const r=setup(); const cases=[
 [child,baseHealth,[]], [child,ready({live_ready:true}),['FREE_CF_BOOK']],
 [child,ready({local_qwen_ready:true,local_flux_ready:true}),['LOCAL_QWEN','LOCAL_FLUX']],
 [{...child,questionnaire:{profile_mode:'photo',fictional:false}},ready({live_ready:true,local_qwen_ready:true}),[]],
 [{...child,questionnaire:{profile_mode:'photo',fictional:false}},ready({live_ready:true,real_local_ready:true}),['LOCAL_QWEN']],
 [{...child,questionnaire:{profile_mode:'description',fictional:false}},ready({real_local_ready:true}),[]],
 [{...child,questionnaire:{profile_mode:'description',fictional:true}},baseHealth,['DEMO_FIXTURE']]];
 for(const [c,h,expected] of cases)assert.deepEqual(normalize(r.call('productionModes(tc,th)',{tc:c,th:h})),expected);
});
test('Blocked photo profile sends no draft or order request',async()=>{const r=setup();const p=await panel(r);await click(id(p,'generateIdeas'));assert(!r.calls.some(x=>x.path.endsWith('/ideas')||x.path.endsWith('/live-ideas')||x.path==='/orders'));assert.match(r.els.get('message').textContent,/BLOCKED/);});
test('Cloud mode needs explicit consent and real references before sending a draft',async()=>{const r=setup(ready({live_ready:true}));let p=await panel(r);id(p,'productionMode').value='FREE_CF_BOOK';await click(id(p,'generateIdeas'));assert(!r.calls.some(x=>x.path.endsWith('/live-ideas')));p=await panel(r,{...child,photos:[]});id(p,'productionMode').value='FREE_CF_BOOK';id(p,'productionConsent').checked=true;await click(id(p,'generateIdeas'));assert(!r.calls.some(x=>x.path.endsWith('/live-ideas')));});
test('Cloud consented flow requests AI ideas, uses exact selected topic and draft, queues AI styles',async()=>{const r=setup(ready({live_ready:true}));const p=await panel(r);id(p,'productionMode').value='FREE_CF_BOOK';id(p,'productionConsent').checked=true;await click(id(p,'generateIdeas'));const d=r.calls.find(x=>x.path.endsWith('/live-ideas'));assert.deepEqual(d.b,{topic_id:topic.topic_id,interest:'art',external_consent:true,confirm_api_calls:true});const choice=button(p,'Энэ санааг сонгох');await click(choice);const o=r.calls.find(x=>x.path==='/orders');assert.equal(o.b.draft_id,'draft-1');assert.equal(o.b.mode,'FREE_CF_BOOK');assert.equal(o.b.topic_id,topic.topic_id);assert.equal(o.b.confirm_api_calls,true);assert.match(o.b.idempotency,/^[a-f0-9]{32}$/);assert.deepEqual(r.calls.find(x=>x.path.endsWith('/job')).b,{action:'styles',confirm_api_calls:true});await click(choice);assert.equal(r.calls.filter(x=>x.path==='/orders')[1].b.idempotency,o.b.idempotency);});
test('Real local mode does not send cloud consent or live-text requests',async()=>{const r=setup(ready({live_ready:true,local_qwen_ready:true,real_local_ready:true}));const p=await panel(r,{...child,questionnaire:{...child.questionnaire,fictional:false}});assert.deepEqual(id(p,'productionMode').options.map(o=>o.value),['','LOCAL_QWEN']);id(p,'productionMode').value='LOCAL_QWEN';id(p,'productionConsent').checked=true;await click(id(p,'generateIdeas'));await click(button(p,'Энэ санааг сонгох'));assert(!r.calls.some(x=>x.path.endsWith('/live-ideas')));const o=r.calls.find(x=>x.path==='/orders');assert.equal(o.b.mode,'LOCAL_QWEN');assert.equal(o.b.external_consent,false);assert.equal(o.b.draft_id,null);});
test('Stale selection and withdrawn provider readiness cannot queue a live order',async()=>{const r=setup(ready({live_ready:true}));const p=await panel(r);id(p,'productionMode').value='FREE_CF_BOOK';id(p,'productionConsent').checked=true;await click(id(p,'generateIdeas'));const choice=button(p,'Энэ санааг сонгох');id(p,'productionMode').onchange();await click(choice);assert(!r.calls.some(x=>x.path==='/orders'));id(p,'productionConsent').checked=true;await click(id(p,'generateIdeas'));r.ctx.testHealth=baseHealth;await click(button(p,'Энэ санааг сонгох'));assert(!r.calls.some(x=>x.path==='/orders'));});
test('Stored style previews are actual order assets even when provider is now unavailable',async()=>{const r=setup();const order={id:'order-1',title:'test',state:'STYLE_PREVIEW',mode:'LOCAL_QWEN',assets:['styleA','styleB','styleC'],payment_state:'UNPAID',job:null};let p=await r.call('orderCard(order)',{order});assert.deepEqual(all(p,x=>x.tagName==='IMG').map(x=>x.src),['/api/orders/order-1/asset/styleA','/api/orders/order-1/asset/styleB','/api/orders/order-1/asset/styleC']);assert(all(p,x=>x.tagName==='IMG').every(x=>x.alt.includes('AI ноорог')));p=await r.call('orderCard(order)',{order:{...order,assets:['styleA','styleB']}});assert(!button(p,'Сонгох A'));});
test('Strict master approval requires each actual operator checkbox and sheet approval',async()=>{const r=setup();const p=r.call('previewApproval(order)',{order:{id:'order-1',mode:'LOCAL_QWEN',strict_character:true,revision:3}});await click(button(p,'Мастер дүр ба загварыг батлах'));assert(!r.calls.some(x=>x.path.endsWith('/action')));const checks=all(p,x=>x.type==='checkbox');assert.equal(checks.length,5);for(const c of checks)c.checked=true;await click(button(p,'Мастер дүр ба загварыг батлах'));assert.deepEqual(r.calls.find(x=>x.path.endsWith('/action')).b,{action:'approve',approve:true,revision:3,preview_review:{source_match:true,same_character:true,safe:true,story_sample:true},sheet_review:true});});
test('Canceled AI confirmation sends no job',async()=>{const r=setup();r.ctx.confirm=()=>false;await r.call('job(order,"build")',{order:{id:'order-1',mode:'FREE_CF_BOOK'}});assert.equal(r.calls.length,0);});
test('Profile form refuses implicit fictional classification and blocks real profile without local gate',async()=>{const r=setup();const p=await r.call('createView()');id(p,'nickname').value='Synthetic';id(p,'consent').checked=id(p,'localConsent').checked=true;await click(button(p,'Мэдээлэл хадгалах'));assert(!r.calls.some(x=>x.path==='/children'&&x.b));assert.equal(id(p,'subjectType').options[2].disabled,true);id(p,'subjectType').value='real';id(p,'profileMode').value='photo';await click(button(p,'Мэдээлэл хадгалах'));assert(!r.calls.some(x=>x.path==='/children'&&x.b));id(p,'subjectType').value='synthetic';await click(button(p,'Мэдээлэл хадгалах'));assert.equal(r.calls.find(x=>x.path==='/children'&&x.b).b.fictional,true);});

test('Library print download matches extended-book server approval gate',()=>{
 const r=setup();
 const o={state:'READY',payment_state:'SANDBOX_PAID',plan:{pages:Array(12).fill({})},print_preflight:{preflight_pass:true,printer_validated:false}};
 const allowed=x=>r.call('customerPrintAvailable(order)',{order:x});
 assert.equal(allowed(o),false);
 assert.equal(allowed({...o,print_preflight:{preflight_pass:true,printer_validated:true}}),true);
 assert.equal(allowed({...o,plan:{pages:Array(9).fill({})}}),true);
 assert.equal(allowed({...o,payment_state:'REFUNDED'}),false);
 assert.equal(allowed({...o,state:'BOOK_REVIEW'}),false);
 assert.equal(allowed({...o,plan:{pages:Array(9).fill({})},print_preflight:{preflight_pass:false}}),false);
 assert.equal(allowed({...o,plan:null}),false);
});

test('Technical print proof is distinct from certified print approval',()=>{
 const r=setup();
 const o={state:'READY',payment_state:'SANDBOX_PAID',plan:{pages:Array(12).fill({})},print_preflight:{preflight_pass:true,dpi_ok:true,printer_validated:false}};
 const allowed=x=>r.call('customerTechnicalPrintAvailable(order)',{order:x});
 assert.equal(allowed(o),true);
 assert.equal(r.call('customerPrintAvailable(order)',{order:o}),false);
 for(const state of ['UNPAID','OPEN','REFUNDED'])assert.equal(allowed({...o,payment_state:state}),false);
 assert.equal(allowed({...o,state:'BOOK_REVIEW'}),false);
 assert.equal(allowed({...o,print_preflight:{preflight_pass:true,dpi_ok:false}}),false);
 assert.equal(allowed({...o,print_preflight:null}),false);
});

test('Supporting cast intake persists one role and keeps personalized generation blocked',async()=>{
 const r=setup();const p=await r.call('createView()');id(p,'nickname').value='Synthetic';id(p,'subjectType').value='synthetic';id(p,'profileMode').value='description';id(p,'pageCount').value='13';id(p,'consent').checked=id(p,'localConsent').checked=true;
 id(p,'companionKind').value='general';id(p,'companionKind').onchange();id(p,'companionRole').value='cat';id(p,'companionName').value='Mii';
 await click(button(p,'Мэдээлэл хадгалах'));
 assert.deepEqual(r.calls.find(x=>x.path==='/children'&&x.b).b.questionnaire.companion,{kind:'general',role:'cat',nickname:'Mii',look:''});
 const make=kind=>({...child,photos:[],questionnaire:{profile_mode:'description',fictional:true,answers:{pages:13,companion:{kind,role:'cat'}}}});
 const h=ready({live_ready:true,local_qwen_ready:true,local_flux_ready:true});
 assert.deepEqual(normalize(r.call('productionModes(tc,th)',{tc:make('general'),th:h})),['DEMO_FIXTURE']);
 assert.deepEqual(normalize(r.call('productionModes(tc,th)',{tc:make('personalized'),th:h})),[]);
 const blocked=await panel(r,make('personalized'));await click(id(blocked,'generateIdeas'));
 assert(!r.calls.some(x=>x.path.endsWith('/live-ideas')||x.path==='/orders'));
});

test('Ready book requires payment; retention dates remain non-destructive proposals',()=>{
 const r=setup();const allowed=payment_state=>r.call('customerBookAvailable(order)',{order:{state:'READY',payment_state}});
 for(const state of ['PAID','SANDBOX_PAID','PILOT_AUTHORIZED','REFUND_REQUESTED'])assert.equal(allowed(state),true);
 for(const state of ['UNPAID','OPEN','REFUNDED'])assert.equal(allowed(state),false);
 const note=r.call('retentionNote(info)',{info:{book_review_at:1702592000,source_review_at:1700604800,book_review_due:true,source_review_due:true,auto_delete:false}});
 assert(all(note,x=>x.textContent.includes('автоматаар устгахгүй')).length>0);
 assert(all(note,x=>x.textContent.includes('хянах хугацаа болсон')).length>0);
});

test('Extended cloud mode needs separate readiness and a fictional description',()=>{
 const r=setup();const c={...child,photos:[],questionnaire:{profile_mode:'description',fictional:true,answers:{pages:13,hair_color:'brown'}}};
 const modes=(tc,th)=>normalize(r.call('productionModes(tc,th)',{tc,th}));
 assert.deepEqual(modes(c,ready({live_ready:true})),['DEMO_FIXTURE']);
 assert.deepEqual(modes(c,ready({live_ready:true,extended_cloud_ready:true,description_only:true})),['DEMO_FIXTURE','FREE_CF_BOOK']);
 assert.deepEqual(modes({...c,questionnaire:{...c.questionnaire,answers:{pages:13}}},ready({live_ready:true,extended_cloud_ready:true})),['DEMO_FIXTURE']);
 assert.deepEqual(modes({...c,questionnaire:{...c.questionnaire,profile_mode:'photo'}},ready({live_ready:true,extended_cloud_ready:true,description_only:true})),[]);
});

test('Own manuscript stays local and Cloudflare requires separate storyboard consent',async()=>{
 const r=setup(ready({live_ready:true,extended_cloud_ready:true,local_qwen_ready:true}));
 const c={...child,photos:[],questionnaire:{profile_mode:'description',fictional:true,answers:{pages:13,hair_color:'brown'}}};
 const p=await panel(r,c);assert(id(p,'ownStoryPanel'));
 assert.deepEqual(id(p,'ownStoryMode').options.map(x=>x.value),['DEMO_FIXTURE','FREE_CF_BOOK','LOCAL_QWEN']);
 const text=Array.from({length:12},(_,i)=>'Наран зураг зурав '+(i+1)+'.');
 id(p,'ownTitle').value='Нарангийн үлгэр';id(p,'ownTexts').value=text.join('\n');
 await click(id(p,'saveOwnStory'));assert(!r.calls.some(x=>x.path==='/orders'));
 id(p,'ownRights').checked=true;await click(id(p,'saveOwnStory'));
 const first=r.calls.find(x=>x.path==='/orders');assert.deepEqual(first.b.own_story.texts,text);assert.equal(first.b.mode,'DEMO_FIXTURE');assert.equal(first.b.external_consent,false);
 assert(!r.calls.some(x=>x.path.endsWith('/live-ideas')||x.path.endsWith('/job')));
 await click(id(p,'saveOwnStory'));assert.equal(r.calls.filter(x=>x.path==='/orders')[1].b.idempotency,first.b.idempotency);
 id(p,'ownStoryMode').value='FREE_CF_BOOK';await click(id(p,'saveOwnStory'));assert.equal(r.calls.filter(x=>x.path==='/orders').length,2);
});


test('Own manuscript goes directly to local image queue without required art directions',async()=>{
 const r=setup(ready({local_qwen_ready:true,live_ready:true,extended_cloud_ready:true}));
 const c={...child,photos:[],questionnaire:{profile_mode:'description',fictional:true,answers:{pages:13,hair_color:'brown'}}};
 const p=await panel(r,c);const text=Array.from({length:12},(_,i)=>'Наран зураг зурав '+(i+1)+'.');
 id(p,'ownTitle').value='Нарангийн үлгэр';id(p,'ownTexts').value=text.join('\n');id(p,'ownRights').checked=true;id(p,'ownStoryMode').value='LOCAL_QWEN';
 r.ctx.confirm=()=>false;await click(id(p,'saveOwnStory'));assert(!r.calls.some(x=>x.path==='/orders'));
 r.ctx.confirm=()=>true;await click(id(p,'saveOwnStory'));
 const order=r.calls.find(x=>x.path==='/orders');assert.equal(order.b.own_story.cover_scene,'');assert.deepEqual(order.b.own_story.scenes,[]);assert.deepEqual(order.b.own_story.texts,text);assert.equal(order.b.external_consent,false);
 assert(!r.calls.some(x=>x.path.endsWith('/live-ideas')||x.path.endsWith('/ideas')));
 assert.deepEqual(r.calls.find(x=>x.path.endsWith('/job')).b,{action:'styles',confirm_api_calls:true});assert.equal(r.ctx.location.href,'/studio#order-order-1');
});


test('Whole manuscript splitting keeps every sentence and requires review before generation',async()=>{
 const r=setup(ready({local_qwen_ready:true}));
 const c={...child,photos:[],questionnaire:{profile_mode:'description',fictional:true,answers:{pages:13,hair_color:'brown'}}};
 const p=await panel(r,c);const original=Array.from({length:15},(_,i)=>'Наран '+(i+1)+' дэх зургаа зурлаа.').join(' ');
 id(p,'ownTexts').value=original;await click(id(p,'ownSplit'));const rows=id(p,'ownTexts').value.split('\n');
 assert.equal(rows.length,12);assert.equal(rows.join(' '),original);assert(rows.every(x=>x.length<=190));
 assert(!r.calls.some(x=>x.path==='/orders'||x.path.endsWith('/job')));
 assert.throws(()=>r.call('ownStoryPages("Богино өгүүлбэр.")'),/хуваах боломжгүй/);
});
