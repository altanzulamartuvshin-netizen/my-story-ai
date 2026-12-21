"""Opaque static meshes that can pass in front of the animated parts."""
import bpy
import numpy as np
from pathlib import Path
s=bpy.context.scene
g=bpy.context.evaluated_depsgraph_get()
pts=[];tris=[];n=0
for root in ['Mother torso','Munkhnaran']:
    for o in s.objects[root].children:
        if o.type!='MESH' or o.name.startswith('tulle'):continue
        ev=o.evaluated_get(g)
        m=ev.to_mesh()
        try:
            v=np.empty((len(m.vertices),3),np.float32)
            m.vertices.foreach_get('co',v.ravel())
            M=np.array(ev.matrix_world,dtype=np.float32)
            v=v@M[:3,:3].T+M[:3,3]
            if v[:,2].max()<1.45:continue
            f=np.empty((len(m.loop_triangles),3),'<i4')
            m.loop_triangles.foreach_get('vertices',f.ravel())
            pts.append(v)
            tris.append(f+n)
            n+=len(v)
        finally:ev.to_mesh_clear()
f=np.concatenate(tris)
with Path('occlusion.bin').open('xb') as output:
    np.array([n,len(f)],'<i4').tofile(output)
    np.concatenate(pts).astype('<f4').tofile(output)
    f.tofile(output)
print('static',n,len(f))
