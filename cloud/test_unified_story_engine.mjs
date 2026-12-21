import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync,writeFileSync} from 'node:fs';
import {generateBook} from './unified_story_engine.mjs';
import {inspectStoryQuality} from './story_quality.mjs';

const name='Мөнхнаран',rabbit='Шидэт цагаан туулай',title='Сарны гүүр';
const profile={name,age:5,gender:'unspecified',temperament:'сониуч',interests:'од',idea:'Сарны гүүрийг хамтдаа засна.',characters:[{name:rabbit,description:'Гэрэлтдэг туулай'}]};
const hero={id:'hero',name,face:'дугуй',hair:'хар',eyes:'бор',skin:'бор',clothing:'цамц',color:'шар',body:'жижиг',personality:'сониуч',approved:true,imageId:'mock_child'};
const friend={...hero,id:'rabbit',name:rabbit,face:'урт чихтэй',hair:'цагаан үс',skin:'цагаан',clothing:'ороолт',color:'хөх',personality:'тусч',imageId:'mock_rabbit'};
const lines=[
 'Мөнхнаран горхины дэргэд цагаан туулайтай таарав.',
 'Туулайн чихнээс бяцхан од унах нь тэр!',
 '— Чи яагаад уйлаа вэ гэж Мөнхнаран асуув.',
 '— Сарны гүүр нурчихлаа. Би гэртээ яаж харина аа?',
 'Мөнхнаран усан дээр хөвөх навчийг ажиглав.',
 '— Навч бүр дээр нэг од тавибал яах бол?',
 'Туулай чихээ сэгсэртэл арван хоёр од асгарлаа.',
 'Хоёр найз оддыг навч бүр дээр тавив.',
 'Гэтэл сүүлчийн навч урсаад явчихлаа!',
 'Мөнхнаран мөчир сунгаж, туулай навчийг шүүрэв.',
 'Гэрэлт гүүрээр хоёр найз хөтлөлцөн гарлаа.',
 'Тэр оройноос тэд орой бүр гүүрэн дээрээ уулздаг болов.'
];
const pages=lines.map((text,i)=>({number:i+1,text,characterIds:['hero','rabbit'],setting:'Горхины эрэг',action:text,motion:'Чихээ хөдөлгөнө',camera:'Ойртоно',mood:'Догдолсон'}));
const story=lines.join(' ');
function options(mode='fast',layout={pages}){
 let i=0;
 return {projectId:'mock-project',storyId:'mock-story',profile,approvedCast:[hero,friend],lesson:'Нөхөрлөл, бусдад туслах',genre:'Адал явдал',visualTheme:'Өндөр чанартай 3D хүүхэлдэйн кино',mode,
 providerOptions:{ownerId:'mock',apiKey:'fake',authorize:()=>({privacyApproved:true,freeOnly:true}),reserve:()=>true,
 transport:async({schema,prompt})=>{
  if(prompt.includes('mock_child'))throw Error('image id leak');
  if(schema?.properties.pages)return JSON.stringify(layout);
  if(mode==='fast')return JSON.stringify({title,story});
  return ++i===7?title:story;
 }}};
}
for(const mode of ['fast','high'])test('mock end to end '+mode,async()=>{
 const book=await generateBook(options(mode));
 assert.equal(book.requests.total,mode==='fast'?2:8);
 assert.equal(book.pages.length,12);assert.equal(book.title,title);
 assert.equal(book.pages.map(p=>p.narration).join(' '),story);
 for(const page of book.pages){
  assert.deepEqual(page.scene.characterIds,page.characterIds);
  for(const c of book.characters)assert.ok(page.imagePrompt.includes(c.appearance));
  assert.ok(page.scene.motion&&page.scene.camera&&page.scene.mood);
 }
 assert.equal(book.quality.score,null);
 assert.equal(book.quality.criteria.reduce((s,c)=>s+c.max,0),100);
 if(mode==='fast'){
  const url=new URL('./fixtures/munkhnaran_12_pages.mock.json',import.meta.url);
  const fixture={mock:true,book};
  if(process.env.WRITE_MOCK==='1')writeFileSync(url,JSON.stringify(fixture,null,2)+'\n');
  assert.deepEqual(JSON.parse(readFileSync(url)),fixture);
 }
});
for(const [label,patch] of Object.entries({unknown:{characterIds:['wrong']},duplicate:{characterIds:['hero','hero']},override:{hair:'red'},order:{number:2},rewrite:{text:'Шинэ эх'},motion:{motion:''}})){
 test('reject '+label,()=>assert.rejects(generateBook(options('fast',{pages:[{...pages[0],...patch},...pages.slice(1)]})),/INVALID|OVERRIDE|CHANGED/));
}
test('11 pages',()=>assert.rejects(generateBook(options('fast',{pages:pages.slice(1)})),/LAYOUT/));
test('unapproved',()=>assert.rejects(generateBook({...options(),approvedCast:[hero,{...friend,approved:false}]}),/UNAPPROVED/));
test('invalid project before transport',()=>assert.rejects(generateBook({...options(),profile:{...profile,age:1}}),/AGE/));
test('layout quota enforced',async()=>{const o=options();let n=0;o.providerOptions.reserve=()=>++n<2;await assert.rejects(generateBook(o),/QUOTA/)});
test('mixed language flagged',async()=>{
 const b=await generateBook(options());b.pages[0].text='А mostly English sentence';
 assert.equal(inspectStoryQuality(b).automatic.warnings[0].code,'CHECK_LANGUAGE');
});
