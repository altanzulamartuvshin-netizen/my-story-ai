// Local-only synthetic UI test. No Cloudflare credentials or outbound requests.
import {createServer} from 'node:http';
import {env,services,origin} from './studio_test_support.mjs';
import {studioFetch} from './project_intake.mjs';
const server=createServer(async(req,res)=>{
 const chunks=[];
 for await(const part of req)chunks.push(part);
 const r=await studioFetch(new Request(origin+req.url,{method:req.method,headers:req.headers,body:chunks.length?Buffer.concat(chunks):undefined}),env,services);
 res.writeHead(r.status,Object.fromEntries(r.headers));
 res.end(Buffer.from(await r.arrayBuffer()));
});
server.listen(0,'127.0.0.1',()=>console.log(server.address().port));
