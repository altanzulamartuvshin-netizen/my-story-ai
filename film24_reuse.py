"""Reuse verified unchanged frames after local cue-only edits. Same Blender build required."""
import argparse
import json
import os
from pathlib import Path
from film24_export import sha, verify
from film24_dialogue import assemble


def reuse(old,verified,new,script):
    verify(old,verified)
    receipt=json.loads((old/'draft24_receipt.json').read_bytes())
    if receipt['renderer_sha256']!=sha(script) or receipt['plan_sha256']!=sha(new/'plan.json'):
        raise ValueError('different plan or renderer')
    if (new/'draft24_receipt.json').exists() or (new/'frames').exists():
        raise ValueError('destination not empty')
    plan=json.loads((new/'plan.json').read_bytes())
    lines=json.loads((new/'draft_lines.json').read_bytes())
    motion,pcm,report=assemble(plan,lines,new/'voices')
    if report['pcm_sha256']!=receipt['pcm_sha256']:
        raise ValueError('cue-only updates require unchanged audio')
    previous=json.loads((old/'trace.json').read_bytes())['frames']
    report.update({k:receipt[k] for k in ('plan_sha256','renderer_sha256','blender')})
    with (new/'draft24_receipt.json').open('x') as fp:
        json.dump(report,fp)
    (new/'frames').mkdir()
    changed=[]
    for i,cue in enumerate(motion):
        if any(previous[i][k]!=v for k,v in cue.items()):
            changed.append(i)
            continue
        name='%05d.png'%i
        os.link(old/'frames'/name,new/'frames'/name)
    return changed


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    for key in ('old','verified','new','script'):
        parser.add_argument(key,type=Path)
    args=parser.parse_args()
    print(reuse(args.old,args.verified,args.new,args.script))
