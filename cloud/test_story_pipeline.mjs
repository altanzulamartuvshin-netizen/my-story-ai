import test from 'node:test';
import assert from 'node:assert/strict';
import {validateStory,deriveMedia,generateStory} from './story_pipeline.mjs';
const fixture=()=>({version:1,title:'Туулай',lesson:'Нөхөрлөл',visualTheme:'3D',characters:[{id:'rabbit',name:'Туулай',appearance:'Цагаан',personality:'Эелдэг'}],pages:Array.from({length:12},(_,i)=>({number:i+1,text:'Туулайн аялал '+(i+1),characterIds:['rabbit'],setting:'Ой',action:'Алхах',mood:'Баяртай',camera:'Wide'}))});
test('valid contract and media',()=>{assert.equal(validateStory(fixture()).pages.length,12);assert.match(deriveMedia(fixture())[0].illustrationPrompt,/rabbit/)});
test('unknown character rejected',()=>{const s=fixture();s.pages[0].characterIds=['missing'];assert.throws(()=>validateStory(s),/INVALID_PAGE/)});
test('duplicate page rejected',()=>{const s=fixture();s.pages[1].text=s.pages[0].text;assert.throws(()=>validateStory(s),/DUPLICATE_PAGE/)});
test('authorization blocks provider',async()=>{let calls=0;await assert.rejects(generateStory({profile:{},provider:async()=>{calls++},authorizeStage:async()=>false}),/QUOTA/);assert.equal(calls,0)});
test('four stage mock pipeline requires human review',async()=>{const stages=[];const out=await generateStory({profile:{},authorizeStage:async()=>true,provider:async({stage})=>{stages.push(stage);return fixture()}});assert.deepEqual(stages,['plan','draft','review','revise']);assert.equal(out.qualityScore,null);assert.equal(out.status,'HUMAN_REVIEW_REQUIRED')});
