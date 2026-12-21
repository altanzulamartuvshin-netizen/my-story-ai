# SPDX-License-Identifier: GPL-3.0-or-later
"""Original local Blender Workbench preview. Not photogrammetry, not release media."""
import bpy, math, os, sys, json, time
from pathlib import Path
from mathutils import Vector, Matrix
from math import sin,cos,pi
args=sys.argv[sys.argv.index('--')+1:]
P=Path(args[0]).resolve()
sys.path.insert(0,str(Path(__file__).resolve().parent))
from film3d_contract import validate, bind_dialogue, FPS, SIZE, speech_at, viseme_frames, VISEME_SHAPES, load_full_audio, FULL_V5_AUDIO_MODE
draft24 = len(args)>1 and args[1]=='--draft24'
draft_motion = None
T=json.loads((P/'plan.json').read_text())
if draft24:
    import film3d_contract as contract
    from film24_dialogue import assemble
    if any((P/name).exists() or (P/name).is_symlink() for name in
           ('envelope.json','visemes.json','reviewed_voice')):
        raise ValueError('Separate preview inputs required')
    FPS = contract.FPS = 24
    SIZE = (1920,1080)
    lines = json.loads((P/'draft_lines.json').read_text())
    validate(T)
    draft_motion, draft_pcm, draft_receipt = assemble(T,lines,P/'voices')
    del draft_pcm
validation=validate(T)
if not draft24 and not (P/'envelope.json').exists(): bind_dialogue(T,json.loads((P/'approved_dialogue.json').read_text()))
bpy.ops.wm.read_factory_settings(use_empty=True)
s=bpy.context.scene
s.render.engine='BLENDER_WORKBENCH'
s.render.resolution_x,s.render.resolution_y=SIZE
s.render.resolution_percentage=100
s.render.fps=FPS;s.render.image_settings.file_format='PNG';s.render.image_settings.color_mode='RGB';s.render.image_settings.compression=10
s.world=bpy.data.worlds.new('Warm studio');s.world.color=(.72,.62,.57)
s.view_settings.view_transform='Standard'
sh=s.display.shading
sh.light='STUDIO';sh.studio_light='paint.sl';sh.color_type='OBJECT';sh.background_type='WORLD';sh.show_shadows=True;sh.shadow_intensity=.18
sh.show_cavity=True;sh.cavity_type='BOTH';sh.cavity_ridge_factor=.28;sh.cavity_valley_factor=.28
sh.curvature_ridge_factor=.45;sh.curvature_valley_factor=.45;sh.show_specular_highlight=True
s.display.render_aa='FXAA'
def srgb(hexcode):
    h=hexcode.lstrip('#');x=[int(h[i:i+2],16)/255 for i in (0,2,4)]
    return (*[v*.84+.16*(v/12.92 if v<.04045 else ((v+.055)/1.055)**2.4) for v in x],1)
def V(x):return Vector(x)
def clip(x,a=0,b=1):return max(a,min(b,x))
def ease(x):x=clip(x);return x*x*(3-2*x)
def mix(a,b,t):return a+(b-a)*t
def contact_blend(u,start,arrive,depart=1.,end=1.):
    """Smooth reach, hold and release in normalized shot time."""
    approach=ease((u-start)/(arrive-start))
    return approach*(1-ease((u-depart)/(end-depart))) if depart<end else approach
def lerpv(a,b,t):return V(a).lerp(V(b),t)
def rotz(p,yaw):return Matrix.Rotation(yaw,3,'Z')@V(p)
def new_mesh(name,verts,faces,smooth=False):
    m=bpy.data.meshes.new(name);m.from_pydata(verts,[],faces);m.update()
    if smooth:
        for p in m.polygons:p.use_smooth=True
    return m
# shared smooth geometry for all rounded clay-like shapes
bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=16)
tmp=bpy.context.object;BALL=tmp.data
for f in BALL.polygons:f.use_smooth=True
bpy.data.objects.remove(tmp,do_unlink=True)
def obj(name,mesh,color,loc=(0,0,0),scale=(1,1,1),parent=None):
    a=bpy.data.objects.new(name,mesh);s.collection.objects.link(a);a.color=srgb(color)
    if parent:a.parent=parent
    a.location=loc;a.scale=scale
    return a
def ball(name,loc,scale,color,parent=None):
    return obj(name,BALL,color,loc,scale,parent)
def empty(name,parent=None,loc=(0,0,0)):
    a=bpy.data.objects.new(name,None);s.collection.objects.link(a)
    if parent:a.parent=parent
    a.location=loc;return a
def link(name,a,b,r,color,parent=None):
    c=ball(name,V(a).lerp(V(b),.5),(r,r,1),color,parent)
    segment(c,a,b,r);return c
def segment(o,a,b,r):
    a,b=V(a),V(b);vec=b-a;o.location=(a+b)/2
    o.rotation_euler=vec.to_track_quat('Z','Y').to_euler()
    o.scale=(r,r,max(.02,vec.length/2+r*.5))
def bezier_tube(name,pts,r,c,parent=None):
    cv=bpy.data.curves.new(name,'CURVE');cv.dimensions='3D';cv.resolution_u=12;cv.bevel_depth=r;cv.bevel_resolution=3
    sp=cv.splines.new('BEZIER');sp.bezier_points.add(len(pts)-1)
    for a,p in zip(sp.bezier_points,pts):a.co=p;a.handle_left_type='AUTO';a.handle_right_type='AUTO'
    a=bpy.data.objects.new(name,cv);s.collection.objects.link(a);a.color=srgb(c)
    if parent:a.parent=parent
    return a
