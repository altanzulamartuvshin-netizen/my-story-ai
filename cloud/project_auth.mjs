const utf8=new TextEncoder();
const encode=bytes=>btoa(String.fromCharCode(...new Uint8Array(bytes)));
const digest=async value=>encode(await crypto.subtle.digest('SHA-256',utf8.encode(value)));
const cookie='__Host-story=';
export const deny=status=>{throw Object.assign(Error('DENIED'),{status})};

export async function limit(db,scope,max){
 const now=Date.now();
 const row=await db.prepare(`INSERT INTO studio_limits VALUES(?,?,1)
 ON CONFLICT(scope) DO UPDATE SET hits=CASE WHEN until_ms<=? THEN 1 ELSE hits+1 END,
 until_ms=CASE WHEN until_ms<=? THEN excluded.until_ms ELSE until_ms END RETURNING hits`)
 .bind(await digest(scope),now+60000,now,now).first();
 if(!row||row.hits>max)deny(429);
}
async function verifier(password,salt,pepper){
 const key=await crypto.subtle.importKey('raw',utf8.encode(password+'\0'+pepper),'PBKDF2',false,['deriveBits']);
 const bits=await crypto.subtle.deriveBits({name:'PBKDF2',salt:utf8.encode(salt),iterations:100000,hash:'SHA-256'},key,256);
 return encode(bits);
}
export async function login(db,request,pepper,action,body){
 const email=typeof body.email==='string'?body.email.trim().toLowerCase():'';
 const password=body.password;
 if(email.length>254||!/^\S+@[^@\s]+\.[^@\s]+$/.test(email)||typeof password!=='string'||password.length<12||password.length>128)deny(400);
 await limit(db,'ip:'+request.headers.get('CF-Connecting-IP'),25);
 await limit(db,'account:'+email,6);
 const account=await db.prepare('SELECT * FROM studio_accounts WHERE email=?').bind(email).first();
 const salt=account?.salt??crypto.randomUUID();
 const hash=await verifier(password,salt,pepper);
 const id=account?.id??crypto.randomUUID();
 if(action==='register'){
  if(account)deny(409);
  const r=await db.prepare('INSERT OR IGNORE INTO studio_accounts VALUES(?,?,?,?)').bind(id,email,salt,hash).run();
  if(!r.meta.changes)deny(409);
 }else{
  let diff=0;
  const expected=account?.verifier??' '.repeat(hash.length);
  for(let i=0;i<hash.length;i++)diff|=hash.charCodeAt(i)^expected.charCodeAt(i);
  if(diff||!account)deny(401);
 }
 const token=crypto.randomUUID()+crypto.randomUUID();
 const now=Date.now();
 await db.prepare('DELETE FROM studio_sessions WHERE expires<=?').bind(now).run();
 await db.prepare('DELETE FROM studio_limits WHERE until_ms<=?').bind(now).run();
 await db.prepare('INSERT INTO studio_sessions VALUES(?,?,?)').bind(await digest(token),id,now+3600000).run();
 return sessionCookie(token,3600);
}
export function sessionCookie(token,age){
 return cookie+token+'; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age='+age;
}
export async function session(db,req){
 const raw=req.headers.get('Cookie')?.split(/;\s*/).find(v=>v.startsWith(cookie))?.slice(cookie.length);
 if(!raw||raw.length!==72)deny(401);
 const token=await digest(raw);
 const user=await db.prepare('SELECT owner FROM studio_sessions WHERE token=? AND expires>?').bind(token,Date.now()).first();
 if(!user)deny(401);
 return {owner:user.owner,token};
}
