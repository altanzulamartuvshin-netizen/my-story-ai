# SPDX-License-Identifier: GPL-2.0-or-later
"""Original synthetic geometry; invoked only by local scene3d_pilot.
Uses Blender Python API; no imports of user images, downloaded models or data.
"""
import json
import math
import sys
from pathlib import Path
import bpy
from mathutils import Vector
from bpy_extras.object_utils import world_to_camera_view
sys.path.insert(0,str(Path(__file__).resolve().parent))
import scene3d_contract as c

def material(name,color,rough=.48):
    m=bpy.data.materials.new(name);m.diffuse_color=(*color,1);m.use_nodes=True
    node=m.node_tree.nodes['Principled BSDF'];node.inputs['Base Color'].default_value=(*color,1)
    node.inputs['Roughness'].default_value=rough
    return m

def sphere(name,pos,scale,mat,entity=None,rot=(0,0,0),detail=24):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=detail,ring_count=16,location=pos)
    o=bpy.context.object;o.name=name;o.scale=scale;o.rotation_euler=rot
    o.data.materials.append(mat)
    for p in o.data.polygons:p.use_smooth=True
    if entity:o['entity_id']=entity
    return o

def pivot(name,pos):
    o=bpy.data.objects.new(name,None);bpy.context.scene.collection.objects.link(o);o.location=pos;return o

def attach(o,parent):
    # Parent local geometry without changing world positions.
    bpy.context.view_layer.update();w=o.matrix_world.copy();o.parent=parent;o.matrix_world=w
    return o

def segment_object(name,mat,actor):
    return sphere(name,(0,0,0),(.09,.09,.2),mat,actor)
def segment(o,a,b,r):
    a,b=Vector(a),Vector(b);d=b-a
    o.location=(a+b)/2;o.rotation_euler=d.to_track_quat('Z','Y').to_euler()
    o.scale=(r,r,d.length/2+r*.55)

