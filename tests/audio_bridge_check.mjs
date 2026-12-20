import {audioBridge} from '../cloudflare/audio_bridge.mjs'
import assert from 'node:assert/strict'
const env={STORY_AUDIO_TOKEN:'X'.repeat(40)}
let n=0
global.fetch=async(url,opts)=>{n++;assert.equal(opts.redirect,'manual');assert.equal(opts.headers.authorization,'Bearer '+env.STORY_AUDIO_TOKEN);return Response.json({normalized:'Туулай'})}
function req(path='/api/v6/audio',origin='https://preview.test'){return new Request('https://preview.test'+path,{method:'POST',headers:{origin,'x-story-operator':'v6','content-type':'application/json','content-length':'38'},body:JSON.stringify({op:'text',text:'Туулай'})})}
let auth=()=>new Response()
assert.equal(await audioBridge(req('/'),env,auth),null)
assert.equal((await audioBridge(req(),env,()=>new Response(null,{status:401}))).status,401)
assert.equal((await audioBridge(req(),{},auth)).status,503)
assert.equal((await audioBridge(req(undefined,'https://wrong.test'),env,auth)).status,403)
assert.equal(n,0)
assert.equal((await (await audioBridge(req(),env,auth)).json()).normalized,'Туулай')
assert.equal(n,1)

global.fetch=async()=>new Response(null,{status:302,headers:{Location:'https://wrong.test/'}})
assert.equal((await audioBridge(req(),env,auth)).status,502)
