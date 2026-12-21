import {validateStory,deriveMedia} from './story_pipeline.mjs';
export const rubric=Object.freeze({language:25,plot:20,age:15,consistency:10,emotion:10,dialogue:10,media:5,safety:5});
export function inspectStoryQuality(input){
 const story=validateStory(input);
 const media=deriveMedia(story);
 return {target:95,score:null,status:'HUMAN_REVIEW_REQUIRED',checks:{structure:true,pageCount:story.pages.length,characterReferences:true,mediaCount:media.length},criteria:Object.entries(rubric).map(([criterion,max])=>({criterion,max,score:null,reviewRequired:true}))};
}
