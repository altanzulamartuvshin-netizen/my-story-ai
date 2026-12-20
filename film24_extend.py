"""Append entire shots to a private draft using verified, unchanged prefix frames."""
import argparse
import json
import os
from pathlib import Path
from film24_dialogue import assemble, STEP, canonical, digest
from film24_export import sha, verify


def read(root,name):
    return json.loads((root/name).read_bytes())


def extend(old,verified,new,script):
    before=verify(old,verified)
    base=read(old,'plan.json')
    plan=read(new,'plan.json')
    count=len(base['shots'])
    if len(plan['shots'])<=count or canonical(dict(plan,shots=plan['shots'][:count],
            dialogue_sha256=base['dialogue_sha256']))!=canonical(base):
        raise ValueError('not an append-only draft')
    receipt=read(old,'draft24_receipt.json')
    if receipt['renderer_sha256']!=sha(script):
        raise ValueError('renderer mismatch')
    if any((new/k).exists() or (new/k).is_symlink() for k in ('draft24_receipt.json','frames','trace.json')):
        raise ValueError('destination already in use')
    motion,pcm,report=assemble(plan,read(new,'draft_lines.json'),new/'voices')
    length=before['frames']
    if (report['lines'][:len(before['lines'])]!=before['lines']
            or digest(pcm[:length*STEP*2])!=before['pcm_sha256']
            or digest(canonical(motion[:length]))!=before['motion_sha256']):
        raise ValueError('prefix audio or cues changed')
    report.update(plan_sha256=sha(new/'plan.json'),renderer_sha256=receipt['renderer_sha256'],
                  blender=receipt['blender'])
    with (new/'draft24_receipt.json').open('x') as fp:
        json.dump(report,fp)
    (new/'frames').mkdir()
    for i in range(length):
        name='%05d.png'%i
        os.link(old/'frames'/name,new/'frames'/name)
    return length


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ('old','verified','new','script'):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    print(extend(args.old,args.verified,args.new,args.script))