def flat_mesh(name,verts,faces,c):
    return obj(name,new_mesh(name,verts,faces),c)
class Child:
    def __init__(self,name,girl=False,adult=False):
        self.name=name;self.girl=girl;self.adult=adult;self.root=empty(name);r=self.root
        self.body=empty('Torso',r)
        b=self.body;skin='#E7AE82' if adult else '#F0BC98';hair='#302827'
        self.skin=skin;self.coat='#E7C2A8' if adult else '#FFF4EE';self.sleeve=self.coat
        self.pants='#B78AA5' if adult else skin;self.shoes='#A17991' if adult else '#F0A2C0'
        ball('Soft jacket', (0,.02,.94),(.32,.23,.39),self.coat,b)
        ball('Collar',(0,-.014,1.25),(.18,.17,.12),skin,b)
        if girl:
            for j in range(4):
                ball('Layered lavender skirt',(0,.015,.66+.055*j),(.43-.025*j,.30-.018*j,.11),'#B887DB' if j%2 else '#C8A0E7',b)
            ball('Waist ribbon',(0,-.215,.91),(.26,.035,.043),'#A779CD',b)
            bezier_tube('Necklace',[(-.13,-.23,1.25),(0,-.248,1.10),(.13,-.23,1.25)],.012,'#D8C9AA',b)
        else:
            ball('Sweater collar',(0,-.015,1.23),(.22,.18,.075),'#F2D8C4',b)
        self.head=empty('Head',b,loc=(0,0,1.55));h=self.head
        ball('Rounded face',(0,-.016,0),(.365,.305,.387),skin,h)
        for side in [-1,1]:
            ball('Ear',(side*.356,-.003,-.035),(.075,.057,.095),skin,h)
            ball('Inner ear',(side*.391,-.045,-.036),(.022,.022,.055),'#CC9676',h)
        ball('Hair cap',(0,.045,.205),(.376,.306,.215),hair,h)
        ball('Hair back',(0,.15,.03),(.351,.215,.344),hair,h)
        # sculpted hair locks, forehead left visible
        # Side-parted wavy black bob, visible forehead.
        for side in [-1,1]:
            for j in range(3):
                lock=ball('Rounded bob lock',(side*(.30+.024*j),.015+.035*j,.09-.125*j),(.13,.19,.16),hair,h)
                lock.rotation_euler.y=side*(.25+.12*j)
        for x,z,sx in [(-.22,.24,.19),(-.05,.32,.21),(.18,.275,.16)]:
            lock=ball('Side swept hair',(x,-.115,z),(sx,.185,.12),hair,h)
            lock.rotation_euler.y=.35
        if adult:
            ball('Low bun',(0,.31,-.12),(.23,.19,.20),hair,h)
            for side in [-1,1]:
                x=side*.143
                pts=[(x+.103*cos(i*2*pi/16),-.343,.012+.102*sin(i*2*pi/16)) for i in range(17)]
                bezier_tube('Round eyeglasses',pts,.012,'#493C3C',h)
                bezier_tube('Glasses arm',[(x+side*.10,-.343,.035),(side*.36,-.14,.04)],.010,'#493C3C',h)
            bezier_tube('Glasses bridge',[(-.04,-.351,.02),(0,-.362,.048),(.04,-.351,.02)],.012,'#493C3C',h)
        self.eyes=[]
        for side in [-1,1]:
            x=side*.137
            eye=ball('Eye white',(x,-.282,.009),(.078,.040,.093),'#FFF9E9',h)
            iris=ball('Bright iris',(x+.008,-.317,.005),(.046,.023,.062),'#47392F',h)
            pupil=ball('Pupil',(x+.008,-.336,.005),(.023,.008,.040),'#272926',h)
            light=ball('Eye sparkle',(x+.019,-.342,.031),(.015,.007,.020),'#FFFFFF',h)
            self.eyes.extend([(a,a.scale.z) for a in [eye,iris,pupil,light]])
            ball('Blush',(side*.234,-.252,-.095),(.077,.025,.039),'#E69585',h)
            bezier_tube('Eyebrow',[(x-.07,-.28,.13),(x,-.305,.151),(x+.063,-.28,.14)],.014,hair,h)
        ball('Round nose',(0,-.31,-.063),(.062,.053,.047),'#D79B73',h)
        self.frown=bezier_tube('Frown',[(-.065,-.288,-.179),(0,-.322,-.136),(.065,-.288,-.179)],.014,'#8A514D',h)
        self.smile=bezier_tube('Smile',[(-.068,-.282,-.145),(0,-.322,-.176),(.069,-.282,-.145)],.014,'#8A514D',h)
        self.mouth=ball('Speech mouth',(0,-.311,-.158),(.043,.015,.014),'#703E3B',h)
        self.mouth.hide_render=True
        self.arms={};self.legs={}
        for side in [-1,1]:
            self.arms[side]=[ball('Upper sleeve',(0,0,0),(.08,)*3,self.sleeve,r),ball('Forearm',(0,0,0),(.065,)*3,self.skin,r),ball('Hand',(0,0,0),(.085,.073,.083),self.skin,r)]
            self.legs[side]=[ball('Upper leg',(0,0,0),(.100,)*3,self.pants,r),ball('Lower leg',(0,0,0),(.09,)*3,self.pants,r),ball('Shoe',(0,0,0),(.126,.22,.10),self.shoes,r)]
        self.hands={}
    def hide(self):
        self.root.location=(0,100,-20)
    def world(self,p):
        return V(self.root.location)+rotz(V(p)*self.root.scale.x,self.yaw)
    def local(self,p):
        return rotz(V(p)-V(self.root.location),-self.yaw)/self.root.scale.x
    def pose(self,x,y,yaw,t,talk=0,walk=0,crouch=0,targets=None,carry_side=None,raise_amt=0,wave=0,joy=0,look=0,expression="happy",breath=0,target_blend=1.,embrace=None):
        targets=targets or {};self.yaw=yaw
        hop=.10*abs(sin(t*6))*joy;bob=.025*abs(sin(t*9))*walk
        self.root.location=(x,y,hop+bob);self.root.rotation_euler.z=yaw
        drop=.43*crouch
        self.body.location=(0,-.07*crouch,-drop)
        self.body.rotation_euler.x=-.12*crouch;self.body.scale=(1+.025*breath,1+.06*breath,1+.025*breath)
        lean=V((0,0,0))
        if embrace:
            lean=rotz(V(embrace[0]),-yaw)/self.root.scale.x
            self.body.location+=lean
        self.head.rotation_euler.z=look+(.036*sin(2*t+2*int(self.root.location.x>0)) if draft24 else 0);self.head.rotation_euler.x=-.09*crouch+.05*sin(t*2)+(.15 if expression=="upset" else 0)
        if embrace:
            self.head.rotation_euler.x+=embrace[1]
            self.head.rotation_euler.y=embrace[2]
        else:
            self.head.rotation_euler.y=0
        self.reaches=[]
        phase=sin(t*9)
        blink=((t+(.65 if draft24 and x>0 else 0))%3.5)<.10 and t>.15
        for a,n in self.eyes:a.scale.z=n*(.10 if blink else 1)
        self.smile.hide_render=talk>.10 or expression in ("upset","confused")
        self.frown.hide_render=talk>.10 or expression not in ("upset","confused")
        self.mouth.hide_render=talk<=.10
        self.mouth.scale.z=.018+.045*talk;self.mouth.scale.x=.048+.005*talk
        for side in [-1,1]:
            hip=V((side*.135,.025,.67-drop))
            swing=side*phase*walk
            foot=V((side*(.15+.045*crouch),.22*swing-.10*crouch,.11+.13*max(0,-swing)))
            if embrace:
                # The supporting feet stay fixed as the torso inclines.
                foot.z=.118+embrace[3]/self.root.scale.x
            knee=hip.lerp(foot,.52)+V((side*.09*crouch,-.09-.13*crouch,0))
            a,b,shoe=self.legs[side]
            segment(a,hip,knee,.095);segment(b,knee,foot,.086)
            shoe.location=foot+V((0,-.065,-.018))
            shoulder=V((side*.275,-.015,1.12-drop))
            hand=V((side*.345,-.02+.15*swing,.73-drop))
            if carry_side==side:hand=V((side*.38,-.24,1.0-drop))
            if raise_amt:
                hand=lerpv(hand,(side*.48,-.22,1.85-drop),raise_amt)
            if wave and side==1:
                hand=lerpv(hand,(.46+.06*sin(t*10),-.22,1.65+.09*sin(t*10)-drop),wave)
            shoulder+=lean
            hand+=lean
            if side in targets:hand=lerpv(hand,self.local(targets[side]),target_blend)
            elbow=shoulder.lerp(hand,.5)+V((side*.075,.025,-.015))
            if embrace:
                delta=hand-shoulder
                distance=delta.length
                direction=delta.normalized()
                span=min(distance,.52)
                hand=shoulder+direction*span
                # Solve the equal-length upper/lower arm triangle in a stable bend plane.
                pole=V((side*.72,.42,-.79))
                bend=(pole-direction*direction.dot(pole)).normalized()
                elbow=shoulder.lerp(hand,.5)+bend*math.sqrt(max(0,.26**2-(span/2)**2))
                self.reaches.append(round(span,5))
            a,b,h=self.arms[side];segment(a,shoulder,elbow,.090);segment(b,elbow,hand,.067);h.location=hand
            self.hands[side]=self.world(hand)
        return self.hands