def animal(name,x,fur,cream,inner,shirt,accent,black,iris,white):
    sg=-1 if x<0 else 1
    head=pivot(name+'_head_pivot',(x,0,1.74))
    def s(label,p,scale,mat,rot=(0,0,0),parent=None):
        obj=sphere(name+'_'+label,(x+p[0],p[1],p[2]),scale,mat,name,rot)
        return attach(obj,parent) if parent else obj
    s('body',(0,0,.90),(.40,.31,.52),fur)
    s('bib',(0,-.242,.92),(.28,.095,.36),cream)
    s('head',(0,-.025,1.65),(.49,.38,.43),fur,parent=head)
    # Both eyes and muzzle readable from a locked frontal camera.
    for side in (-1,1):
        px=side*.19
        s('eye_white'+str(side),(px,-.337,1.72),(.125,.066,.15),white,rot=(0,side*.10,0),parent=head)
        s('iris'+str(side),(px-sg*.018,-.390,1.72),(.075,.035,.102),iris,parent=head)
        s('pupil'+str(side),(px-sg*.018,-.419,1.725),(.041,.017,.06),black,parent=head)
        s('eye_glint'+str(side),(px-sg*.018-.024,-.434,1.764),(.023,.010,.024),white,parent=head)
        s('cheek'+str(side),(side*.16,-.340,1.49),(.19,.11,.13),cream,parent=head)
    s('nose',(0,-.456,1.57),(.085,.041,.052),black,parent=head)
    mouth=bpy.data.curves.new(name+'_smile_curve','CURVE');mouth.dimensions='3D';mouth.bevel_depth=.012;mouth.bevel_resolution=4
    spline=mouth.splines.new('BEZIER');spline.bezier_points.add(2)
    for bp,co in zip(spline.bezier_points,[(x-.095,-.438,1.483),(x,-.458,1.445),(x+.095,-.438,1.483)]):
        bp.co=co;bp.handle_left_type=bp.handle_right_type='AUTO'
    smile=bpy.data.objects.new(name+'_smile',mouth);bpy.context.scene.collection.objects.link(smile);smile.data.materials.append(black);smile['entity_id']=name;attach(smile,head)
    if name=='rabbit':
        for side in (-1,1):
            s('ear'+str(side),(side*.225,.015,2.14),(.126,.095,.39),fur,rot=(0,side*.17,0),parent=head)
            s('ear_inner'+str(side),(side*.225,-.070,2.14),(.073,.025,.29),inner,rot=(0,side*.17,0),parent=head)
        s('scarf', (0,-.01,1.30),(.37,.31,.115),shirt)
        s('scarf_tail',(.12,-.29,1.13),(.085,.050,.22),accent,rot=(0,-.24,0))
        s('tail',(-.34,.20,.68),(.19,.18,.18),cream)
    else:
        # Tapered triangular fox ears (a pair of small smooth cone meshes).
        for side in (-1,1):
            for label,offset,scale,mat in [('ear',0,(.20,.15,.26),fur),('ear_inner',-.087,(.117,.036,.16),inner)]:
                bpy.ops.mesh.primitive_cone_add(vertices=32,radius1=1,radius2=.10,depth=2,location=(x+side*.31,offset,2.01))
                o=bpy.context.object;o.name=name+'_'+label+str(side);o.scale=scale;o.rotation_euler[1]=side*.20;o.data.materials.append(mat);o['entity_id']=name;attach(o,head)
        for side in (-1,1):
            s('vest'+str(side),(side*.21,-.242,.91),(.17,.105,.35),shirt,rot=(0,side*.12,0))
            s('vest_trim'+str(side),(side*.11,-.339,.94),(.028,.023,.27),accent,rot=(0,side*.12,0))
        s('button',(0,-.365,.77),(.045,.019,.045),accent)
        tail=pivot('fox_tail_pivot',(x+.32,.10,.65))
        s('tail',(.58,.20,.61),(.37,.16,.18),fur,rot=(0,-.36,0),parent=tail)
        s('tail_tip',(.82,.20,.70),(.18,.145,.16),cream,rot=(0,-.36,0),parent=tail)
    for side in (-1,1):
        s('leg'+str(side),(side*.17,.005,.39),(.15,.16,.27),fur)
        s('foot'+str(side),(side*.205,-.095,.19),(.23,.30,.17),fur)
        s('toe'+str(side),(side*.205,-.25,.18),(.17,.14,.11),cream)
    active=[segment_object(name+'_upper',fur,name),segment_object(name+'_lower',fur,name),
            sphere(name+'_active_paw',(0,0,0),(.14,.125,.14),cream,name)]
    # The idle outer arm has no prop.
    idle_sh=(x+sg*.32,-.02,1.13);idle_el=(x+sg*.48,-.04,.85);idle_hand=(x+sg*.48,-.15,.72)
    segment(segment_object(name+'_idle_upper',fur,name),idle_sh,idle_el,.11)
    segment(segment_object(name+'_idle_lower',fur,name),idle_el,idle_hand,.105)
    sphere(name+'_idle_paw',idle_hand,(.13,.12,.13),cream,name)
    return {'head':head,'active':active,'shoulder':(x-sg*.33,-.02,1.13),'tail':tail if name=='fox' else None}

def arm(a,target):
    sh=Vector(a['shoulder']);hand=Vector(target)
    el=sh.lerp(hand,.52)+Vector((0,.04,-.13))
    segment(a['active'][0],sh,el,.115);segment(a['active'][1],el,hand,.105);a['active'][2].location=hand

def track(obj,target):obj.rotation_euler=(Vector(target)-obj.location).to_track_quat('-Z','Y').to_euler()

