// Verify the immutable EPUB export against the trusted build-time byte receipt.
// This is integrity checking, not EPUB validation, authorization or release approval.
export async function guardPreview(data,epub){
  const blocked={...data,epubBase64:undefined};
  const encoded=epub?.default, expected=epub?.sha256;
  if(typeof encoded!=='string'||encoded.length>1000000||!encoded.startsWith('UEsDB')||
      typeof expected!=='string'||!/^[a-f0-9]{64}$/.test(expected))return blocked;
  try{
    const raw=atob(encoded);
    if(raw.slice(0,4)!=='PK\x03\x04'||btoa(raw)!==encoded)return blocked;
    const bytes=Uint8Array.from(raw,c=>c.charCodeAt(0));
    const actual=Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',bytes)),b=>b.toString(16).padStart(2,'0')).join('');
    return actual===expected?{...data,epubBase64:encoded}:blocked;
  }catch{return blocked;}
}
