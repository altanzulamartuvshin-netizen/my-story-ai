"""Extract evaluated meshes, morph targets and world-space transforms for the locked camera."""
import bpy, sys
from pathlib import Path
import numpy as np
import json
sys.path.insert(0,str(Path(__file__).resolve().parent))
import film_sunroom_v6e as m

s=m.s
m.animate(Path('story'))
s.render.resolution_x=1920
s.render.resolution_y=1080
s.render.resolution_percentage=100
s.render.image_settings.color_mode='RGB'
s.render.image_settings.file_format='PNG'
s.render.filepath='//frames/'
s.cycles.samples=14
s.frame_set(47)
if not Path('MyStory-V6e-Rig.blend').exists():
    bpy.ops.wm.save_as_mainfile(filepath=str(Path('MyStory-V6e-Rig.blend').resolve()),compress=True)
roots=[m.G,m.M,*m.arms.values(),*[i[0] for i in m.eye_rigs],*m.brows]
def owner(o):
    while o:
        if o in roots:return roots.index(o)
        o=o.parent
    return -1
graph=bpy.context.evaluated_depsgraph_get()
cam=s.camera
proj=cam.calc_matrix_camera(graph,x=1920,y=1080)@cam.matrix_world.inverted()
cam_pos=np.array(cam.matrix_world.translation)
mats={}
groups={}
hide=[]
def add(o):
    index=owner(o)
    if index<0 or o.type not in ['MESH','CURVE'] or o.hide_render:return
    ev=o.evaluated_get(graph)
    mesh=ev.to_mesh()
    try:
        n=len(mesh.vertices)
        if n<3 or not mesh.materials:return
        material=mesh.materials[0]
        p=material.node_tree.nodes['Principled BSDF']
        base=list(p.inputs['Base Color'].default_value)[:3]
        if material==m.spark:base=[2.1,2,1.9]
        kind='skin' if material==m.skin or o.name.startswith('cheeks') else 'hair' if material in [m.hair,*m.locks] else 'eye' if o.name.startswith('Cornea') or material in (m.spark,m.lash,m.eye) else 'cloth' if material in (m.white,m.cream) else 'other'
        keykind=0
        if o.name.startswith('Lips'):
            kind='mouth'
            keykind=1+index
        if o.name.startswith('cheeks'):
            for a in [0,108*224]:
                assert max((o.data.vertices[j].co-o.data.vertices[a].co).length for j in range(a,a+224))<1.e-6
        pts=np.empty((n,3),np.float32)
        normals=np.empty_like(pts)
        mesh.vertices.foreach_get('co',pts.ravel())
        mesh.vertices.foreach_get('normal',normals.ravel())
        rel=np.asarray(roots[index].matrix_world.inverted()@o.matrix_world,np.float32)
        coords=pts@rel[:3,:3].T+rel[:3,3]
        normals=normals@np.linalg.inv(rel[:3,:3])
        normals/=np.maximum(np.linalg.norm(normals,axis=1,keepdims=True),1.e-8)
        if mesh.color_attributes:
            cc=np.empty((n,4),np.float32)
            mesh.color_attributes[0].data.foreach_get('color',cc.ravel())
            rgb=cc[:,:3]
        else:rgb=np.broadcast_to(base,(n,3))
        tris=np.empty((len(mesh.loop_triangles),3),np.int32)
        mesh.loop_triangles.foreach_get('vertices',tris.ravel())
        data=np.column_stack((coords,normals,rgb)).astype('<f4')
        if kind=='mouth':
            targets=[]
            for block in o.data.shape_keys.key_blocks:
                x=np.empty_like(pts)
                block.data.foreach_get('co',x.ravel())
                targets.append(x@rel[:3,:3].T+rel[:3,3])
            data=np.column_stack([data,*targets]).astype('<f4')
        k=(index,kind)
        g=groups.setdefault(k,[[],[],0])
        g[0].append(data)
        g[1].append(tris+g[2])
        g[2]+=n
        hide.append(o)
    finally:ev.to_mesh_clear()
for ob in list(s.objects):add(ob)
print('MESHES',[(k,g[2]) for k,g in groups.items()],flush=True)
with open('geometry.bin','xb') as f:
    def ints(*a):np.asarray(a,'<i4').tofile(f)
    def floats(a):np.asarray(a,'<f4').tofile(f)
    ints(len(groups),len(roots),len(m.shapes)+1)
    floats(proj)
    floats(cam_pos)
    for (index,kind),(verts,tri,n) in groups.items():
        fs=np.concatenate(tri)
        ints(index,('skin','hair','eye','cloth','other','mouth').index(kind),n,len(fs))
        floats(np.concatenate(verts))
        fs.astype('<i4').tofile(f)
    trace=[]
    for frame in range(1,121):
        s.frame_set(frame)
        mats=[np.asarray(r.matrix_world) for r in roots]
        floats(mats)
        row=[]
        for jaw in m.smiles:
            keys=list(jaw.children[0].data.shape_keys.key_blocks)[1:]
            values=[k.value for k in keys]
            floats([1-sum(values),*values])
            row.append(dict(zip(m.shapes.keys(),values)))
        trace.append(row)
    Path('poses.json').write_text(json.dumps(trace))
print('GEOMETRY DONE',flush=True)
s.frame_set(47)
for ob in hide:ob.hide_render=True
s.render.filepath=str(Path('plate.png').resolve())
s.cycles.samples=7
s.render.use_border=True
s.render.use_crop_to_border=True
s.render.border_min_x=360.1/1920
s.render.border_max_x=1816.1/1920
s.render.border_min_y=288.1/1080
s.render.border_max_y=1
if not Path('plate.png').exists():bpy.ops.render.render(write_still=True)
