"""CPU render pass for Cycles builds without OpenImageDenoise support."""
import os
os.environ.setdefault('OMP_NUM_THREADS','3')
import oidn
from PIL import Image
import numpy as np
import sys
from pathlib import Path
def finish(source,dest):
    with Image.open(source) as im:
        w,h=im.size
        pixels=np.asarray(im.convert('RGB'),dtype=np.float32)/255
    result=np.empty_like(pixels)
    dev=oidn.NewDevice(oidn.DEVICE_TYPE_CPU)
    oidn.CommitDevice(dev)
    rt=oidn.NewFilter(dev,'RT')
    try:
        for key,buffer in [('color',pixels),('output',result)]:
            oidn.SetSharedFilterImage(rt,key,buffer,oidn.FORMAT_FLOAT3,w,h)
        oidn.CommitFilter(rt)
        oidn.ExecuteFilter(rt)
        error=oidn.GetDeviceError(dev)
        if error or not np.isfinite(result).all():
            raise ValueError(error)
        with Path(dest).open('xb') as f:
            Image.fromarray((np.clip(result,0,1)*255+.5).astype('uint8')).save(f,format='PNG')
    finally:
        oidn.ReleaseFilter(rt)
        oidn.ReleaseDevice(dev)

if __name__=='__main__':
    src,dst=map(Path,sys.argv[1:])
    if src.is_dir():
        dst.mkdir(exist_ok=False)
        for i in range(1,121):
            name='%04d.png'%i
            finish(src/name,dst/name)
    else:
        finish(src,dst)
