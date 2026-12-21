"""Private scene-space checks for the V6c embrace rig, independent of audio scoring."""
import json
import math
from pathlib import Path

ROLES=('girl','mother')
# Required number of hand targets per character at full reach.
CONTACTS={'hug_rabbit':(2,0),'bedtime':(0,1),'hug_mother':(2,2)}


def vector(point):
    if len(point)!=3 or not all(type(n) in (int,float) and math.isfinite(n) for n in point):
        raise ValueError('nonfinite pose')
    return point


def displacement(a,b,role):
    return max(math.dist(vector(a[role+'_hands'][side]),vector(b[role+'_hands'][side]))
               for side in ('-1','1'))


def floor_height(x,y,action):
    # The playroom rug is a scaled sphere. Elsewhere the oak surface is flat.
    if action!='hug_rabbit':
        return -.01
    radius=(x/3.15)**2+(y/2.4)**2
    if radius>1:
        raise ValueError('off rug')
    return .025+.035*math.sqrt(1-radius)


def measure(action,rows):
    expected=CONTACTS[action]
    if not rows:
        raise ValueError('no poses')
    worst={'drift':0.,'sole_gap':0.,'arm_span':0.,'hand_step':0.,'target_error':0.,'head_step':0.}
    contacts=0
    for i,row in enumerate(rows):
        full=True
        for role,n in zip(ROLES,expected):
            q=row['pose_check'][role]
            vector(q['head'])
            if len(q['feet'])!=2 or len(q['arms'])!=2 or len(q['target_error'])!=(2 if action=='bedtime' and role=='girl' else n):
                raise ValueError('incomplete pose')
            for side,(foot,arm) in enumerate(zip(q['feet'],q['arms'])):
                x,y,z=vector(foot)
                drift=math.dist(foot,rows[0]['pose_check'][role]['feet'][side])
                worst['drift']=max(worst['drift'],drift)
                sole=z-(.143 if role=='mother' else .1)
                worst['sole_gap']=max(worst['sole_gap'],abs(sole-floor_height(x,y,action)))
                if not 0<arm<=.52001:
                    raise ValueError('invalid arm span')
                worst['arm_span']=max(worst['arm_span'],arm)
            if any(not 0<=e<=3 for e in q['target_error']):
                raise ValueError('invalid reach')
            if n:
                if row['reach'][role]==1:
                    worst['target_error']=max(worst['target_error'],*q['target_error'])
                else:
                    full=False
            if i:
                worst['hand_step']=max(worst['hand_step'],displacement(rows[i-1],row,role))
                worst['head_step']=max(worst['head_step'],math.dist(q['head'],rows[i-1]['pose_check'][role]['head']))
        contacts+=int(full)
    if not contacts or any(worst[k]>limit for k,limit in
            dict(drift=.001,sole_gap=.004,hand_step=.06,head_step=.05,target_error=.002).items()):
        raise ValueError('check stance, contact or motion in '+action)
    return dict(frames=len(rows),held_frames=contacts,**{k:round(v,6) for k,v in worst.items()})


def inspect(plan,trace):
    if trace['mode']!='DRAFT_24FPS_PATCH':
        raise ValueError('wrong trace')
    records=iter(trace['frames'])
    offset=0
    summary={}
    prev=None
    for shot in plan['shots']:
        action=shot['action']
        if action in CONTACTS:
            if action in summary:
                raise ValueError('duplicate action')
            rows=[]
            for j in range(shot['frames']):
                rec=next(records,None)
                if rec is None or rec['shot']!=shot['id'] or rec['frame']!=offset+j:
                    raise ValueError('missing or reordered frame')
                rows.append(rec)
            summary[action]=measure(action,rows)
            if action=='bedtime':
                prev=rows[-1]
            if action=='hug_mother':
                if not prev or prev['frame']+1!=offset:
                    raise ValueError('scene gap')
                for role in ROLES:
                    a,b=[r['pose_check'][role] for r in (prev,rows[0])]
                    if (displacement(prev,rows[0],role)>.01 or math.dist(a['head'],b['head'])>.05
                        or any(math.dist(x,y)>.001 for x,y in zip(a['feet'],b['feet']))):
                        raise ValueError('pose jump across cut')
        offset+=shot['frames']
    if set(summary)!=set(CONTACTS) or next(records,None) is not None:
        raise ValueError('incomplete or extra action')
    return dict(release_allowed=False,human_review_required=True,shots=summary)


if __name__=='__main__':
    import sys
    root=Path(sys.argv[1])
    print(json.dumps(inspect(json.loads((root/'plan.json').read_bytes()),
                             json.loads((root/'trace.json').read_bytes())),indent=2))
