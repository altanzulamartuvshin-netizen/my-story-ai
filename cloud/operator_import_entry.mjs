// Build ONLY over generated --order-sandbox files. Deploy temporarily with import flag.
import base from './entry.mjs';
import {handle} from './worker.mjs';
import {operatorMediaImportFetch} from './operator_media_import.mjs';
export default {async fetch(request,env){return await operatorMediaImportFetch(request,env,handle)??base.fetch(request,env);}};
