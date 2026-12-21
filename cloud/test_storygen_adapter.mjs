import test from 'node:test';
import assert from 'node:assert/strict';
import {generateWithStoryGen} from './.story-dist/storygen_adapter.js';
import state from './.story-dist/vendor/storygen/src/appState.js';
import {parseFastStoryResponse} from './.story-dist/vendor/storygen/src/pipeline.js';

const title='Цагаан туулай', story='Туулай ой руу гүйж очлоо. '.repeat(6).trim();
const fast=JSON.stringify({title,story});
const inputs={audience:'5 нас',READING_AGE_NOTE:'5 настай',USER_SUGGESTIONS_TEXT:'Туслах',
 CRAFT_GUIDE_TEXT:'',FRAMEWORK_SUMMARY_TEXT:'',AUTHOR_STYLE_GUIDE:'',AUTHOR_STYLE_SUMMARY_TEXT:'',
 ADJUSTMENT_MODULES_TEXT:'',NARRATOR_PERSONA_TEXT:'',NARRATOR_PERSONA_SUMMARY_TEXT:'',
 SENSITIVITY_GUIDANCE_TEXT:'',CONSOLIDATION_GUIDANCE_TEXT:'',FAST_ENRICHMENT_GUIDANCE_TEXT:''};
const run=(opts={},mode='fast',extra={})=>generateWithStoryGen({mode,inputs,data:{charactersList:'Туулай',storyText:story,titleText:title},
 providerOptions:{ownerId:'test',apiKey:'mock',authorize:()=>({privacyApproved:true,freeOnly:true}),reserve:()=>true,
 transport:async()=>fast,...opts},...extra});

test('runtime import',()=>assert.equal(typeof generateWithStoryGen,'function'));
test('one fast request',async()=>assert.equal((await run()).requests,1));
test('fast fenced JSON',()=>assert.deepEqual(parseFastStoryResponse('```json'+fast+'```'),{titleText:title,storyText:story}));
test('bad JSON',()=>assert.rejects(run({transport:async()=>'broken'}),/invalid JSON/));
test('seven agents in order',async()=>{
 const stages=[];
 const r=await run({audit:e=>stages.push(e.stage.split(': ')[1]),transport:async()=>stages.length===6?title:story},'high');
 assert.deepEqual(stages,['Story Crafter','Elaborator','Reviewer','Polisher','Consolidator','Cleaner','Titler']);
 assert.equal(r.requests,7);assert.equal(r.title,title);
});
test('agent handoff including review',async()=>{
 const prompts=[];
 await run({transport:async({prompt})=>{prompts.push(prompt);return 'out_'+prompts.length}},'high');
 for(let i=1;i<7;i++)assert.ok(prompts[i].includes('out_'+i));
 assert.ok(prompts[3].includes('out_2'));
});
test('elaboration',async()=>assert.equal((await run({},'elaborate')).requests,5));
test('concise',async()=>assert.equal((await run({},'high',{framework:'Fable (Aesop Style)'})).requests,6));
for(const term of ['Mongolian Cyrillic','5 настай'])test('all agents receive '+term,async()=>{
 let hits=0;await run({transport:async({system})=>{if(system.includes(term))hits++;return story}},'high');assert.equal(hits,7);
});
test('quota',()=>assert.rejects(run({reserve:()=>false}),/QUOTA/));
test('privacy',()=>assert.rejects(run({authorize:()=>null}),/PRIVACY/));
test('timeout',()=>assert.rejects(run({timeoutMs:5,transport:()=>new Promise(()=>{})}),/TIMEOUT/));
test('abort',()=>assert.rejects(run({signal:AbortSignal.abort()}),/cancel/i));
test('sanitized error',()=>assert.rejects(run({transport:async()=>{throw Error('private')}}),/^Error: PROVIDER_FAILED$/));
test('two owners',async()=>{
 const results=await Promise.all(['Нэг','Хоёр'].map(ownerId=>run({ownerId,transport:async({prompt})=>JSON.stringify({title:prompt.includes(ownerId)?ownerId:'',story})},'fast',{data:{charactersList:ownerId}})));
 assert.deepEqual(results.map(r=>r.title),['Нэг','Хоёр']);
});
test('no global state',async()=>{const before=JSON.stringify(state);await run({},'high');assert.equal(JSON.stringify(state),before)});
test('no direct fetch',async t=>{const spy=t.mock.method(globalThis,'fetch',()=>{throw Error()});await run();assert.equal(spy.mock.callCount(),0)});
test('count retried transport and quota',async()=>{
 let n=0,q=0;
 const r=await run({reserve:()=>!!++q,transport:async()=>{if(!n++)throw {retryable:true};return fast}});
 assert.equal(q,2);assert.equal(r.requests,2);
});
test('audit failure never replays transport',async()=>assert.equal((await run({audit:()=>{throw {retryable:true}}})).requests,1));