class Rabbit:
    def __init__(self):
        self.root=empty('Rabbit');r=self.root
        ball('Cotton body',(0,.04,.37),(.275,.23,.34),'#FFFAEA',r)
        ball('Cotton tummy',(0,-.166,.35),(.20,.095,.23),'#F1EDDC',r)
        ball('Round tail',(0,.26,.3),(.135,.13,.13),'#FCF7E8',r)
        self.head=empty('Rabbit head',r,(0,-.025,.80))
        h=self.head
        ball('Rabbit head',(0,0,0),(.31,.265,.274),'#FFF9E8',h)
        for side in [-1,1]:
            ball('Cheek',(side*.123,-.213,-.058),(.13,.075,.115),'#FFF8E9',h)
            ball('Flushed cheek',(side*.205,-.221,-.035),(.06,.016,.03),'#E8B3B0',h)
            ball('Black eye',(side*.11,-.25,.045),(.047,.024,.064),'#3B4743',h)
            ball('Eye highlight',(side*.11+.012,-.27,.068),(.013,.007,.02),'#FFFFFF',h)
        ball('Little nose',(0,-.287,-.035),(.049,.024,.034),'#D39592',h)
        self.smile=bezier_tube('Rabbit smile',[(-.053,-.27,-.079),(0,-.30,-.105),(.053,-.27,-.079)],.012,'#986D68',h)
        self.mouth=ball('Rabbit speech',(0,-.288,-.102),(.034,.02,.013),'#906661',h)
        self.ears=[]
        for side in [-1,1]:
            e=empty('Flexible ear',h,(side*.13,.015,.205));self.ears.append((side,e))
            ball('Long ear',(0,0,.22),(.105,.084,.278),'#FFF9EB',e)
            ball('Pink inner ear',(0,-.065,.23),(.059,.026,.21),'#EAC1BF',e)
        for side in [-1,1]:
            b=ball('Bow wing',(side*.115,-.205,.61),(.118,.048,.060),'#76A9D3',r);b.rotation_euler.y=side*.4
        ball('Bow knot',(0,-.241,.61),(.054,.043,.056),'#5089B1',r)
        self.paws={};self.feet=[]
        for side in [-1,1]:
            self.paws[side]=[ball('Foreleg',(0,0,0),(.072,)*3,'#F4EEDC',r),ball('Paw',(0,0,0),(.09,.08,.08),'#FFFAEA',r)]
            self.feet.append(ball('Rabbit foot',(side*.16,-.09,.09),(.16,.205,.09),'#FFFAEA',r))
    def hide(self):self.root.location=(0,100,-20)
    def pose(self,x,y,yaw,t,talk=0,hop=0,sniff=0,target=None,hold=0,raise_amt=0):
        z=.17*abs(sin(t*7.0))*hop;self.root.location=(x,y,z);self.root.rotation_euler.z=yaw
        self.head.location=(0,-.12*sniff,.80-.20*sniff)
        self.head.rotation_euler.x=.25*sniff
        self.smile.hide_render=talk>.10;self.mouth.hide_render=talk<=.10;self.mouth.scale.z=.016+.036*talk
        for side,e in self.ears:e.rotation_euler.y=side*(.15+.07*sin(t*5+side))
        self.hand=None
        for side in [-1,1]:
            start=V((side*.20,-.06,.46))
            hand=V((side*.235,-.18,.24))
            if side==1:
                if hold:hand=V((.31,-.26,.64))
                if raise_amt:hand=lerpv(hand,(.38,-.17,1.11),raise_amt)
                if target is not None:hand=rotz(V(target)-V(self.root.location),-yaw)
                self.hand=V(self.root.location)+rotz(hand,yaw)
            a,b=self.paws[side];segment(a,start,hand,.065);b.location=hand
        return self.hand
