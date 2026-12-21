"""Screen every decoded patch frame against a small grayscale reference.

This detects large rendering and edit-placement errors. It does not certify
face identity, color, lip shapes, human preferences, or fine detail.
"""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np
from film24_export import sha
from film24_patch import read,spans


def reduced(path,count,first=None):
    cmd=['ffmpeg','-nostdin','-v','error','-xerror','-threads','3']
    if first is not None:
        cmd+=['-start_number',str(first),'-start_number_range','1']
    raw=subprocess.check_output(cmd+['-i',str(path),'-map','0:v:0',
        '-frames:v',str(count),'-vf','scale=160:90:flags=area,format=gray',
        '-fps_mode','passthrough','-f','rawvideo','-'])
    if len(raw)!=count*160*90:
        raise ValueError('missing decoded frame')
    return np.frombuffer(raw,dtype=np.uint8).reshape(count,90,160)


def compare(original,patched,replacements):
    if original.shape!=patched.shape or len(original.shape)!=3:
        raise ValueError('inconsistent movie dimensions')
    ref=original.copy()
    mask=np.zeros(len(original),dtype=bool)
    for start,end,frames in replacements:
        if not 0<=start<end<=len(mask) or mask[start:end].any() or frames.shape!=ref[start:end].shape:
            raise ValueError('overlap or invalid replacement')
        ref[start:end]=frames
        mask[start:end]=True
    if not mask.any():
        raise ValueError('missing patch')
    error=np.abs(ref.astype(np.int16)-patched).mean(axis=(1,2))
    if error.max()>4:
        raise ValueError('large grayscale error at zero-based frame %d'%error.argmax())
    return dict(frames=len(mask),patched=int(mask.sum()),unchanged=int((~mask).sum()),
                peak_mean_error=round(float(error.max()),4),mean_error=round(float(error.mean()),4),
                width=160,height=90,release_allowed=False)


def audit(root,base,output,manifest,receipt):
    meta=read(manifest)
    patch=read(receipt)
    if sha(base)!=meta['movie_sha256'] or sha(output)!=patch['movie_sha256']:
        raise ValueError('wrong movies')
    if sha(root/'plan.json')!=meta['plan_sha256']:
        raise ValueError('different timeline')
    total=meta['receipt']['frames']
    edits=spans(read(root/'plan.json'),read(root/'draft24_receipt.json')['shots'])
    if patch['frames']!=total or patch['edits']!=list(map(list,edits)):
        raise ValueError('different edits')
    images=((a,b,reduced(root/'frames'/'%05d.png',b-a,a)) for _,a,b in edits)
    return compare(reduced(base,total),reduced(output,total),images)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for name in ('root','base','output','manifest','receipt'):
        parser.add_argument(name,type=Path)
    print(json.dumps(audit(**vars(parser.parse_args()))))
