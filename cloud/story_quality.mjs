import {validateStory,deriveMedia} from './story_pipeline.mjs';
export const rubric=Object.freeze({language:25,plot:20,age:15,consistency:10,emotion:10,dialogue:10,media:5,safety:5});
export function inspectStoryQuality(input,age){
 const story=validateStory(input);
 const media=deriveMedia(story);
 const warnings=[];
 for(const {number,text} of story.pages){
  const letters=text.match(/\p{L}/gu)??[];
  const mn=letters.filter(x=>/[А-Яа-яЁёӨөҮү]/u.test(x));
  if(mn.length<5||mn.length<letters.length*0.85)warnings.push({number,code:'CHECK_LANGUAGE'});
  if(age<=6&&text.split(/[.!?]/).some(s=>s.trim().split(/\s+/).length>15))warnings.push({number,code:'LONG_SENTENCE'});
 }
 if(!story.pages.some(p=>/[—“«]/.test(p.text)))warnings.push({code:'CHECK_DIALOGUE'});
 return {automatic:{warnings},humanReview:null,target:95,score:null,status:'HUMAN_REVIEW_REQUIRED',checks:{structure:true,pageCount:story.pages.length,characterReferences:true,mediaCount:media.length},criteria:Object.entries(rubric).map(([criterion,max])=>({criterion,max,score:null,reviewRequired:true}))};
}
