import { handle } from './worker.mjs';
import data from './preview-data.mjs';
import * as epub from './epub-data.mjs';
import {guardPreview} from './epub_guard.mjs';
let verified;
const verifiedPayload=async()=>verified??=(await guardPreview(data,epub));
export default { async fetch(request, env) { return handle(request, env, await verifiedPayload()); } };
