"""Check the final AAC mix against each private dialogue source, offline.

Waveform timing only. This cannot certify speech quality, role identity,
phonemes or visible mouth positions. Reports contain no speech samples.
"""
import argparse
import json
from pathlib import Path
import subprocess
import numpy as np
from scipy.signal import correlate
from film24_dialogue import RATE,STEP,assemble
from film24_export import sha


def estimate(reference,mix,offset,rate=RATE):
    """Normalized waveform match. Positive lag means the movie audio is late."""
    x=np.asarray(reference,dtype=np.float64)
    y=np.asarray(mix,dtype=np.float64)
    if x.ndim!=1 or y.ndim!=1 or len(x)<rate//5 or offset<0 or offset+len(x)>len(y):
        raise ValueError('invalid slot')
    pad=rate//2
    y=np.pad(y[max(0,offset-pad):offset+len(x)+pad],
             (max(0,pad-offset),max(0,offset+len(x)+pad-len(y))))
    if not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('nonfinite samples')
    x=x-x.mean()
    energy=np.sum(x*x)
    if energy < len(x)*1e-8:
        raise ValueError('silent reference')
    def windows(z):
        q=np.concatenate(([0.],np.cumsum(z)))
        return q[len(x):]-q[:-len(x)]
    variance=windows(y*y)-windows(y)**2/len(x)
    score=correlate(y,x,mode='valid',method='fft')/np.sqrt(energy*np.maximum(variance,1e-15))
    k=int(np.argmax(score))
    lag=1000*(k-pad)/rate
    confidence=float(score[k])
    # Local screening threshold. Weak matches have no trustworthy lag.
    return dict(lag_ms=round(lag,3) if confidence>=.70 else None,
                similarity=round(confidence,5),
                review=bool(confidence<.70 or abs(lag)>80))


def inspect(root,movie):
    def load(file):
        return json.loads((root/file).read_bytes())
    _,source,receipt=assemble(load('plan.json'),load('draft_lines.json'),root/'voices')
    raw=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-xerror','-i',str(movie),
             '-map','0:a:0','-ac','1','-ar',str(RATE),'-f','f32le','-'])
    ref=np.frombuffer(source,dtype='<i2')/32768.
    mix=np.frombuffer(raw,dtype='<f4').astype(np.float64)
    if not len(ref)<=len(mix)<len(ref)+1024:
        raise ValueError('decoded length mismatch')
    rows=[]
    for line in receipt['lines']:
        start=line['start']*STEP
        end=start+line['frames']*STEP
        rows.append(dict(line=line['line'],role=line['role'],
                         **estimate(ref[start:end],mix,start)))
    return dict(movie_sha256=sha(movie),source_pcm_sha256=receipt['pcm_sha256'],
                metric='decoded mono AAC versus source PCM',release_allowed=False,
                needs_human_review=True,lines=rows)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('root',type=Path)
    parser.add_argument('movie',type=Path)
    args=parser.parse_args()
    report=inspect(args.root,args.movie)
    print(json.dumps(report,indent=2))
    if any(x['review'] for x in report['lines']):
        raise SystemExit(1)
