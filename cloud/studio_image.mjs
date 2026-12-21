// Narrow canvas-PNG subset for the private studio. No EXIF, ancillary text, APNG or trailing data.
export function checkPng(bytes){
 const verify=ok=>{if(!ok)throw Error('INVALID_IMAGE')};
 verify(bytes.length>=57&&[137,80,78,71,13,10,26,10].every((v,i)=>bytes[i]===v));
 const view=new DataView(bytes.buffer,bytes.byteOffset,bytes.length);
 let data=false;
 for(let pos=8;pos+12<=bytes.length;){
  const size=view.getUint32(pos),end=pos+size+12;
  verify(end<=bytes.length);
  const kind=String.fromCharCode(...bytes.subarray(pos+4,pos+8));
  let crc=-1;
  for(let i=pos+4;i<end-4;i++){
   crc^=bytes[i];
   for(let j=0;j<8;j++)crc=(crc>>>1)^((crc&1)?0xedb88320:0);
  }
  verify(view.getUint32(end-4)===(~crc>>>0));
  if(pos===8){
   verify(kind==='IHDR'&&size===13);
   const w=view.getUint32(16),h=view.getUint32(20);
   verify(w*h>0&&w<=2048&&h<=2048&&bytes[24]===8&&[2,4,6].includes(bytes[25])&&bytes[26]+bytes[27]+bytes[28]===0);
  }else if(kind==='IDAT')data ||= size>0;
  else if(kind==='IEND'){verify(data&&end===bytes.length&&size===0);return}
  else verify((kind==='sRGB'&&size===1)||(kind==='gAMA'&&size===4)||(kind==='pHYs'&&size===9));
  pos=end;
 }
 verify(false);
}
