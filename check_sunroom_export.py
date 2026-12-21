"""Check V6e mesh data, jaw keys, native frame bounds and decoded delivery."""
import argparse
import json
from pathlib import Path
import subprocess
import numpy as np
from film24_dialogue import assemble
from film24_export import sha
from film24_timing import inspect


def inspect_rig(root,rig,keys):
    plan=json.loads((root/'plan.json').read_bytes())
    motion,_,_=assemble(plan,json.loads((root/'draft_lines.json').read_bytes()),root/'voices')
    start=plan['shots'][0]['frames']
    cues=motion[start:start+120]
    keyframes=json.loads(keys.read_bytes())
    if len(keyframes)!=120:
        raise ValueError('missing keys')
    for i,(pair,frame) in enumerate(zip(keyframes,cues)):
        girl,mother=pair
        if (abs(sum(girl.values())-1)>1.e-5 or max(girl,key=girl.get)!=frame['viseme']
                or not all(0<=x<=1 for x in [*girl.values(),*mother.values()])):
            raise ValueError(f'jaw weight mismatch {i}')
    with rig.open('rb') as f:
        def read(n,kind='<f4'):
            vals=np.fromfile(f,kind,n)
            if len(vals)!=n or not np.isfinite(vals).all():
                raise ValueError('bad binary field')
            return vals
        groups,roots,poses=read(3,'<i4')
        if roots!=12 or poses!=10 or not 1<=groups<=150:
            raise ValueError('wrong rig')
        proj=read(16).reshape(4,4)
        read(3)
        vertices=triangles=0
        points=[]
        for i in range(groups):
            root_i,kind,n,nt=map(int,read(4,'<i4'))
            if not 0<=root_i<roots or min(n,nt)<=0 or max(n,nt)>9000000:
                raise ValueError('bad mesh')
            stride=9+(3*poses if kind==5 else 0)
            xyz=read(n*stride).reshape(n,stride)[:,:3]
            idx=read(nt*3,'<i4')
            if np.min(idx)<0 or np.max(idx)>=n:
                raise ValueError('mesh topology')
            vertices+=n
            triangles+=nt
            # Convex hull of local coordinates retains silhouette extrema in perspective.
            from scipy.spatial import ConvexHull
            if n>2000:
                xyz=xyz[ConvexHull(xyz).vertices]
            points.append((root_i,np.column_stack((xyz,np.ones(len(xyz),dtype=np.float32)))))
        frames=read(120*(roots*16+2*poses)).reshape(120,-1)
        if f.read(1):
            raise ValueError('trailing data')
        margin=np.full(4,9999.)
        for i,row in enumerate(frames):
            mats=row[:roots*16].reshape(roots,4,4)
            for who in (0,1):
                values=list(keyframes[i][who].values())
                if not np.allclose(values,row[roots*16+who*poses+1:roots*16+(who+1)*poses],atol=1.e-6):
                    raise ValueError('key data changed')
            for root_i,pts in points:
                clip=pts@(proj@mats[root_i]).T
                if np.min(clip[:,3])<=0:
                    raise ValueError('object behind camera')
                xx=960*(1+clip[:,0]/clip[:,3])
                yy=540*(1-clip[:,1]/clip[:,3])
                margin=np.minimum(margin,[xx.min()-360,yy.min(),1816-xx.max(),792-yy.max()])
        if np.min(margin)<1:
            raise ValueError(('crop crosses geometry',margin))
    return dict(frames=len(cues),active_mouth=sum(x['viseme'] not in ('X','A') for x in cues),
                vertices=vertices,triangles=triangles,mesh_margin_ltrb_px=margin.round(2).tolist(),
                geometry_hash=sha(rig),release_allowed=False,needs_human_review=True)


def check_movie(movie):
    streams=json.loads(subprocess.check_output(['ffprobe','-v','error','-show_streams',
            '-of','json',str(movie)]))['streams']
    v,a,s=streams
    if (v['width'],v['height'],v['r_frame_rate'],v['avg_frame_rate'],int(v['nb_frames']),
          float(v['duration']))!=(1920,1080,'24/1','24/1',120,5):
        raise ValueError('delivery rate or size')
    if int(a['sample_rate'])!=48000 or a['channels']!=2 or abs(float(a['duration'])-5)>.001:
        raise ValueError('audio format or duration')
    audio,subtitles=inspect(movie,120)
    hashes=subprocess.check_output(['ffmpeg','-v','error','-xerror','-i',str(movie),'-map','0:v',
            '-f','framemd5','-'],text=True)
    unique={line.split(',')[-1].strip() for line in hashes.splitlines() if not line.startswith('#')}
    if len(unique)!=120:
        raise ValueError('duplicate frame or incomplete decode')
    text=subprocess.check_output(['ffmpeg','-v','error','-i',str(movie),'-map','0:s','-f','srt','-'],text=True)
    if 'Мөнхнаран: Авъя аа! Өгөөч ээ!' not in text:
        raise ValueError('subtitle missing')
    return dict(movie_hash=sha(movie),rate=24,size=[1920,1080],unique_video_frames=len(unique),
                audio_packets=len(audio),subtitle_packets=len(subtitles),seconds=5,release_allowed=False)


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('--movie',type=Path)
    args=ap.parse_args()
    result=check_movie(args.movie) if args.movie else inspect_rig(Path('story'),Path('geometry.bin'),Path('poses.json'))
    print(json.dumps(result))
