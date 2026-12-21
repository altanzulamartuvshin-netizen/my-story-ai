import pytest
from film24_pose_qa import inspect, floor_height


def scene():
    plan={'shots':[]}
    trace=dict(mode='DRAFT_24FPS_PATCH',frames=[])
    for i,action in enumerate(['hug_rabbit','bedtime','hug_mother'],1):
        plan['shots'].append(dict(action=action,id=i,frames=3))
        for j in range(3):
            r=dict(frame=len(trace['frames']),shot=i,pose_check={},reach={})
            for role,height in [('girl',.1),('mother',.143)]:
                count=2 if role=='girl' or i==3 else i-1
                r['pose_check'][role]=dict(
                    arms=[.4,.4],target_error=[0.]*count,head=[0.,0.,0.],
                    feet=[[x,0.,height+floor_height(x,0.,action)] for x in (-.1,.1)])
                r[role+'_hands']={str(k):[k*.1,0.,.6] for k in (-1,1)}
                r['reach'][role]=float(j==1 and not (role=='girl' and i==2))
            trace['frames'].append(r)
    return plan,trace


def test_private_pose_report():
    q=inspect(*scene())
    assert q['human_review_required'] and not q['release_allowed']
    assert all(x['held_frames']==1 and x['drift']==0 for x in q['shots'].values())


@pytest.mark.parametrize('edit',['drift','sole','hand','head','overreach','miss','nan',
                                 'missing','extra','shift','jump','no_hold','bad_order'])
def test_pose_failure(edit):
    plan,trace=scene()
    rows=trace['frames']
    q=rows[1]['pose_check']['girl']
    if edit=='drift':q['feet'][0][0]+=.01
    if edit=='sole':q['feet'][0][2]+=.02
    if edit=='hand':rows[4]['mother_hands']['1'][1]=.25
    if edit=='head':q['head'][0]=1.
    if edit=='overreach':q['arms'][0]=.65
    if edit=='miss':q['target_error'][0]=.05
    if edit=='nan':q['feet'][0][0]=float('nan')
    if edit=='missing':rows.pop()
    if edit=='extra':rows.append(rows[-1])
    if edit=='shift':rows[0]['frame']=5
    if edit=='jump':
        for row in rows[-3:]:row['girl_hands']['-1'][1]=.02
    if edit=='no_hold':rows[7]['reach']['mother']=0
    if edit=='bad_order':rows.reverse()
    with pytest.raises(ValueError):
        inspect(plan,trace)
