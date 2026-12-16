// Explicit private test deployment entry; the default entry uses the same integrity gate.
import {handle,prepareRequest} from './worker.mjs';
import {sandboxIntakeFetch} from './sandbox_intake.mjs';
import {sandboxFetch} from './sandbox_book.mjs';
import {privateMediaFetch} from './private_media.mjs';
import {sandboxAudioFetch} from './sandbox_audio.mjs';
import {sandboxAudioUI} from './sandbox_audio_ui.mjs';
import data from './preview-data.mjs';
import * as epub from './epub-data.mjs';
import {guardPreview} from './epub_guard.mjs';
let verified;
const verifiedPayload=async()=>verified??=(await guardPreview(data,epub));
export default {async fetch(request,env){const payload={...await verifiedPayload(),sandboxUI:true};return await sandboxAudioUI(request,env,payload,handle)??await sandboxIntakeFetch(request,env,payload,handle,prepareRequest,sandboxFetch)??await privateMediaFetch(request,env,payload,handle)??await sandboxAudioFetch(request,env,payload,handle)??sandboxFetch(request,env,payload,handle);}};