def visibility(scene,entity,center):
    # Project point then verify frontmost geometry along ray belongs to that entity.
    # The visible geometry proof is not a pixel segmentation or identity claim.
    cam=scene.camera
    point=world_to_camera_view(scene,cam,Vector(center))
    if not (0.06<point.x<.94 and .06<point.y<.94 and point.z>0):return False
    # Orthographic ray: same camera direction at each projected point.
    direction=cam.matrix_world.to_quaternion()@Vector((0,0,-1))
    origin=Vector(center)-direction*15
    hit,*_,obj,_mat=scene.ray_cast(bpy.context.evaluated_depsgraph_get(),origin,direction,distance=20)
    return bool(hit and obj and obj.get('entity_id')==entity)

def run(root,quick=False):
    bpy.ops.wm.read_factory_settings(use_empty=True);scene=bpy.context.scene
    fur=material('Rabbit ivory',(.82,.92,.96));cream=material('Warm cream',(.97,.93,.78));pink=material('Soft pink',(.79,.30,.37))
    teal=material('Lagoon scarf',(.02,.44,.48));light_teal=material('Woven teal edge',(.12,.66,.64))
    orange=material('Fox tangerine',(.83,.25,.055));dark=material('Cocoa nose',(.045,.02,.016),.25)
    white=material('Eye ivory',(.97,.96,.93),.27);blue=material('Iris blue',(.075,.28,.43),.27)
    navy=material('Fox blue vest',(.045,.24,.60));trim=material('Vest trim',(.20,.51,.80))
    yellow=material('Golden yellow ball',(.98,.60,.018),.35);ball_stripe=material('Ball stripe',(.99,.88,.27),.37)
    rabbit=animal('rabbit',-1.12,fur,cream,pink,teal,light_teal,dark,blue,white)
    fox=animal('fox',1.12,orange,cream,pink,navy,trim,dark,blue,white)
    ball=sphere('single_yellow_ball',(0,0,0),(c.RADIUS,)*3,yellow,'ball',detail=32)
    # One prop, no duplicate ball mesh. A shallow torus around its equator is tied to it.
    bpy.ops.mesh.primitive_torus_add(major_radius=c.RADIUS-.012,minor_radius=.010,major_segments=48,minor_segments=8,location=(0,0,0),rotation=(math.pi/2,0,0))
    stripe=bpy.context.object;stripe.name='ball_seam';stripe.data.materials.append(ball_stripe);stripe['entity_id']='ball'
    for poly in stripe.data.polygons:poly.use_smooth=True
    ground=material('Meadow',(.35,.56,.30));grass1=material('Sage',(.19,.43,.30));grass2=material('Mint',(.30,.62,.44))
    hill=material('Soft hillside',(.35,.59,.48));trunk=material('Tree bark',(.28,.16,.09));leaf=material('Tree leaves',(.14,.39,.24))
    lilac=material('Petal lavender',(.66,.41,.76));petal=material('Petal coral',(.90,.39,.35))
    bpy.ops.mesh.primitive_plane_add(size=200,location=(0,0,0));bpy.context.object.data.materials.append(ground)
    for i,(x,y,z,sx,sy,sz) in enumerate([(-4,5,.2,3.6,2,1.15),(3.4,5.6,.15,3.9,2.4,1.5),(0,7,0,4.3,2,1.7)]):
        sphere('hill'+str(i),(x,y,z),(sx,sy,sz),hill)
    for i,(x,y) in enumerate([(-3.7,1.7),(3.6,2.2)]):
        sphere('trunk'+str(i),(x,y,1.0),(.18,.20,1.1),trunk)
        for j,(dx,dz,sz) in enumerate([(-.45,.23,.73),(.38,.29,.76),(0,.77,.80)]):
            sphere(f'crown{i}_{j}',(x+dx,y,1.7+dz),(sz,.56,sz*.9),leaf if j==0 else grass2)
    for i,(x,y,z) in enumerate([(-2.8,.85,.25),(-2.38,1.1,.30),(2.72,1.3,.28),(3.15,.80,.24),(-2.6,-.4,.18),(2.7,-.4,.17)]):
        sphere('bush'+str(i),(x,y,z),(.40,.32,.28),grass1 if i%2 else grass2)
    for i,(x,y) in enumerate([(-2.42,-.60),(-2.10,-.74),(2.4,-.66),(2.05,-.87),(-2.8,.30),(2.9,.15)]):
        stem=sphere('stem'+str(i),(x,y,.14),(.023,.023,.14),grass1)
        for j in range(5):
            t=2*math.pi*j/5;sphere(f'petal{i}_{j}',(x+.085*math.cos(t),y+.085*math.sin(t),.28),(.063,.063,.047),lilac if i%2 else petal,detail=12)
        sphere('flower_center'+str(i),(x,y,.298),(.055,.055,.04),cream,detail=12)
    world=bpy.data.worlds.new('Garden sky');scene.world=world;world.use_nodes=True
    world.node_tree.nodes['Background'].inputs[0].default_value=(.62,.78,.91,1);world.node_tree.nodes['Background'].inputs[1].default_value=.23
    cam=bpy.data.objects.new('Locked story camera',bpy.data.cameras.new('StoryLens'));scene.collection.objects.link(cam)
    cam.location=(0,-8.4,3.2);track(cam,(0,0,1.18));cam.data.type='ORTHO';cam.data.ortho_scale=6.45;scene.camera=cam
    for name,pos,power,size,color in [('Warm key',(-3,-4,6),850,3.7,(1,.84,.68)),('Cool fill',(4,-2,4),400,4,(.77,.90,1)),('Rim',(0,4,5),900,3,(1,.85,.66))]:
        light=bpy.data.lights.new(name,'AREA');light.energy=power;light.size=size;light.color=color
        obj=bpy.data.objects.new(name,light);scene.collection.objects.link(obj);obj.location=pos;track(obj,(0,0,1))
    scene.render.engine='CYCLES';scene.cycles.device='CPU';scene.cycles.samples=64;scene.cycles.use_denoising=False
    scene.cycles.max_bounces=4;scene.cycles.diffuse_bounces=2;scene.cycles.glossy_bounces=2
    scene.render.resolution_x,scene.render.resolution_y=c.SIZE;scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='PNG';scene.render.image_settings.color_mode='RGB';scene.render.image_settings.compression=25
    scene.view_settings.view_transform='AgX';scene.view_settings.look='AgX - Medium High Contrast';scene.render.fps=c.FPS
    metrics=[];frames=[0,17,35] if quick else range(c.FRAMES)
    for f in frames:
        p=c.pose(f);c.check_pose(p);arm(rabbit,p['rabbit_hand']);arm(fox,p['fox_hand']);ball.location=p['ball'];stripe.location=p['ball']
        rabbit['head'].rotation_euler[1]=p['rabbit_head_tilt'];fox['head'].rotation_euler[1]=p['fox_head_tilt'];fox['tail'].rotation_euler[2]=p['tail_sway']
        bpy.context.view_layer.update()
        visible={k:visibility(scene,k,pos) for k,pos in [('rabbit',(-1.12,0,1.65)),('fox',(1.12,0,1.65)),('ball',p['ball'])]}
        if not all(visible.values()):raise RuntimeError(f'Entity not visible at frame {f}: {visible}')
        scene.render.filepath=str(root/f'frame-{f:03d}.png');bpy.ops.render.render(write_still=True)
        metrics.append({'pose':p,'visible_geometry':visible})
        print('SCENE3D_FRAME',f,visible,flush=True)
    if not quick:
        (root/'trace.json').write_bytes(c.canonical({'schema':3,'frames':metrics,'engine':bpy.app.version_string,'device':'CPU'}))

if __name__=='__main__':
    args=sys.argv[sys.argv.index('--')+1:]
    run(Path(args[0]),len(args)>1 and args[1]=='quick')
