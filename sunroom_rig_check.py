"""Reopen the saved .blend and measure the animated transforms in Blender."""
import sys,json
from pathlib import Path
import bpy
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film24_dialogue import assemble
root=Path(sys.argv[sys.argv.index('--')+1])
plan=json.loads((root/'plan.json').read_bytes())
motion,_,receipt=assemble(plan,json.loads((root/'draft_lines.json').read_bytes()),root/'voices')
start=plan['shots'][0]['frames']
s=bpy.context.scene
assert not s['release_allowed'] and not s['reference_approved']
assert (s.render.resolution_x,s.render.resolution_y,s.render.fps,s.frame_start,s.frame_end)==(1920,1080,24,1,120)
assert not bpy.data.libraries and not bpy.data.texts and not bpy.data.sounds
assert all(not x.animation_data or not x.animation_data.drivers for x in s.objects)
o=s.objects
jaw=o['Viseme']
assert jaw.parent==o['Girl']
assert len(jaw.children)==6 and all(len(x.children)>0 for x in o if x.name.startswith('Blink'))
assert not o['Viseme.001'].animation_data
poses=[]
for i in range(120):
    s.frame_set(i+1)
    shape=motion[start+i]['viseme']
    opened=jaw.scale.z>.4
    assert opened==(shape not in ('X','A')), (i,shape,jaw.scale.z)
    poses.append([float(x) for x in (o['Blink'].scale.z,o['Blink.002'].scale.z,
                  o['Reach.001'].rotation_euler.y,o['Mother'].rotation_euler.x,jaw.scale.z)])
series=list(zip(*poses))
assert all(min(track)<.05 and max(track)>.97 for track in series[:2])
assert max(series[2])-min(series[2])>.3 and max(series[3])-min(series[3])>.09
assert len(set(series[4]))>=4
print('SUNROOM_QA',json.dumps(dict(blend_frames=len(poses),fps=24,distinct_jaw_heights=len(set(series[4])),
    open_frames=sum(y>.4 for y in series[4]),mapped_frames=120,needs_human_review=True,release_allowed=False)))
