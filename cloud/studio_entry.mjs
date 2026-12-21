// Optional private sandbox entry. Build tsconfig.storygen.json before bundling.
import legacy from './sandbox_entry.mjs';
import {studioRouter} from './studio_router.mjs';
export default studioRouter(legacy);
