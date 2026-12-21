import {validateProject} from './project_validation.mjs';
// owner must come from a verified server session, never request JSON.
function guard(owner){if(typeof owner!=='string'||!owner||owner.length>128)throw Error('AUTH_REQUIRED');}
export async function createProject(db,owner,input){
 guard(owner);const profile=validateProject(input),id=crypto.randomUUID(),now=Date.now();
 await db.prepare('INSERT INTO story_projects(id,owner_id,profile_json,created_at,updated_at) VALUES(?,?,?,?,?)').bind(id,owner,JSON.stringify(profile),now,now).run();
 return {id,profile,revision:1};
}
export async function getProject(db,owner,id){
 guard(owner);const row=await db.prepare('SELECT id,profile_json,revision FROM story_projects WHERE id=? AND owner_id=?').bind(id,owner).first();
 return row?{id:row.id,profile:JSON.parse(row.profile_json),revision:row.revision}:null;
}
export async function listProjects(db,owner){
 guard(owner);const r=await db.prepare('SELECT id,updated_at,revision FROM story_projects WHERE owner_id=? ORDER BY updated_at DESC LIMIT 100').bind(owner).all();return r.results;
}
export async function updateProject(db,owner,id,input,revision){
 guard(owner);if(!Number.isSafeInteger(revision)||revision<1)throw Error('INVALID_REVISION');
 const profile=validateProject(input);
 const r=await db.prepare('UPDATE story_projects SET profile_json=?,revision=revision+1,updated_at=? WHERE id=? AND owner_id=? AND revision=?').bind(JSON.stringify(profile),Date.now(),id,owner,revision).run();
 return r.meta.changes===1?{id,profile,revision:revision+1}:null;
}
