// Build in a trusted local environment, never in the Worker request path.
import { writeFile } from 'node:fs/promises';
import { createHash } from 'node:crypto';
import { join, resolve } from 'node:path';
import { pathToFileURL } from 'node:url';
import { buildBook } from './worker.mjs';
import { buildEpub } from './epub.mjs';
if(process.argv.length!==3)throw new Error('Usage: node cloud/build_epub.mjs OUTPUT_DIRECTORY');
const dir=resolve(process.argv[2]);
const {default:data}=await import(pathToFileURL(join(dir,'preview-data.mjs')).href);
const bytes=await buildEpub(buildBook(data));
if(bytes.length>750000)throw new Error('PREVIEW_EPUB_TOO_LARGE');
const sha256=createHash('sha256').update(bytes).digest('hex');
await writeFile(join(dir,'epub-data.mjs'),'export default '+JSON.stringify(Buffer.from(bytes).toString('base64'))+';\nexport const sha256 = '+JSON.stringify(sha256)+';\n',{flag:'wx'});
await writeFile(join(dir,'example.epub'),bytes,{flag:'wx'});
