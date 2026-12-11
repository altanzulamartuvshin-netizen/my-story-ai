// Explicit private test deployment entry; the existing preview entry remains unchanged.
import {handle} from './worker.mjs';
import {sandboxFetch} from './sandbox_book.mjs';
import {privateMediaFetch} from './private_media.mjs';
import data from './preview-data.mjs';
import epubBase64 from './epub-data.mjs';
export default {async fetch(request,env){const payload={...data,epubBase64};return await privateMediaFetch(request,env,payload,handle)??sandboxFetch(request,env,payload,handle);}};
