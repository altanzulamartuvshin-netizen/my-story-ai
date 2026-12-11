// Explicit synthetic-only deployment entry; the existing preview entry remains unchanged.
import {handle} from './worker.mjs';
import {sandboxFetch} from './sandbox_book.mjs';
import data from './preview-data.mjs';
import epubBase64 from './epub-data.mjs';
export default {fetch(request,env){return sandboxFetch(request,env,{...data,epubBase64},handle);}};