# A single consistent original playroom and two background variants.
def cube(name,loc,scale,col):
    bpy.ops.mesh.primitive_cube_add(size=1,location=loc)
    o=bpy.context.object;o.name=name;o.scale=scale;o.color=srgb(col)
    return o
cube('Oak floor',(0,0,-.10),(18,14,.18),'#E2C1A1')
cube('Cream wall',(0,3.2,2.5),(18,.15,5),'#F0DFCC')
cube('Side wall',(-5.5,0,2.5),(.12,7,5),'#EEDAC5')
room_start=set(bpy.data.objects)
ball('Lavender rug',(0,.0,.025),(3.15,2.4,.035),'#DAC3D9')
for x in [-3.7,-2.5]:
    cube('Window glass',(x,3.09,2.88),(1.12,.06,1.7),'#B0D4DD')
    cube('Window rail',(x,3.04,2.88),(1.15,.07,.055),'#F8E7CB')
    cube('Window divider',(x,3.04,2.88),(.055,.07,1.8),'#F8E7CB')
for x in [-4.35,-1.85]:
    ball('Soft curtain',(x,3.03,2.8),(.35,.13,1.07),'#D7AAC3')
cube('Bookcase',(2.9,2.67,1.25),(1.85,.72,2.45),'#BA906D')
for z in [.3,1.0,1.7,2.45]:
    cube('Shelf',(2.9,2.25,z),(1.85,.63,.10),'#E3BC8C')
for x in [2.2,3.62]:
    cube('Side board',(x,2.18,1.4),(.12,.65,2.1),'#C59C77')
for i in range(10):
    cube('Story book',(2.28+i*.125,2.11,.69),(.10,.30,.55),['#CA91B0','#88B5B4','#E7C579','#7C99B5'][i%4])
ball('Cushion',( -3.2,1.0,.33),(.75,.47,.33),'#CCA1CB')
ball('Cushion',(-2.8,1.7,.28),(.61,.42,.25),'#E5A9B8')
playroom_objects=set(bpy.data.objects)-room_start
# Shelf toy and distinct requested ball.
toyroot=empty('Teddy');toy=[]
for nm,loc,scale,col in [('body',(0,0,.22),(.15,.14,.19),'#C49364'),('head',(0,-.015,.46),(.16,.14,.14),'#C49364'),('muzzle',(0,-.145,.43),(.075,.035,.055),'#F2D1A0')]:
    toy.append(ball(nm,loc,scale,col,toyroot))
for side in [-1,1]:
    ball('Teddy ear',(side*.13,0,.57),(.07,.05,.07),'#C49364',toyroot)
    ball('Teddy eye',(side*.055,-.148,.48),(.022,.014,.027),'#493A2D',toyroot)
    ball('Teddy foot',(side*.09,-.04,.095),(.085,.105,.08),'#C49364',toyroot)
