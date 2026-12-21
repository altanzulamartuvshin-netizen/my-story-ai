// Pure validation for private project intake. No storage or external calls.
const fields=['name','age','gender','temperament','interests','idea','characters'];
function str(v,max,required=false){
 if(typeof v!=='string'||v.length>max||/[\u0000-\u001f\u007f]/u.test(v)|| (required&&!v.trim()))throw Error('INVALID_TEXT');
 return v.trim();
}
export function validateProject(v){
 if(!v||typeof v!=='object'||Array.isArray(v)||Object.keys(v).some(k=>!fields.includes(k)))throw Error('INVALID_PROJECT');
 if(!Number.isInteger(v.age)||v.age<3||v.age>17)throw Error('INVALID_AGE');
 if(!['girl','boy','other','unspecified'].includes(v.gender))throw Error('INVALID_GENDER');
 if(!Array.isArray(v.characters)||v.characters.length>8)throw Error('INVALID_CHARACTERS');
 return {name:str(v.name,80,true),age:v.age,gender:v.gender,temperament:str(v.temperament,200),interests:str(v.interests,300),idea:str(v.idea,2000,true),characters:v.characters.map(c=>{
 if(!c||typeof c!=='object'||Array.isArray(c)||Object.keys(c).some(k=>!['name','description'].includes(k)))throw Error('INVALID_CHARACTER');
 return {name:str(c.name,80,true),description:str(c.description,500)};
 })};
}
