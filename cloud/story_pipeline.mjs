// Dependency-free story contract; no external calls or personal data transfer.
const fail=(m)=>{throw new Error(m)};
const txt=(v,n)=>typeof v==='string'&&v.trim()&&v.length<=n?v.trim():fail('INVALID_TEXT');
export function validateStory(s){
 if(!s||s.version!==1||!Array.isArray(s.characters)||!Array.isArray(s.pages)||s.characters.length<1||s.characters.length>9||s.pages.length!==12)fail('INVALID_STORY');
 const ids=new Set();
 const characters=s.characters.map(c=>{const id=txt(c.id,64);if(!/^[a-z0-9_-]+$/.test(id)||ids.has(id))fail('INVALID_CHARACTER_ID');ids.add(id);return {id,name:txt(c.name,80),appearance:txt(c.appearance,1000),personality:txt(c.personality,500)}});
 const pages=s.pages.map((p,i)=>{if(p.number!==i+1||!Array.isArray(p.characterIds)||p.characterIds.some(id=>!ids.has(id))||new Set(p.characterIds).size!==p.characterIds.length)fail('INVALID_PAGE');const text=txt(p.text,1200);if(!/[А-Яа-яӨөҮүЁё]/u.test(text))fail('MONGOLIAN_REQUIRED');return {number:p.number,text,characterIds:p.characterIds,setting:txt(p.setting,500),action:txt(p.action,1000),mood:txt(p.mood,200),camera:txt(p.camera,300)}});
 if(new Set(pages.map(p=>p.text)).size!==12)fail('DUPLICATE_PAGE');
 return {version:1,title:txt(s.title,120),lesson:txt(s.lesson,500),visualTheme:txt(s.visualTheme,500),characters,pages};
}
export function deriveMedia(story){
 const s=validateStory(story);
 return s.pages.map(p=>({number:p.number,narration:p.text,illustrationPrompt:JSON.stringify({style:s.visualTheme,setting:p.setting,action:p.action,characters:s.characters.filter(c=>p.characterIds.includes(c.id)),constraint:'No lettering or captions'}),scene:{action:p.action,camera:p.camera,mood:p.mood,characterIds:p.characterIds}}));
}
export async function generateStory({profile,provider,authorizeStage}){
 if(typeof provider!=='function'||typeof authorizeStage!=='function')fail('PROVIDER_NOT_CONFIGURED');
 const run=async(stage,input)=>{if(await authorizeStage(stage)!==true)fail('QUOTA_OR_PRIVACY_NOT_APPROVED');return provider({stage,input,language:'mn',pageCount:12})};
 const plan=await run('plan',profile);
 const draft=validateStory(await run('draft',{profile,plan}));
 const review=await run('review',draft);
 const story=validateStory(await run('revise',{draft,review}));
 return {story,media:deriveMedia(story),status:'HUMAN_REVIEW_REQUIRED',qualityScore:null};
}
