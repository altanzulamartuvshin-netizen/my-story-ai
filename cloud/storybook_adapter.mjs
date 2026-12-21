// Adapted from Build Fast with AI, generate-story/route.ts (MIT, vendor/storybook/NOTICE.txt).
// Keep the approved cast outside model output. Use private asset IDs, never public URLs.
import {validateStory,deriveMedia} from './story_pipeline.mjs';

const check=(ok,code)=>{if(!ok)throw Error(code)};
export function field(v,max=120){
 check(typeof v==='string'&&v.trim()&&v.length<=max&&!/[\x00-\x1f]/.test(v),'INVALID_FIELD');
 return v.trim();
}
export function identifier(v){
 check(typeof v==='string'&&/^[a-z0-9_-]{1,64}$/.test(v),'INVALID_ID');
 return v;
}
const traits=['face','hair','eyes','skin','clothing','color','body'];
export function CharacterSchema(c){
 check(c.approved===true,'UNAPPROVED');
 const features=Object.fromEntries(traits.map(k=>[k,field(c[k],100)]));
 return Object.freeze({id:identifier(c.id),name:field(c.name,80),...features,
  appearance:traits.map(k=>k+'='+features[k]).join(', '),personality:field(c.personality,500),
  imageId:identifier(c.imageId),approved:true});
}
export function castFor(profile,cast){
 const people=[profile,...profile.characters];
 check(Array.isArray(cast)&&cast.length===people.length,'CAST_SIZE');
 const bible=cast.map(CharacterSchema);
 check(new Set(bible.map(c=>c.id)).size===bible.length&&bible.every((c,i)=>c.name===people[i].name),'CAST_MISMATCH');
 return Object.freeze(bible);
}
const pageFields=['number','text','characterIds','setting','action','motion','mood','camera'];
export const StoryPageSchema={type:'OBJECT',required:pageFields,properties:{
 ...Object.fromEntries(pageFields.map(k=>[k,{type:'STRING'}])),
 number:{type:'INTEGER'},characterIds:{type:'ARRAY',items:{type:'STRING'}}
}};
export const pageSchema={type:'OBJECT',required:['pages'],properties:{pages:{type:'ARRAY',minItems:12,maxItems:12,items:StoryPageSchema}}};
const normalized=s=>s.trim().replace(/\s+/gu,' ');
export function buildBook({projectId,storyId,title,lesson,visualTheme,genre,bible,storyText,layout}){
 check(layout&&Object.keys(layout).join()==='pages'&&Array.isArray(layout.pages)&&layout.pages.length===12,'INVALID_LAYOUT');
 for(const p of layout.pages){
  check(p&&Object.keys(p).every(k=>pageFields.includes(k))&&p.characterIds?.length,'PAGE_OVERRIDE');
  field(p.motion,300);
 }
 const story=validateStory({version:1,title,lesson,visualTheme,characters:bible,pages:layout.pages});
 check(normalized(story.pages.map(p=>p.text).join(' '))===normalized(storyText),'STORY_CHANGED');
 const media=deriveMedia(story);
 const pages=story.pages.map((p,i)=>{
  const charactersInScene=bible.filter(c=>p.characterIds.includes(c.id));
  const characterDescriptions=charactersInScene.map(c=>`${c.name} (${c.appearance})`).join(', ');
  const imagePrompt=`Style: ${story.visualTheme}.
    Scene: ${p.setting}, ${p.action}, ${p.mood}, ${p.camera}.
    Characters present: ${characterDescriptions}.
    No text, no words, high quality illustration.`.trim().replace(/\s+/g,' ');
  const {narration,scene}=media[i];
  return {...p,narration,imagePrompt,scene:{...scene,setting:p.setting,motion:layout.pages[i].motion}};
 });
 return {version:1,projectId:identifier(projectId),storyId:identifier(storyId),genre:field(genre),
  title:story.title,lesson:story.lesson,visualTheme:story.visualTheme,characters:bible,pages};
}
