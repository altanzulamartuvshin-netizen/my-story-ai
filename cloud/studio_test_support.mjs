import {DatabaseSync} from 'node:sqlite';
import {readFileSync} from 'node:fs';
const sql=new DatabaseSync(':memory:');
for(const f of ['0001_projects','0002_story_studio'])sql.exec(readFileSync(new URL('./migrations/'+f+'.sql',import.meta.url),'utf8'));
const db={prepare(q){const s=sql.prepare(q);return {bind(...v){return {first:()=>s.get(...v),run:()=>({meta:s.run(...v)}),all:()=>({results:s.all(...v)})}}}}};
const store=new Map();
const env={STORY_STUDIO:'synthetic',STORY_PEPPER:'x'.repeat(40),PROJECT_DB:db,PROJECT_PHOTOS:{put:(k,v)=>store.set(k,v),get:k=>({body:store.get(k)}),delete:k=>store.delete(k)}};
const origin='https://studio.test';
const book=JSON.parse(readFileSync(new URL('./fixtures/munkhnaran_12_pages.mock.json',import.meta.url))).book;
const services={resolve:async({owner})=>({approvedCast:book.characters,providerOptions:{
 ownerId:owner,apiKey:'test',reserve:()=>true,authorize:()=>({freeOnly:true,privacyApproved:true}),
 transport:async({schema})=>schema.properties.pages?JSON.stringify({pages:book.pages.map(({scene,imagePrompt,narration,...p})=>({...p,motion:scene.motion}))}):JSON.stringify({title:book.title,story:book.pages.map(p=>p.text).join(' ')})
}})};
export {sql,env,services,origin,book};
