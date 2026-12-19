"""Versioned deterministic fictional handoff contract. Standard library only."""
import hashlib
import json
import math
import re

SCHEMA=3
SIZE=(768,448)
FPS=12
FRAMES=36
KEYFRAMES=(0,17,35)
ACTORS=('rabbit','fox')
ENTITIES=(*ACTORS,'ball')
RADIUS=.22
HAND_OFFSET=.18
def canonical(data):
    return (json.dumps(data,ensure_ascii=False,sort_keys=True,separators=(',',':'))+'\n').encode()
def sha(raw):return hashlib.sha256(raw).hexdigest()
def lerp(a,b,t):return tuple(x+(y-x)*t for x,y in zip(a,b))
def smooth(t):
    t=max(0,min(1,t));return t*t*(3-2*t)
def vec(v):return [round(x,5) for x in v]

def pose(frame):
    if type(frame) is not int or not 0<=frame<FRAMES:raise ValueError('Frame range')
    start=(-.65,-.72,1.19);middle=(0,-.81,1.23);end=(.65,-.72,1.19)
    a=smooth((frame-4)/13);b=smooth((frame-18)/13)
    ball=lerp(start,middle,a) if frame<=17 else lerp(middle,end,b)
    # The receiving paw approaches while the other actor carries the prop.
    rabbit_contact=(ball[0]-HAND_OFFSET,ball[1],ball[2])
    fox_contact=(ball[0]+HAND_OFFSET,ball[1],ball[2])
    left_middle=(-HAND_OFFSET,middle[1],middle[2]);right_middle=(HAND_OFFSET,middle[1],middle[2])
    rabbit_rest=(-.78,-.37,.95);fox_rest=(.78,-.37,.95)
    rabbit_hand=rabbit_contact if frame<=17 else lerp(left_middle,rabbit_rest,b)
    fox_hand=lerp(fox_rest,right_middle,a) if frame<=17 else fox_contact
    # Gentle head/ear/tail motion is secondary; prop trajectory and pose are explicit.
    return {'frame':frame,'owner':'rabbit' if frame<17 else 'both' if frame<=18 else 'fox',
        'ball':vec(ball),'rabbit_hand':vec(rabbit_hand),'fox_hand':vec(fox_hand),
        'rabbit_head_tilt':round(-.08+.14*a-.05*b,5),
        'fox_head_tilt':round(.10-.19*a+.08*b,5),'tail_sway':round(.12*math.sin(frame/5),5)}

def timeline():return [pose(i) for i in range(FRAMES)]
def job(pid):
    if not isinstance(pid,str) or not re.fullmatch(r'[a-f0-9]{32}',pid):raise ValueError('Invalid job ID')
    return {'schema':SCHEMA,'job_id':pid,'mode':'FICTIONAL_3D_SCENE_RESEARCH_ONLY',
        'actors':list(ACTORS),'objects':['ball'],'action':'give_and_receive',
        'image_size':list(SIZE),'video_size':list(SIZE),'video_frames':FRAMES,'video_fps':FPS,
        'keyframes':list(KEYFRAMES),'timeline_sha256':sha(canonical(timeline())),
        'engine':'BLENDER_CYCLES_CPU','customer_data_allowed':False,'release_allowed':False}

def check_pose(p):
    # Owner must physically contact the one prop, and the finished non-owner is clear.
    f=p['frame'];expected=pose(f)
    if p!=expected:raise ValueError('Pose differs from approved timeline')
    for actor in ACTORS:
        dist=math.dist(p[actor+'_hand'],p['ball'])
        if p['owner'] in (actor,'both') and not .15<=dist<=.26:
            raise ValueError('Owner not touching ball')
    if f in (0,FRAMES-1):
        idle='fox' if f==0 else 'rabbit'
        if math.dist(p[idle+'_hand'],p['ball'])<RADIUS+.10:raise ValueError('Idle paw not free')
    return True