ballobj=ball('Pink play ball',(2.76,2.05,1.91),(.185,.185,.185),'#ED85AF')
# A raised low shelf so the girl visibly cannot reach it.
cube('Toy shelf',(1.8,1.3,1.60),(1.7,.72,.11),'#D9AE89')
for xx in [1.02,2.58]:
    cube('Toy shelf leg',(xx,1.3,.80),(.09,.65,1.65),'#D9AE89')
playroom_objects |= set(o for o in bpy.data.objects if o.name.startswith('Toy shelf'))
# Distinct practical sets; no changes to character geometry.
kitchen_start=set(bpy.data.objects)
cube('Kitchen counter',(1.45,2.12,.68),(3.0,.90,1.27),'#B3CCC1')
cube('Countertop',(1.45,2.12,1.35),(3.10,1.0,.12),'#F1DBC0')
for x in [.51,1.47,2.43]:
    cube('Kitchen cabinet',(x,1.65,.69),(.84,.055,1.11),'#C6DDD3')
    ball('Cabinet handle',(x+.28,1.59,.82),(.035,.025,.075),'#A38B76')
ball('Mixing bowl',(1.11,1.76,1.48),(.30,.27,.13),'#CE8A9A')
ball('Counter bowl rim',(1.11,1.76,1.57),(.30,.27,.045),'#F4D4C6')
cube('Kitchen backsplash',(1.55,2.99,2.05),(3.2,.09,1.2),'#E4EAD8')
for x in [-3.3,-2.3]:
    cube('Kitchen window',(x,3.08,2.6),(.92,.045,1.35),'#93B9D0')
kitchen_objects=set(bpy.data.objects)-kitchen_start
bed_start=set(bpy.data.objects)
cube('Bed frame',(-2.53,1.58,.32),(2.5,1.6,.52),'#CDB496')
cube('Bed mattress',(-2.53,1.58,.66),(2.50,1.58,.25),'#F4E6D9')
ball('Lavender quilt',(-2.25,1.53,.82),(1.06,.77,.18),'#AE91C4')
ball('Pillow',(-3.38,1.64,.93),(.45,.51,.15),'#F4D7D5')
cube('Bed headboard',(-3.84,1.58,.80),(.18,1.60,1.3),'#D1BAA2')
cube('Night window',(2.3,3.10,2.7),(2.05,.06,1.65),'#61789C')
ball('Moon',(2.44,3.018,2.95),(.30,.045,.30),'#F4E6AA')
for x,z in [(1.64,3.18),(2.03,2.45),(2.97,3.15),(2.94,2.55)]:
    ball('Night star',(x,3.00,z),(.038,.02,.038),'#FAE4C0')
cube('Bedside table',(1.9,1.76,.5),(.67,.62,1.04),'#C59F89')
ball('Lamp base',(1.9,1.74,1.06),(.15,.15,.06),'#D79BB4')
link('Lamp stem',(1.9,1.74,1.08),(1.9,1.74,1.34),.035,'#C79883')
ball('Warm lamp shade',(1.9,1.74,1.44),(.24,.24,.20),'#F7D8A8')
bed_objects=set(bpy.data.objects)-bed_start
# Props for concrete guesses, visible on the floor, not a thought bubble.
carrot=empty('Carrot prop',loc=(-1.9,-.45,.12))
rootcar=ball('Carrot',(0,0,.02),(.064,.14,.055),'#F09A48',carrot)
for k in [-1,1]:ball('Carrot leaf',(k*.03,.14,.08),(.038,.095,.032),'#82B675',carrot)
water=empty('Water cup',loc=(-1.51,-.63,.14))
ball('Blue cup',(0,0,0),(.11,.11,.14),'#9BC7D8',water)
ball('Cup rim',(0,0,.13),(.112,.112,.035),'#E7F4F3',water)
G=Child('Girl',True); M=Child('Mother',False,True); R=Rabbit()
M.root.scale=(1.43,)*3
bpy.ops.object.camera_add()
cam=bpy.context.object;s.camera=cam;cam.data.type='ORTHO';cam.data.lens=45
def camera(target,scale=5.1,angle=0):
    target=V(target);cam.location=target+V((angle,-8,2.30))
    cam.rotation_euler=(target-cam.location).to_track_quat('-Z','Y').to_euler();cam.data.ortho_scale=scale
def face(x,y,otherx,othery):
    return math.atan2(otherx-x,-(othery-y))
