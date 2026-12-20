import {test} from 'node:test';
import assert from 'node:assert/strict';
import {sampleSpeech,prepareDraft} from './dialogue_client.mjs';
import {createHash} from 'node:crypto';
const wav=Buffer.alloc(48044);
wav.write('RIFF');wav.writeUInt32LE(48036,4);wav.write('WAVEfmt ',8);wav.writeUInt32LE(16,16);
wav.writeUInt16LE(1,20);wav.writeUInt16LE(1,22);wav.writeUInt32LE(24000,24);wav.writeUInt32LE(48000,28);
wav.writeUInt16LE(2,32);wav.writeUInt16LE(16,34);wav.write('data',36);wav.writeUInt32LE(48000,40);
for(let k=4000;k<24000;k++)wav.writeInt16LE(k%2?1500:-1500,44+k*2);
const spec={schema:1,method:'phonetic',audio_sha256:createHash('sha256').update(wav).digest('hex'),
 mouthCues:[{start:0,end:.5,value:'D'},{start:.5,end:1,value:'F'}]};
test('native timing, silence, and audio binding',async()=>{
 assert.equal((await sampleSpeech(wav,spec)).join(''),'XXXX'+'D'.repeat(8)+'F'.repeat(12));
 assert.equal((await sampleSpeech(wav,spec,30)).length,30);
 assert.deepEqual(await sampleSpeech(wav,{...spec,method:'manual'}),await sampleSpeech(wav,spec));
 await assert.rejects(sampleSpeech(wav,{...spec,audio_sha256:'x'}),/AUDIO_BINDING/);
 await assert.rejects(sampleSpeech(wav,{...spec,mouthCues:spec.mouthCues.slice().reverse()}),/INVALID_CUE/);
 await assert.rejects(sampleSpeech(wav.subarray(0,100),spec),/WAV_HEADER/);
});
test('requires consent, sends only to private bridge, ignores old server frame count',async t=>{
 const mock=t.mock.method(globalThis,'fetch',async (url,opts)=>{
   assert.equal(url,'/api/v6/audio');assert.equal(opts.credentials,'same-origin');
   assert.equal(opts.headers['x-story-operator'],'v6');
   return Response.json({release_allowed:false,wav:wav.toString('base64'),spec,frames:8});
 });
 await assert.rejects(prepareDraft(wav),/CONSENT_REQUIRED/);
 assert.equal(mock.mock.callCount(),0);
 assert.equal((await prepareDraft(wav,{consent:true})).frames.length,24);
 assert.equal(mock.mock.callCount(),1);
});
test('busy backend is not retried',async t=>{
 const mock=t.mock.method(globalThis,'fetch',async()=>new Response(null,{status:429}));
 await assert.rejects(prepareDraft(wav,{consent:true}),/AUDIO_HTTP_429/);
 assert.equal(mock.mock.callCount(),1);
});
