import json
import os
import shutil
import pytest
from test_film24_export import draft
from film24_extend import extend, read, canonical, sha


@pytest.fixture()
def pair(draft):
    new=draft/'next'
    new.mkdir()
    shutil.copytree(draft/'voices',new/'voices')
    shutil.copy(draft/'draft_lines.json',new)
    plan=read(draft,'plan.json')
    plan['shots'].append(dict(id=2,frames=48,lines=[]))
    (new/'plan.json').write_bytes(canonical(plan))
    renderer=draft/'example.py'
    renderer.write_text('pass')
    receipt=read(draft,'draft24_receipt.json')
    receipt.update(renderer_sha256=sha(renderer),blender='test')
    (draft/'draft24_receipt.json').write_bytes(canonical(receipt))
    return draft,new,renderer


def test_append(pair):
    old,new,renderer=pair
    assert extend(old,old,new,renderer)==24
    assert len(list((new/'frames').glob('*.png')))==24
    assert os.path.samefile(old/'frames/00001.png',new/'frames/00001.png')
    assert read(new,'draft24_receipt.json')['frames']==72
    with pytest.raises(ValueError,match='destination'):
        extend(old,old,new,renderer)


@pytest.mark.parametrize('edit',['scene','renderer','cues','cast','shorter'])
def test_no_reuse_on_change(pair,edit):
    old,new,renderer=pair
    plan=read(new,'plan.json')
    if edit=='renderer':
        renderer.write_text('pass # changed')
    if edit=='scene':
        plan['shots'][0]['action']='wait_play'
    if edit=='cues':
        cues=read(new,'voices/01.json')
        cues['mouthCues'][0]['value']='B'
        (new/'voices/01.json').write_bytes(canonical(cues))
    if edit=='cast':
        plan['cast']={}
    if edit=='shorter':
        plan['shots'].pop()
    (new/'plan.json').write_bytes(canonical(plan))
    with pytest.raises(ValueError):
        extend(old,old,new,renderer)
    assert not (new/'frames').exists()
