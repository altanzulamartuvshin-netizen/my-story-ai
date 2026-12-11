// Explicit private test deployment entry; the default entry uses the same integrity gate.
import {handle} from './worker.mjs';
import {sandboxFetch} from './sandbox_book.mjs';
import {privateMediaFetch} from './private_media.mjs';
import data from './preview-data.mjs';
import * as epub from './epub-data.mjs';
import {guardPreview} from './epub_guard.mjs';
let verified;
const verifiedPayload=async()=>verified??=(await guardPreview(data,epub));
export default {async fetch(request,env){const payload=await verifiedPayload();return await privateMediaFetch(request,env,payload,handle)??sandboxFetch(request,env,payload,handle);}};