def animate(shot,frame,globalframe,envelope,visemes=None,full_audio=None):
    n=shot['frames'];u=frame/max(n-1,1);t=frame/FPS;a=shot['action']
    if draft24 and a=='hug_mother' and shot['id']>1:
        previous=T['shots'][shot['id']-2]
        if previous['action']=='bedtime':
            t+=previous['frames']/FPS
    speaker,talk=speech_at(shot,frame)
    shape=visemes[frame] if visemes is not None else None
    if envelope is not None:
        # Separate single-actor audio audition; no silent pacing fallback.
        speaker=shot['lines'][0]['role'];talk=envelope[frame] if frame<len(envelope) else 0
    if full_audio is not None:
        cue=full_audio[globalframe];speaker=cue['speaker'];shape=cue['viseme']
    if shape is not None:talk=0 if draft24 and shape=='A' else VISEME_SHAPES[shape][0]
    play_on=a not in ('walk','wait_play','bedtime','hug_mother','ending')
    kitchen_on=a in ('walk','wait_play')
    bed_on=a in ('bedtime','hug_mother','ending')
    for o in playroom_objects:o.hide_render=not play_on
    for o in kitchen_objects:o.hide_render=not kitchen_on
    for o in bed_objects:o.hide_render=not bed_on
    s.world.color=(.58,.58,.69) if bed_on else (.72,.62,.57)
    for o in carrot.children:o.hide_render=a!='guess'
    for o in water.children:o.hide_render=a!='guess'
    g=(-.85,-.15);m=(1.15,.18);r=(.18,-.6)
    gy=.37;my=-.56;ry=-.05
    g_c=0;m_c=.82;g_w=0;g_expr='happy';m_expr='happy';g_joy=0;rr_hop=0;breath=0
    targets={};mtargets={};raise_g=0;raise_r=0;g_reach=1.;m_reach=1.
    # Keep the prop centered on its support surface.
    ballpos=(1.84,1.18,1.655+ballobj.scale.z);toypos=(2.27,1.18,1.655-.03)
    focus=(.05,.0,1.12);scale=5.15
    if a=='intro':
        g=(-1.4+.45*ease(u),-.12);g_w=.7 if u<.8 else 0
        r=(.95-.69*ease(u),-.4);rr_hop=.9;g_joy=.35
    elif a=='want':
        g=(-.4,-.10);m=(1.2,.22);gy=.90;g_expr='upset';raise_g=.60+.20*sin(t*4);r=(-1.45,-.46);focus=(.5,.2,1.2);scale=4.65
    elif a=='wrong':
        g=(-.85,-.1);g_expr='upset';gy=.6;m=(.85,.2)
        toypos=(.80-.58*ease(u),-.18,1.08);mtargets[-1]=V(toypos)+V((.09,.02,.22));g_joy=.1
    elif a=='confused':
        g_expr='upset';m_expr='confused';gy=.8;my=-.8;g_c=.12;m_c=1;focus=(.08,-.1,1.20);scale=3.9
    elif a=='rabbit_arrives':
        r=(.9-.69*ease(u),-.48);rr_hop=(1-ease(u*2));g_c=.55;raise_r=.5;my=-.2
        focus=(-.15,-.1,1.10);scale=4.7
    elif a=='guess':
        g_c=.64;raise_r=.75 if u>.72 else .2;g_expr='confused';gy=.55
        if speaker=='girl':
            if draft24:
                # Point towards each prop. Keep the elbow flexed as the wrist
                # approaches the reach limit, ease the arm back between lines.
                line=next(l for l in shot['lines'] if l['start']<=frame<l['end'])
                elapsed=frame-line['start']
                left=line['end']-frame-1
                g_reach=ease(min(elapsed,left)/6)
                first=line is shot['lines'][0] and len(shot['lines'])>1
                prop=V((-1.85 if first else -1.51,-.46,.31))
                shoulder=V((*g,0))+rotz(V((-.275,-.015,1.12-.43*g_c)),gy)
                targets[-1]=shoulder+(prop-shoulder).normalized()*.49
            else:
                targets[-1]=V((-1.85 if u<.40 else -1.51,-.46,.31))
        focus=(-.15,-.2,1.10);scale=4.7
    elif a=='hug_rabbit':
        g_reach=contact_blend(u,.09,.38,.76,1.)
        g=(mix(-.71,-.56,ease(u/.38)),-.10);g_c=.58+.06*g_reach;r=(.0,-.48);gy=.75
        for side in [-1,1]: targets[side]=V((r[0]+side*.25,r[1]-.055,.50))
        g_joy=.12;focus=(-.1,-.12,1.10);scale=4.6
    elif a=='breathe_ask':
        g_c=.68*(1-ease((u-.35)*3));breath=.5+.5*sin(t*2.5);gy=.65
        g_expr='calm';raise_g=.75*ease((u-.40)*3);focus=(.08,-.1,1.13);scale=4.5
    elif a=='handoff':
        g=(-.65,-.10);m=(.72,.1);g_joy=.15
        transfer=ease((u-.20)/.56)
        ballpos=(mix(.50,-.36,transfer),-.50,mix(1.20,1.07,transfer)+.045*sin(pi*transfer))
        g_reach=ease((u-.20)/.28);m_reach=1-ease((u-.54)/.28)
        grip=ballobj.scale.x+.04
        mtargets[-1]=V(ballpos)+V((grip,0,0))
        targets[1]=V(ballpos)+V((-grip,0,0))
        focus=(.0,-.15,1.18);scale=4.1
    elif a=='walk':
        g=(-1.90+1.22*ease(u*1.25),-.12);g_w=.8 if u<.78 else 0;gy=.72
        m=(1.18,.59);m_c=.1;mtargets[1]=V((1.11,1.25,1.46));ballpos=(g[0]+.32,-.46,.9);targets[1]=V(ballpos)+V((-.12,.02,0))
        focus=(.0,.1,1.45);scale=5.5
    elif a=='wait_play':
        g=(-.84,-.12);g_c=ease(u*2)*.9;m_c=.35+.62*ease((u-.60)*5)
        if u<.6:mtargets[1]=V((1.11,1.25,1.39))
        r=(.05,-.6);ballpos=(-.43+1.00*ease((u-.65)*3),-.68,ballobj.scale.z-.01);g_expr='calm'
        focus=(.0,-.1,1.0);scale=4.7
    elif a in ('bedtime','hug_mother'):
        g=(-.50,-.12);g_c=.82;m=(.35,.15);m_c=1;r=(-1.35,-.40);gy=.75;my=-.50
        g_reach=m_reach=(contact_blend(u,.08,.42,.78,1.) if a=='hug_mother'
                          else contact_blend(u,.59,.83))
        g=(g[0]+.075*g_reach,g[1]+.035*g_reach)
        m=(m[0]-.075*m_reach,m[1]-.035*m_reach)
        for side in [-1,1]:
            targets[side]=V((m[0]+side*.25,m[1]-.29,1.08))
            mtargets[side]=V((g[0]+side*.21,g[1]-.14,.73))
        focus=(-.07,-.04,1.17);scale=4.6
    elif a=='ending':
        g=(-.58,-.1);m=(.58,.08);r=(-1.25,-.40);g_c=.48;m_c=.92;g_joy=.12
        focus=(0,0,1.05);scale=4.25+.65*u
    if envelope is not None:
        g=(-4.0,.1);m=(4.0,.2);r=(0,-.35);ry=.04;rr_hop=0;raise_r=.28
        focus=(0,-.35,.80);scale=1.95
    gp=mp=None
    gl=ml=0.
    if draft24 and a=='hug_rabbit':
        g=(-.63,-.13);gy=.94;g_c=.61;g_joy=0
        r=(.0,-.48);ry=-.24
        gp=((.12*g_reach,-.04*g_reach,0),.24+.06*g_reach,.10*g_reach,.058)
        mp=((0,0,0),.24,0,.056)
        gl=.045;ml=-.20
        targets={-1:V((-.30,-.60,.56)),1:V((-.205,-.275,.50))}
        focus=(-.06,-.12,1.19);scale=5.12
    elif draft24 and a in ('bedtime','hug_mother'):
        # Start and end the two cuts in the same supported stance.
        g=(-.46,-.22);m=(.36,.13);gy=1.05;my=-1.03
        g_c=.82;m_c=1.;r=(-1.40,-.4);ry=.32
        h=contact_blend(u,.22,.49,.82,1.) if a=='hug_mother' else 0.
        comfort=contact_blend(u,.30,.50,.68,.95) if a=='bedtime' else 0.
        g_reach=h;m_reach=h or comfort
        gp=((.135*h,.025*h,0),-.25+.13*h,.115*h,-.010)
        mp=((- .145*h-.06*comfort,-.05*h,0),.39+.06*h,-.14*h,-.010)
        gl=-.15+.09*h;ml=.18-.13*h
        targets={-1:V((-.02,-.27,.79)),1:V((.04,.155,.89))}
        if a=='bedtime':
            mtargets={-1:V((-.255,-.11,.90))}
        else:
            mtargets={-1:V((-.41,.08,.94)),1:V((-.275,-.515,.88))}
        focus=(-.07,-.04,1.10);scale=4.72
    gt= talk if speaker=='girl' else 0;mt=talk if speaker=='mother' else 0;rt=talk if speaker=='rabbit' else 0
    G.pose(*g,gy,t,talk=gt,walk=g_w,crouch=g_c,targets=targets,raise_amt=0 if targets else raise_g,joy=g_joy,expression=g_expr,breath=breath,target_blend=g_reach,look=gl,embrace=gp)
    M.pose(*m,my,t,talk=mt,crouch=m_c,targets=mtargets,expression=m_expr,target_blend=m_reach,look=ml,embrace=mp)
    R.pose(*r,ry,t,talk=rt,hop=rr_hop,raise_amt=raise_r)
    if draft24 and a=='hug_mother':
        # Brief shared blink after the reply.
        if speaker is None:
            blink=contact_blend(u,.975,.988,.995,1.)
            for actor in (G,M):
                for eye,normal in actor.eyes:
                    eye.scale.z=min(eye.scale.z,normal*(1-.87*blink))
    if gp:
        R.root.location.z=gp[3]
        R.head.rotation_euler.z=-.18 if a=='hug_rabbit' else .15
    else:
        R.head.rotation_euler.z=0
    if shape is not None and speaker is not None:
        actor={'girl':G,'mother':M,'rabbit':R}[speaker]
        _,w,h=VISEME_SHAPES[shape]
        factor=.75 if speaker=='rabbit' else 1.0
        actor.mouth.scale.x=w*factor;actor.mouth.scale.z=h*factor
        if full_audio is None:
            actor.mouth.hide_render=shape=='X';actor.smile.hide_render=shape!='X'
        elif shape!='X' and not (draft24 and shape=='A'):
            actor.mouth.hide_render=False;actor.smile.hide_render=True
            if hasattr(actor,'frown'):actor.frown.hide_render=True
    ballobj.location=ballpos;toyroot.location=toypos
    ballobj.hide_render=envelope is not None or not (play_on or kitchen_on)
    for o in toyroot.children:o.hide_render=envelope is not None or not play_on
    if draft24:
        # Leave headroom above the adult and keep floor props within frame.
        if a=='confused':
            focus=(.08,-.1,1.17);scale=4.73
        elif a=='guess':
            focus=(-.15,-.2,1.16);scale=5.12
        elif a=='handoff':
            focus=(0,-.15,1.18);scale=5.02
        elif a=='wait_play':
            lower=ease((u-.60)*5)
            focus=(0,-.1,1.33-.19*lower);scale=5.78-.74*lower
    camera(focus,scale,angle=.18*sin(u*pi))
    pose_check={}
    if gp:
        for actor,name in [(G,'girl'),(M,'mother')]:
            pose_check[name]={'feet':[list(actor.world(leg[2].location)) for leg in actor.legs.values()],
                              'arms':actor.reaches,'head':list(actor.head.rotation_euler),
                              'target_error':[round((actor.hands[side]-point).length,6)
                              for side,point in (targets if actor==G else mtargets).items()]}
    return {'pose_check':pose_check,'frame':globalframe,'shot':shot['id'],'speaker':speaker,'mouth_energy':round(talk,4),'viseme':shape,'girl_position':list(G.root.location),'mother_position':list(M.root.location),'rabbit_position':list(R.root.location),'girl_crouch':g_c,'girl_expression':g_expr,'girl_hands':{str(k):list(v) for k,v in G.hands.items()},'ball_position':list(ballobj.location),'ball_visible':not ballobj.hide_render,'reach':{'girl':round(g_reach,4),'mother':round(m_reach,4)},'mother_hands':{str(k):list(v) for k,v in M.hands.items()}}
