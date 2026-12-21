"""Private look development. Blender 4.3, Cycles CPU, no network or external assets."""
import bpy as b
from math import sin,cos,sqrt,exp,pi,tau,radians
from mathutils import Vector
import random, os, sys
from pathlib import Path
rng=random.Random(20261221)
R=rng.uniform
V=Vector
b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
s.cycles.use_denoising=False
s.cycles.max_bounces=4
s.cycles.diffuse_bounces=2
s.cycles.glossy_bounces=2
s.cycles.sample_clamp_indirect=3
s.world=b.data.worlds.new('Sky')
s.world.use_nodes=True
s.world.node_tree.nodes['Background'].inputs[0].default_value=(.54,.62,.86,1)
s.world.node_tree.nodes['Background'].inputs[1].default_value=.36
s.view_settings.view_transform='AgX'
s.view_settings.look='AgX - Medium High Contrast'
s.view_settings.exposure=.18
def col(c):
    return tuple((int(c[i:i+2],16)/255)**2.2 for i in (0,2,4))+(1,)
def mat(c,rough=.5,tex=0,glow=0,silk=0,metal=0):
    m=b.data.materials.new(c)
    m.use_nodes=True
    n=m.node_tree.nodes
    l=m.node_tree.links.new
    p=n['Principled BSDF']
    p.inputs['Base Color'].default_value=col(c)
    p.inputs['Roughness'].default_value=rough
    p.inputs['Metallic'].default_value=metal
    p.inputs['Sheen Weight'].default_value=silk
    if glow:
        p.inputs['Emission Color'].default_value=col(c)
        p.inputs['Emission Strength'].default_value=glow
    if tex:
        x=n.new('ShaderNodeTexCoord')
        noise=n.new('ShaderNodeTexNoise')
        noise.inputs['Scale'].default_value=tex
        noise.inputs['Detail'].default_value=3
        l(x.outputs['Object'],noise.inputs[0])
        bump=n.new('ShaderNodeBump')
        bump.inputs['Strength'].default_value=.56
        bump.inputs['Distance'].default_value=.038
        l(noise.outputs[0],bump.inputs['Height'])
        l(bump.outputs[0],p.inputs['Normal'])
        mix=n.new('ShaderNodeMixRGB')
        mix.inputs[1].default_value=tuple(i*.59 for i in col(c)[:3])+(1,)
        mix.inputs[2].default_value=col(c)
        l(noise.outputs[0],mix.inputs[0])
        l(mix.outputs[0],p.inputs['Base Color'])
    return m
def obj(name,data,par=None,xyz=(0,0,0),rot=(0,0,0)):
    o=b.data.objects.new(name,data)
    s.collection.objects.link(o)
    o.parent=par
    o.location=xyz
    o.rotation_euler=rot
    return o
def node(name,pos,par=None,rot=(0,0,0)):return obj(name,None,par,pos,rot)
def mesh(name,verts,faces,m,parent=None,sub=0):
    d=b.data.meshes.new(name)
    d.from_pydata(verts,[],faces)
    d.materials.append(m)
    d.polygons.foreach_set('use_smooth',[True]*len(faces))
    o=obj(name,d,parent)
    if sub:
        mod=o.modifiers.new('soft','SUBSURF')
        mod.render_levels=sub
    return o
def grid(name,m,parent,rows,n,fn,sub=0):
    verts=[fn(i,j*tau/n) for i in range(rows) for j in range(n)]
    faces=[(i*n+j,i*n+(j+1)%n,(i+1)*n+(j+1)%n,(i+1)*n+j) for i in range(rows-1) for j in range(n)]
    return mesh(name,verts,faces,m,parent,sub)
