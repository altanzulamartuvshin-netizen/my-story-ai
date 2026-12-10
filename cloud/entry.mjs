import { handle } from './worker.mjs';
import data from './preview-data.mjs';
export default { fetch(request, env) { return handle(request, env, data); } };