# Optional prevalidated audio audition envelope (never on full film plan).
envelope=None
if (P/'envelope.json').exists():
    envelope=json.loads((P/'envelope.json').read_text())
    if len(T['shots'])!=1 or len(T['shots'][0]['lines'])!=1 or len(envelope)!=T['shots'][0]['frames'] or any(type(x) not in (float,int) or not 0<=x<=1 for x in envelope):
        raise ValueError('Invalid single-audition audio envelope')
visemes=None
if (P/'visemes.json').exists():
    if envelope is None: raise ValueError('Timed visemes require an audio audition')
    visemes=viseme_frames(json.loads((P/'visemes.json').read_text()),P/'audition.wav',len(envelope))
full_audio=draft_motion
full_path=P/'reviewed_voice'
if full_path.exists() or full_path.is_symlink():
    if envelope is not None or visemes is not None: raise ValueError('Full audio and a single audition cannot be combined')
    full_audio=load_full_audio(P,T)[0]['frames']
subset=None
if draft24 and len(args)>2:
    if len(args)!=3 or not args[2].startswith('--shots='):
        raise ValueError('use --shots=1,2 in a separate draft folder')
    subset=[int(n) for n in args[2][8:].split(',')]
    if sorted(set(subset))!=subset or not set(subset)<={s['id'] for s in T['shots']}:
        raise ValueError('invalid shot list')
    draft_receipt['shots']=subset
    draft_receipt['mode']='DRAFT_24FPS_PATCH'