balls={}
def ball(par,m,pos,r,rot=(0,0,0),name='soft'):
    if isinstance(r,(int,float)): r=(r,)*3
    k=(m,max(r)>.155)
    if k not in balls:
        n=36 if k[1] else 18
        def pt(i,t):
            a=pi*(i/n*2-.5)
            return cos(t)*cos(a),sin(t)*cos(a),sin(a)
        o=grid(name,m,par,n//2+1,n,pt)
        balls[k]=o.data
    else:o=obj(name,balls[k],par)
    o.scale=r
    o.location=pos
    o.rotation_euler=rot
    return o
def box(m,pos,d,be=.03,rot=(0,0,0),par=None):
    o=mesh('joinery',[(d[0]*x/2,d[1]*y/2,d[2]*z/2) for x in (-1,1) for y in (-1,1) for z in (-1,1)],
        [(0,1,3,2),(4,6,7,5),(0,4,5,1),(2,3,7,6),(1,5,7,3),(0,2,6,4)],m,par)
    o.location=pos
    o.rotation_euler=rot
    o.data.polygons.foreach_set('use_smooth',[False]*6)
    if be:
        q=o.modifiers.new('round','BEVEL')
        q.width=be
        q.segments=5
        q.harden_normals=True
    return o
def curve(par,m,pts,w,r=None,name='line'):
    d=b.data.curves.new(name,'CURVE')
    d.dimensions='3D'
    d.resolution_u=5
    d.bevel_depth=w
    d.bevel_resolution=2
    c=d.splines.new('BEZIER')
    c.bezier_points.add(len(pts)-1)
    for i,(p,v) in enumerate(zip(c.bezier_points,pts)):
        p.co=v
        p.handle_left_type=p.handle_right_type='AUTO'
        if r is not None:p.radius=r[i]
    d.materials.append(m)
    return obj(name,d,par)
def loft(par,m,levels,wr=0,n=48,sub=2,name='form'):
    # z, width, depth, x, y
    def fn(i,a):
        z,w,d,x,y=levels[i]
        f=1+wr*(.6*cos(13*a+z)+.4*cos(18*a-2*z))
        return x+w*sin(a)*f,y-d*cos(a)*f,z
    return grid(name,m,par,len(levels),n,fn,sub)
def sleeve(par,m,A,B,prof,wr=0):
    v=V(B)-V(A)
    axis=node('axis',A,par)
    axis.rotation_mode='QUATERNION'
    axis.rotation_quaternion=v.to_track_quat('Z','Y')
    loft(axis,m,[(v.length*t,r,r,0,0) for t,r in prof],wr)
    return axis
def aim(o,T):o.rotation_euler=(V(T)-o.location).to_track_quat('-Z','Y').to_euler()
def light(pos,T,color,power,size,kind='AREA'):
    d=b.data.lights.new('daylight',kind)
    d.energy=power
    d.color=color
    if kind=='AREA':d.shape='DISK';d.size=size
    else:d.angle=size
    o=obj('softbox',d,None,pos)
    aim(o,T)
    return o
cam=obj('Portrait',b.data.cameras.new('portrait'),None,(0,-12.5,3.15))
aim(cam,(0,0,1.66))
s.camera=cam
cam.data.lens=64
cam.data.dof.use_dof=True
cam.data.dof.focus_distance=12.26
cam.data.dof.aperture_fstop=.33
light((-3.6,1.66,4.1),(0,0,1.6),(1,.72,.46),1210,1.8)
light((-1,-4,4.7),(0,0,2),(1,.86,.76),183,3.55)
light((4,-1,4),(0,0,1.9),(1,.64,.4),160,3)
light((-3.6,6,4.02),(0,0,0),(1,.74,.46),8.4,.033,'SUN')
skin=mat('ffa978',.5)
ear=mat('db7152')
hair=mat('20121b',.42)
locks=[mat(h,.34) for h in ['2d1818','281620','452521','20121a','462825']]
lash=mat('200f15')
eye=mat('fff5e7',.22)
iris=mat('64301b',.24)
pupil=mat('190e18',.18)
spark=mat('fff7e6',.2,0,1.8)
lip=mat('c84c44')
tongue=mat('fa7670')
mouth=mat('591828')
pink=mat('f595ae',.55,85,0,.22)
cream=mat('fff0db',.55,115,0,.24)
purple=mat('b66bd0',.46,110,0,.34)
lilac=mat('d591ea',.42,95,0,.28)
gold=mat('fbbd60',.24,0,0,0,.65)
trouser=mat('ad6883',.56,130,0,.16)
fur=mat('ffe3bc',.75,73,0,.65)
white=mat('fff9ef',.55,65,0,.3)
eye_rigs=[]
smiles=[]
arms={}
def head(pos,mom=False):
    d=-1 if mom else 1
    P=node('Mother' if mom else 'Girl',pos,None,(.028 if mom else -.082,.045*d,-.757 if mom else .713))
    # Front surface sampled by the eyes, brow, smile and cheek colour.
    w=.503 if mom else .552
    h=.625 if mom else .59
    def width(z):return w*(1+(.32 if mom else .12)*min(z/h,0))
    def front(x,z):
        return -.525*sqrt(max(.00001,1-(z/h)**2-(x/width(z))**2))-.041*exp(-((z+.245)/.175)**2)
    def face(i,a):
        t=pi*(i/60-.5)
        z=h*sin(t)
        x=width(z)*cos(t)*sin(a)
        return x,-.525*cos(t)*cos(a)-.041*exp(-((z+.245)/.175)**2)*max(0,cos(a))**.25,z
    skinface=skin.copy()
    model=grid('cheeks',skinface,P,61,96,face,1)
    color=model.data.color_attributes.new(name='Peach',type='FLOAT_COLOR',domain='POINT')
    p0,p1=col('ffb586'),col('f66a54')
    for i,v in enumerate(model.data.vertices):
        x,y,z=v.co
        u=.62*exp(-((abs(x)-.295)/.132)**2-((z+.17)/.09)**2) if y<0 else 0
        color.data[i].color=[l*(1-u)+r*u for l,r in zip(p0,p1)]
    tree=skinface.node_tree
    nc=tree.nodes.new('ShaderNodeVertexColor')
    nc.layer_name='Peach'
    tree.links.new(nc.outputs[0],tree.nodes['Principled BSDF'].inputs[0])
    for a in [-1,1]:
        ball(P,skin,(a*w*.953,-.003,-.124),(.093,.081,.129))
        ball(P,ear,(a*w*.987,-.075,-.123),(.047,.017,.081))
        if mom:ball(P,eye,(a*w*.975,-.06,-.217),.029)
        base=.208*a
        ez=-.053 if mom else -.071
        rx=.121 if mom else .122
        rz=.084 if mom else .097
        def eyepoint(u,v):
            x=base+a*u*rx
            z=ez+v*rz+.018*u
            return x,front(x,z)-.008-.016*(1-u*u-v*v),z
        def lens(i,t):
            q=i/12
            return eyepoint(q*cos(t),q*sin(t))
        lid=node('Blink',(base,front(base,ez),ez),P)
        def attach(o):
            o.parent=lid
            o.location-=lid.location
        eye_rigs.append((lid,mom,a))
        O=grid('almond',eye,P,13,48,lens)
        if a<0:O.data.flip_normals()
        attach(O)
        cx,cy,cz=eyepoint(.159*a*d,.012*d)
        disk=node('gaze',(cx,cy,cz),P,(.115,0,a*.37))
        attach(disk)
        r=.074 if mom else .082
        ball(disk,lash,(0,-.0005,0),(r,.014,r))
        ball(disk,iris,(0,-.005,-.005),(r*.88,.016,r*.88))
        ball(disk,pupil,(0,-.012,.006),(r*.71,.012,r*.76))
        ball(disk,spark,(-.026,-.025,.034),.015)
        ball(disk,spark,(.026,-.026,-.024),.008)
        line=[eyepoint(cos(i*pi/12),sin(i*pi/12)) for i in range(13)]
        attach(curve(P,lash,[(line[0][0]+.048*a,line[0][1]+.008,line[0][2]+.038)]+line,.013,[.05,1.15,1.35,1.3,1.2,1.05,1,.96,.84,.72,.65,.55,.4,.1]))
        for j in (1,2,3):
            x,y,z=line[j]
            attach(curve(P,lash,[(x,y,z),(x+.024*a,y-.014,z+.019),(x+.033*a,y-.016,z+.037)],.008,[1,.7,.03]))
        brow=[]
        for j in range(6):
            x=a*(.096+.052*j)
            z=ez+.173+.029*sin(.74*j)-.021*j/5
            brow.append((x,front(x,z)-.012,z))
        curve(P,locks[1],brow,.024,[.48,1,.98,.86,.55,.065])
    ball(P,skin,(0,-.528,-.175),(.068,.064,.052))
    if mom:ball(P,skin,(0,-.509,-.11),(.047,.046,.11),(-.25,0,0))
    for a in (-1,1):ball(P,ear,(a*.036,-.57,-.201),(.012,.008,.006))
    # Parametric smile strips follow the jaw surface.
    def pt(t,z,dep):return t*.143,front(t*.143,z)-dep,z
    def smile(i,t):
        return -.305+.043*t*t+(.003,.001,-.015,-.056,-.062)[i]*(1-t*t)
    jaw=node('Viseme',(0,front(0,-.269),-.269),P)
    smiles.append(jaw)
    def bind(o):
        o.parent=jaw
        o.location-=jaw.location
    for k,m in enumerate((lip,eye,mouth,tongue)):
        pts=[pt(t,smile(i,t),.014) for i in (k,k+1) for t in [j/12-1 for j in range(25)]]
        bind(mesh('smile',pts,[(j,j+25,j+26,j+1) for j in range(24)],m,P))
    for i in (0,4):
        bind(curve(P,lip if i==0 else tongue,[pt(j/10,smile(i,j/10),.016) for j in range(-10,11)],.009 if i==0 else .012,[.16+.84*sin(j*pi/20) for j in range(21)]))
    # Hairline and curved locks, with individual fine flyaway strands.
    def cap(i,a):
        end=1.94+.7*max(0,-cos(a))-.99*max(0,cos(a))**2.2+.065*sin(5*a)
        t=.001+(end-.001)*(1-i/28)
        return (w+.04)*sin(t)*sin(a),.034-.614*sin(t)*cos(a),.036+(h+.032)*cos(t)
    grid('hairline',hair,P,29,96,cap,1)
    def lock(pts,wi,rr):
        curve(P,rng.choice(locks[:4]),pts,wi,rr)
        for _ in range(9):
            f=R(-1.3,1.3)
            sc=R(.96,1.11)*wi
            curve(P,rng.choice(locks),[(x+sc*r*sin(f),y-sc*r*cos(f),z+sc*r*.32) for (x,y,z),r in zip(pts,rr)],R(.001,.004),[.08]+[1]*(len(rr)-2)+[.05])
    for a in [-1,1]:
        for j in range(7):
            f=j/7
            pts=[(-.086,-.34+.58*f,h-.028),(.18*a-.055,-.474+.43*f,h-.072+f*.094),(.426*a,-.364+.27*f,.329+.158*f),((w+.003)*a,-.166+.28*f,.075+.227*f)]
            if mom:pts+=[(.535*a,.195,.058+.171*f),(.32*a,.502,.046+.1*f),(.15*a,.64,.113)]
            else:pts+=[((.56+.047*f)*a,-.117+.38*f,-.225),((.53+.077*cos(9*f))*a,-.147+.53*f,-.437-.066*f),((.698-.132*f)*a,-.133+.46*f,-.532+.116*sin(10*f))]
            lock(pts,.082 if mom else .076,[.62,1,1,.83,.72,.54,.03])
        lock([(.37*a,-.38,.35),(.466*a,-.283,.111),(.453*a,-.24,-.07),(.505*a,-.206,-.248),(.472*a,-.26,-.365)],.025,[1,1,.66,.47,.04])
    if mom:
        ball(P,hair,(0,.63,-.045),(.44,.356,.386))
        for j in range(16):
            t=j*tau/16
            lock([((.18+.263*sin(u))*cos(t+.52*u),.64-.32*cos(u),(.18+.233*sin(u))*sin(t+.52*u)-.025) for u in [0,.61,1.18,1.78,2.5,3.14]],.087,[.18,1,1,1,.73,.018])
    else:
        ball(P,hair,(0,.239,-.138),(.586,.407,.539))
        for j in range(18):
            t=pi*(j/17-.5)
            lock([(.34*sin(t),.25*cos(t),.46),(.6*sin(t),.59*cos(t),.115),(.592*sin(t),.589*cos(t),-.249),(.64*sin(t+.14),.551*cos(t),R(-.668,-.55)),(.68*sin(t),.62*cos(t),R(-.65,-.49))],.091,[.3,1,1,.76,.025])
    for a in (-1,1):
        # Short, tapered flyaways soften the outside hair silhouette.
        for j in range(17):
            h1=R(.42,.58)
            dx=R(-.035,.046)
            dy=R(-.228,.042)
            pts=[(.34*a,-.295,h1),((w+.01+dx)*a,dy,.237),((w+.046+dx)*a,dy-.038,-.034)]
            if mom:pts+=[((w+.008+dx)*a,dy+.04,-.114),((w-.02+dx)*a,.181,-.282)]
            else:pts+=[((w+.068+dx)*a,dy+.037,-.255),((w-.008+dx)*a,dy-.051,-.487),((w+.077+dx)*a,dy-.115,R(-.609,-.482)),((w+.123+dx)*a,dy-.106,R(-.549,-.414))]
            curve(P,rng.choice(locks),pts,R(.0011,.0033),[.03]+[1]*(len(pts)-2)+[.03])
    return P
G=head((-1.08,0,2.656))
M=head((1.842,.112,2.75),True)
girl=node('Munkhnaran',(-1.08,0,0),None,(0,0,.22))
def rings(par,m,z,w,d,n=2,th=.014):
    for k in range(n):
        curve(par,m,[(w*sin(t*.1),-d*cos(t*.1),z+k*th*1.8) for t in range(64)],th)
loft(girl,skin,[(1.94,.17,.16,0,0),(2.09,.135,.14,0,0),(2.37,.166,.18,0,0)])
loft(girl,cream,[(1.38,.383,.289,0,0),(1.469,.36,.303,0,0),(1.59,.384,.31,0,0),(1.745,.349,.253,0,0),(1.97,.436,.266,0,0),(2.041,.335,.204,0,0),(2.077,.164,.164,0,0),(2.068,.154,.142,0,0)],.036,96)
rings(girl,white,2.075,.178,.166)
curve(girl,gold,[(x,-.186-.116*(1-(x/.192)**2),1.833+.215*(abs(x)/.192)**1.6) for x in [j*.024 for j in range(-8,9)]],.006)
for a in (-1,1):
    ball(girl,gold,(.026*a,-.308,1.83),(.033,.008,.017),(0,-a*.4,0))
    ball(girl,gold,(.015*a,-.306,1.81),(.019,.009,.014))
ball(girl,eye,(0,-.321,1.826),.014)
for a in (-1,1):
    hip=(a*.219,0,1.132)
    foot=(a*.237,-.018,.148)
    sleeve(girl,skin,foot,hip,[(0,.087),(.13,.101),(.307,.116),(.41,.129),(.49,.136),(.52,.126),(.57,.129),(.77,.16),(1,.157)])
    shoe=node('slipper',foot,girl,(0,0,a*.18))
    ball(shoe,pink,(0,-.075,.017),(.175,.279,.134))
    ball(shoe,cream,(0,-.08,-.054),(.18,.283,.055))
    rings(shoe,lilac,.114,.128,.124,1,.012)
    for j in range(5):
        t=tau*j/5
        ball(shoe,cream,(.043*cos(t),-.269,.104+.04*sin(t)),.024)
    ball(shoe,gold,(0,-.29,.116),.026)
# Pleated, overlapping tiers with rolled, scalloped hems.
for k in range(4):
    base=1.474-.155*k
    W=.38+.087*k
    def fabric(i,t):
        p=i/14
        wave=.58*cos(24*t+k*.8)+.34*sin(38*t+2*p)+.28*cos(45*t-.51*k)
        r=W+.13*p**.8+(.014+.043*p)*wave
        z=base-.233*p+.016*sin(6*t+k)+.013*p*sin(23*t)
        return r*sin(t),-r*.86*cos(t),z
    grid('tulle',[purple,lilac,purple,lilac][k],girl,15,288,lambda i,t:fabric(14-i,t),1)
    curve(girl,lilac,[fabric(14,t*tau/288) for t in range(289)],.012)
loft(girl,purple,[(1.409,.404,.356,0,0),(1.439,.417,.35,0,0),(1.492,.403,.337,0,0),(1.53,.365,.32,0,0)],.025,100)
rings(girl,lilac,1.504,.394,.333,1,.009)
def hand(parent,wrist,tip,wide=.09,openhand=False):
    axis=sleeve(parent,skin,wrist,tip,[(-.28,.027),(-.1,.067),(.35,wide),(.82,wide*.85),(1.1,.022)])
    axis.scale.y=.77
    if openhand:axis.rotation_quaternion @= __import__('mathutils').Quaternion((0,0,1),.77)
    L=(V(tip)-V(wrist)).length
    for j in range(4):
        t=j-1.5
        x=t*wide*.42
        length=(1-.075*t*t)*wide*1.37
        curve(axis,skin,[(x,0,L*.72),(x*1.14,0,L),(x*(1.46 if openhand else 1.18),.026,L+length*.71),(x*(1.65 if openhand else 1.17),.05,L+length)],wide*.234,[1,1,.89,.56])
        ball(axis,skin,(x*(1.65 if openhand else 1.17),.05,L+length),wide*.14)
    curve(axis,skin,[(wide*.4,0,L*.26),(wide*.89,-.025,L*.55),(wide*1.16,-.014,L*.86)],wide*.29,[1.36,1,.76])
    ball(axis,skin,(wide*1.16,-.014,L*.86),wide*.218)
    return axis
for a in [-1,1]:
    A=(a*.33,0,1.91)
    B=(.771,-.152,1.753) if a==1 else (-.531,-.087,1.612)
    C=(1.111,-.219,1.655) if a==1 else (-.673,-.297,1.294)
    D=(1.27,-.261,1.639) if a==1 else (-.72,-.376,1.177)
    arm=node('Reach',A,girl)
    arms[a]=arm
    def on_arm(o):
        o.parent=arm
        o.location-=arm.location
    on_arm(sleeve(girl,skin,A,B,[(0,.114),(.6,.117),(.98,.09),(1.1,.068)]))
    on_arm(sleeve(girl,skin,B,C,[(-.22,.01),(-.13,.094),(.05,.103),(.23,.104),(.83,.073),(1.09,.066)]))
    on_arm(hand(girl,C,D,.087,a==1))
    top=sleeve(girl,cream,A,B,[(-.23,.013),(-.21,.112),(.032,.155),(.311,.166),(.51,.139),(.57,.15),(.62,.144),(.63,.12)],.053)
    on_arm(top)
    rings(top,white,.55*(V(B)-V(A)).length,.147,.147,1,.009)
# The mother kneels, leaning into the child's eye line.
mom=node('Mother torso',(0,.24,0))
loft(mom,skin,[(1.942,.25,.23,2.443,0),(2.147,.214,.216,2.29,0),(2.395,.206,.234,2.069,0),(2.714,.239,.259,1.92,0)])
loft(mom,cream,[(.785,.482,.43,2.933,0),(.815,.539,.471,2.886,0),(.88,.524,.489,2.844,0),(1.02,.44,.388,2.759,0),(1.24,.391,.361,2.672,0),(1.436,.472,.41,2.562,0),(1.71,.56,.48,2.408,0),(1.965,.534,.53,2.402,0),(2.1,.41,.404,2.38,0),(2.188,.231,.258,2.239,0),(2.16,.182,.18,2.203,0)],.031,112)
for a in (-1,1):
    y=.322*a
    ball(mom,trouser,(2.84,y,.633),(.918,.349,.372),(0,-.288,0))
    ball(mom,trouser,(2.846,y,.289),(.971,.344,.263))
    ball(mom,trouser,(2.083,y,.405),(.35,.339,.362))
    A=(2.491,y*1.17,1.916)
    B=(2.646,a*.654,1.279)
    C=(2.123,a*.619,.762)
    D=(1.961,a*.61,.624)
    shoulder=sleeve(mom,cream,A,B,[(-.306,.01),(-.273,.131),(-.1,.246),(.155,.25),(.465,.208),(.83,.198),(.96,.229),(1.14,.177),(1.25,.034)],.046)
    for j in range(24):
        t=j*tau/24
        for k in (-1,1):
            def stitch(i):
                q=i/26
                u=t+.035*k*sin(q*28)
                r=.24-.046*q+.008*cos(q*6)
                return r*cos(u),r*sin(u),q*.59
            curve(shoulder,cream,[stitch(i) for i in range(27)],.009)
    sleeve(mom,skin,B,C,[(0,.139),(.47,.145),(.86,.093),(1.07,.087)])
    cuff=sleeve(mom,cream,B,C,[(-.202,.009),(-.18,.158),(.01,.226),(.16,.231),(.236,.205),(.27,.224),(.324,.19),(.37,.17),(.381,.18),(.457,.176),(.469,.147)],.05)
    rings(cuff,cream,.39*(V(B)-V(C)).length,.174,.174,4,.009)
    hand(mom,C,D,.104)
# Plush companion
rabbit=node('Bunny',(-2.19,-.224,.044),None,(-.04,0,.44))
ball(rabbit,fur,(0,0,.355),(.25,.207,.296))
ball(rabbit,white,(0,-.154,.326),(.15,.079,.184))
ball(rabbit,fur,(0,0,.78),(.327,.295,.29))
for a in (-1,1):
    E=node('lop ear',(.235*a,.024,.934),rabbit,(0,-a*.43,0))
    ball(E,fur,(0,0,-.242),(.12,.086,.354))
    ball(E,pink,(0,-.069,-.249),(.078,.023,.271))
    ball(rabbit,fur,(a*.221,-.093,.398),(.092,.107,.192),(0,-a*.432,0))
    ball(rabbit,fur,(a*.201,-.157,.144),(.136,.197,.139))
    ball(rabbit,pink,(a*.201,-.333,.155),(.079,.028,.083))
    ball(rabbit,pupil,(a*.127,-.27,.812),.039)
    ball(rabbit,spark,(a*.127-.011,-.304,.827),.009)
    ball(rabbit,white,(a*.06,-.263,.724),(.094,.059,.071))
    curve(rabbit,locks[0],[(0,-.329,.737),(.059*a,-.32,.701),(.097*a,-.318,.723)],.005)
    ball(rabbit,purple,(a*.081,-.218,.563),(.093,.042,.058),(0,-.351*a,0))
    curve(rabbit,lilac,[(0,-.228,.558),(.052*a,-.242,.472),(.102*a,-.259,.397)],.028)
ball(rabbit,lilac,(0,-.253,.563),.05)
ball(rabbit,pink,(0,-.327,.756),(.043,.031,.03))
# Daylit room. Window mullions cast actual shadows on the floor.
wood=mat('b76b38',.38,9)
oak=mat('dc9656',.42,14)
wall=mat('ffd7b1')
glass=mat('ffefd1',.5,0,1.87)
glass.cycles.emission_sampling='NONE'
leaves=[mat(x,.48,0,.18) for x in ('889536','59792c','b3bd4d','374f20')]
linen=mat('ffe7ba',.74,54,0,.18)
velvet=mat('cd8ca7',.74,80,0,.42)
rug=mat('f2cba9',.79,115,0,.6)
planks=[mat(x,.36,7) for x in ('c5804f','db9e63','c8884c','d68857')]
for j in range(16):box(rng.choice(planks),(0,j*.556-4,-.05),(16,.555,.09),.007)
box(wall,(3.7,3.43,2.5),(5.76,.19,7))
box(wall,(-2,3.43,.402),(6,.19,.804))
box(wall,(-5.4,3.43,2),(2.7,.19,7))
box(cream,(-1.63,3.3,.819),(5.26,.438,.131))
for x in (-4,-2.82,-1.59,-.39,.824):box(linen,(x,3.43,2.77),(.078,.161,4))
for z in (1,2.17,3.37,4.49):box(linen,(-1.63,3.43,z),(4.92,.16,.077))
sky=box(glass,(-2,6,2.86),(10,.06,7),0)
sky.visible_shadow=False
for j in range(360):
    x,z=R(-5,1.84),R(.8,4.63)
    leaf=ball(None,rng.choice(leaves),(x,R(4.25,5.72),z),(R(.034,.121),.054,R(.13,.382)),(R(-1,1),R(-1.6,1.6),0))
    leaf.visible_shadow=False
glint=mat('ffedab',.2,0,6)
for j in range(64):
    x,z=R(-5,1.84),R(.8,4.63)
    ball(None,glint,(x,5.71,z),R(.018,.076)).visible_shadow=False
for a in [-1,1]:
    def curtain(i,t):
        u=i/40
        w=.198+.528*abs(u-.421)**1.11*2
        return -1.63+a*2.225+w*sin(t)*(1+.095*sin(15*t)),2.941-.245*(1+.38*cos(15*t))*cos(t),.075+4.83*u+.04*sin(8*t)
    grid('drape',linen,None,41,152,curtain,1)
    ball(None,oak,(-1.63+a*2.225,2.941,2.118),(.253,.359,.064))
# Carpet and woven border
ball(None,rug,(.05,0,.015),(3.935,1.776,.04))
for i in range(8):
    a=3.877-.063*i
    c=1.725-.044*i
    curve(None,[lilac,white,velvet,white][i%4],[(.05+a*cos(j*tau/112),c*sin(j*tau/112),.043) for j in range(113)],.022)
for i in range(145):
    t=i*tau/145
    curve(None,cream,[(3.89*cos(t),1.737*sin(t),.028),(4.02*cos(t+.001),1.817*sin(t),.02)],.019)
# Sofa at screen left
for x in (-4.28,-2.348):
    for y in (1.05,2.025):ball(None,wood,(x,y,.219),(.09,.092,.235))
box(linen,(-3.31,1.58,.638),(2.337,1.416,.661),.172)
box(linen,(-3.315,2.005,1.396),(2.302,.68,1.749),.279,(-.169,0,0))
box(cream,(-3.31,1.395,1.036),(2.306,1.22,.367),.173)
box(velvet,(-2.615,1.45,1.536),(.88,.318,.789),.145,(-.212,.23,.158))
def flower(par,pos,size,color):
    F=node('blossom',pos,par)
    for j in range(5):
        t=tau*j/5
        ball(F,color,(.64*size*sin(t),0,.64*size*cos(t)),(.37*size,.23*size,.51*size),(0,t,0))
    ball(F,gold,(0,-size*.235,0),size*.32)
for j in range(6):
    flower(None,(-2.93+(j%3)*.283,1.263,1.396+(j//3)*.251),.076,cream)
for j in range(23):
    x=-3.926+j*.046
    curve(None,lilac if j%3 else purple,[(x,1.88,2.308),(x,1.612,2.14),(x,1.5,1.47),(x,1.36,1.254),(x,.841,1.225),(x,.749,1.051),(x,.706,.615+.046*cos(j*.7))],.029)
    curve(None,lilac,[(x,.706,.615+.046*cos(j*.7)),(x,.671,.465+.052*cos(j*.7))],.011)
# Bookcase, plant, basket and flowers
for x in (1.088,3.59):
    box(wood,(x,2.4,1.374),(.111,.687,2.745),.024)
box(wood,(2.34,2.736,1.485),(2.47,.075,2.335))
for z in (.307,1.054,1.851,2.666):box(oak,(2.34,2.41,z),(2.706,.789,.093))
books=[mat(x) for x in ('ac5671','e8ce80','657184','af734d','e7a899','6d9384')]
for row,z in enumerate((.359,1.107,1.9)):
    for j in range(14):
        if row==0 and j<8 or row==1 and j<4:continue
        x=1.219+j*.165
        h=R(.466,.665)
        box(rng.choice(books),(x,2.326,z+h/2),(.149,.481,h),.014)
        for t in (.08,h-.068):box(gold,(x,2.081,z+t),(.115,.014,.013),.003)
box(wood,(1.773,2.36,.59),(1.133,.569,.446),.067)
for j in range(9):box(oak,(1.773,2.056,.412+j*.048),(1.117,.055,.031),.015)
for j in range(18):box(oak,(1.25+j*.061,2.039,.575),(.019,.03,.401),.004)
box(cream,(1.773,2.36,.808),(1.179,.672,.105),.046)
def planting(x,y,z,r,flowers=False):
    pot=node('ceramic',(x,y,z))
    loft(pot,cream,[(0,r*.65,r*.65,0,0),(.03,r*.86,r*.86,0,0),(1.25*r,r,r,0,0),(1.3*r,1.08*r,1.08*r,0,0),(1.35*r,.73*r,.73*r,0,0)])
    for j in range(18):
        t=j*tau/18
        h=R(1.79,2.88)*r
        pt=(r*1.18*sin(t),r*cos(t),h)
        curve(pot,leaves[0],[(0,0,1.12*r),(.3*pt[0],.3*pt[1],h*.84),pt],.007)
        if flowers:flower(pot,pt,r*.44,pink if j%2 else lilac)
        else:ball(pot,rng.choice(leaves),pt,(.43*r,.15*r,.86*r),(.66*cos(t),1.1*sin(t),0))
    if not flowers:
        for j in range(3):
            pts=[(-.061*j-.032*t-.082*sin(t),-.387-.036*cos(t),.395-.146*t) for t in range(10)]
            curve(pot,leaves[0],pts,.011)
            for i,(X,Y,Z) in enumerate(pts):
                ball(pot,rng.choice(leaves),(X+.065*(-1)**i,Y,Z),(.078,.023,.13),(.3,-.72*(-1)**i,.25))
planting(1.76,2.425,2.724,.294)
planting(1.471,2.343,1.106,.201,True)
ball(None,mat('ee6680',.32),(.153,1.956,.337),.337)
for j in range(7):
    a=tau*j/7
    flower(None,(.153+.212*cos(a),1.697,.337+.212*sin(a)),.047,white)
flower(None,(.153,1.62,.337),.062,cream)
# Fine woven loops, shirt embroidery, flyaway plush fibres, carpet tufts.
for j in range(5):
    x=-.244+.112*j
    z=1.733+.065*(j%2)
    if j!=2:
        y=-.278*sqrt(1-(x/.365)**2)
        flower(girl,(x,y-.006,z),.023,pink)
for j in range(23):
    t=j*.095-.46
    curve(mom,cream,[(2.798-.44*cos(t),-.446*sin(t),1.012),
                     (2.705-.434*cos(t),-.399*sin(t),1.24),
                     (2.531-.469*cos(t),-.419*sin(t),1.45),
                     (2.418-.537*cos(t),-.463*sin(t),1.68),
                     (2.389-.538*cos(t),-.476*sin(t),1.823),
                     (2.373-.472*cos(t),-.468*sin(t),1.981)],.009)
def fibres(par,m,spots,radius):
    c=b.data.curves.new('fibres','CURVE')
    c.dimensions='3D'
    c.bevel_depth=radius
    c.bevel_resolution=0
    for start,end in spots:
        spl=c.splines.new('POLY')
        spl.points.add(1)
        spl.points[0].co=(*start,1)
        spl.points[1].co=(*end,1)
        spl.points[1].radius=.21
    c.materials.append(m)
    obj('pile',c,par)
def fuzz():
    for z,w,d,h in ((.78,.327,.295,.29),(.355,.25,.207,.296)):
        for j in range(6200):
            a=R(0,tau)
            f=R(-1,1)
            q=sqrt(1-f*f)
            v=V((q*sin(a),q*cos(a),f))
            p=V((v.x*w,v.y*d,v.z*h+z))
            yield p,p+R(.006,.018)*v+V((R(-.004,.004),R(-.004,.004),-.004))
fibres(rabbit,fur,fuzz(),.0019)
def pile():
    for j in range(25000):
        x=R(-3.64,3.64)
        y=R(-1.54,1.54)
        r=((x-.05)/3.935)**2+(y/1.776)**2
        if r>.78:continue
        z=.015+.04*sqrt(1-r)
        yield (x,y,z-.002),(x+R(-.009,.009),y+.002,z+R(.005,.014))
fibres(None,rug,pile(),.0035)

def animate(root):
    import json
    sys.path.insert(0,str(Path(__file__).resolve().parent))
    from film24_dialogue import assemble
    plan=json.loads((root/'plan.json').read_bytes())
    draft=json.loads((root/'draft_lines.json').read_bytes())
    timeline,pcm,receipt=assemble(plan,draft,root/'voices')
    shot=plan['shots'][1]
    if (shot['action'],shot['frames'],shot['lines'][0]['role'])!=('want',120,'girl'):
        raise ValueError('this rig covers the 5-second request shot only')
    offset=plan['shots'][0]['frames']
    s.frame_start=1
    s.frame_end=120
    s.render.fps=24
    s['release_allowed']=False
    s['reference_approved']=False
    def key(o,attr,value):
        setattr(o,attr,value)
        o.keyframe_insert(data_path=attr,frame=i+1)
    def gauss(t,w):return exp(-((i-t)/w)**2)
    shapes={'X':(.9,.28),'A':(.82,.19),'B':(1,.56),'C':(.95,1.12),'D':(.95,1.44),
            'E':(.77,1.1),'F':(.62,.78),'G':(.91,.54),'H':(.83,.71)}
    for i,cue in enumerate(timeline[offset:offset+120]):
        u=i/119
        pulse=gauss(47,6)+.86*gauss(64,7)
        lift=gauss(55,33)
        key(G,'rotation_euler',(-.072+.087*gauss(13,9)-.066*pulse,.054+.057*sin(tau*u),.731-.108*gauss(11,10)+.055*lift))
        key(G,'location',(-1.08+.054*lift,0,2.656+.014*sin(2*tau*u)+.012*pulse))
        key(M,'rotation_euler',(.028+.078*gauss(84,7)-.027*gauss(97,9),-.045-.083*gauss(62,22),-.757-.064*lift))
        key(M,'location',(1.842-.056*lift,.112,2.75-.028*gauss(84,7)))
        key(arms[1],'rotation_euler',(0,.345-.35*lift-.104*pulse,.028*sin(tau*u)))
        key(arms[-1],'rotation_euler',(0,.022*sin(tau*u),.035*sin(2*tau*u)))
        for lid,is_mom,a in eye_rigs:
            close=gauss(79,1.62) if is_mom else gauss(22,1.6)+gauss(103,1.63)
            key(lid,'scale',(1,1,1-.965*close))
        w,h=shapes[cue['viseme']]
        jaw=smiles[0]
        key(jaw,'scale',(w,1,h))
        key(jaw,'location',(0,-.508+.041*(h-1)-.019*(1-w),-.269))
        if i==0 or cue['viseme']!=timeline[offset+i-1]['viseme']:
            s.timeline_markers.new(cue['viseme'],frame=i+1)
    s.frame_set(48)

def main(args):
    import argparse
    ap=argparse.ArgumentParser()
    ap.add_argument('out',type=Path)
    ap.add_argument('--width',type=int,default=1920)
    ap.add_argument('--samples',type=int,default=56)
    ap.add_argument('--story',type=Path)
    ap.add_argument('--blend',action='store_true')
    ap.add_argument('--first',type=int,default=1)
    ap.add_argument('--last',type=int,default=120)
    a=ap.parse_args(args)
    if a.width%32 or a.width<320 or a.samples<1 or not 1<=a.first<=a.last<=120:
        ap.error('invalid render range')
    s.render.resolution_x=a.width
    s.render.resolution_y=a.width*9//16
    s.render.resolution_percentage=100
    s.cycles.samples=a.samples
    if a.width<=960:
        s.cycles.max_bounces=2
        s.cycles.diffuse_bounces=1
        s.cycles.glossy_bounces=1
        for o in s.objects:
            if o.name.startswith('pile'):
                o.hide_render=True
    s.render.image_settings.file_format='PNG'
    s.render.image_settings.color_mode='RGB'
    s.render.use_persistent_data=True
    s.render.use_overwrite=False
    s.render.use_placeholder=False
    out=a.out.resolve()
    if a.story:animate(a.story)
    if a.blend:
        if out.exists() or out.suffix!='.blend':raise ValueError('expected new .blend')
        s.render.filepath='//frames/'
        b.ops.wm.save_as_mainfile(filepath=str(out),compress=True)
    elif a.story:
        out.mkdir(exist_ok=False)
        s.render.filepath=str(out)+'/'
        s.frame_start=a.first
        s.frame_end=a.last
        b.ops.render.render(animation=True)
    else:
        if out.exists() or out.suffix!='.png':raise ValueError('expected new .png')
        s.render.filepath=str(out)
        b.ops.render.render(write_still=True)
if __name__=='__main__':
    main(sys.argv[sys.argv.index('--')+1:])
