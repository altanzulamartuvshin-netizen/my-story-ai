import {handle} from './worker.mjs';
import {studioFetch} from './project_intake.mjs';
export function studioRouter(legacy,services){
 return {async fetch(req,env,ctx){
 const active=env.STORY_STUDIO==='synthetic'&&env.ORDER_DB&&env.MEDIA_BUCKET&&typeof env.STORY_PEPPER==='string'&&env.STORY_PEPPER.length>=32;
 const url=new URL(req.url);
 if(url.pathname==='/'&&active){
  const page=await legacy.fetch(req,env,ctx);
  if(!page.ok||!page.headers.get('Content-Type')?.startsWith('text/html'))return page;
  const html=(await page.text()).replace('<main>','<main><a href="/studio">Шинэ бүтээл үүсгэх · Миний бүтээлүүд</a>');
  return new Response(html,{headers:page.headers});
 }
 if(!active||!/^\/(studio$|api\/(auth|projects)(\/|$))/.test(url.pathname))return legacy.fetch(req,env,ctx);
 const gate=await handle(new Request(new URL('/api/health',req.url),{headers:req.headers}),env,{});
 if(!gate.ok)return gate;
 return studioFetch(req,{STORY_STUDIO:env.STORY_STUDIO,STORY_PEPPER:env.STORY_PEPPER,PROJECT_DB:env.ORDER_DB,PROJECT_PHOTOS:env.MEDIA_BUCKET},services);
}};
}