out=P/'frames'
if draft24:
    import hashlib
    state=P/'draft24_receipt.json'
    draft_receipt['plan_sha256']=hashlib.sha256((P/'plan.json').read_bytes()).hexdigest()
    draft_receipt['renderer_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    draft_receipt['blender']=bpy.app.version_string
    if out.is_symlink() or state.is_symlink(): raise ValueError('unsafe path')
    if state.exists():
        if json.loads(state.read_text())!=draft_receipt: raise ValueError('draft changed')
    else:
        if out.exists(): raise ValueError('unbound frames')
        with state.open('x') as f:json.dump(draft_receipt,f)
    s.render.image_settings.compression=4
out.mkdir(exist_ok=draft24)
trace=[];began=time.monotonic();k=0
for shot in T['shots']:
    if subset and shot['id'] not in subset:
        k+=shot['frames']
        continue
    for i in range(shot['frames']):
        trace.append(animate(shot,i,k,envelope,visemes,full_audio))
        if subset:
            bpy.context.view_layer.update()
            # Measure projected vertical extents of the actual hair geometry.
            view=cam.matrix_world.inverted()
            top=max((view @ obj.matrix_world @ v.co).y
                    for obj in M.head.children if obj.name.startswith(('Hair cap','Side swept hair'))
                    for v in obj.data.vertices)
            trace[-1]['headroom_px']=round(540-top*1920/cam.data.ortho_scale,2)
        dest=out/f'{k:05d}.png'
        if draft24 and dest.exists():
            if dest.is_symlink() or not dest.is_file(): raise ValueError('unsafe frame')
            with dest.open('rb') as f:
                f.seek(-12,2)
                if f.read()!=bytes.fromhex('0000000049454e44ae426082'):raise ValueError('bad frame')
            k+=1
            continue
        s.render.filepath=str(out/f'{k:05d}.part.png') if draft24 else str(dest)
        bpy.ops.render.render(write_still=True)
        if draft24:Path(s.render.filepath).replace(dest)
        k+=1
    print('SHOT_DONE',shot['id'],k,validation['frames'],'elapsed',round(time.monotonic()-began,1),flush=True)
(P/'trace.json').write_text(json.dumps({'renderer':bpy.app.version_string,'mode':'DRAFT_24FPS_PATCH' if subset else 'DRAFT_24FPS_PHONETIC' if draft24 else FULL_V5_AUDIO_MODE if full_audio is not None else 'TIMED_VISEME_AUDITION' if visemes is not None else 'AUDIO_ENVELOPE_AUDITION' if envelope is not None else 'SILENT_PACING_PREVIS','frames':trace}))

