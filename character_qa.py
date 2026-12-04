"""Exact asset and reference checks, plus explicitly human-rated visual quality.
No biometric recognition. Hashes cannot establish appearance or scene quality.
"""
import hashlib,json
from PIL import Image
def page_keys(count):
    return ['cover', *(f'page{i:02d}' for i in range(1, count + 1))]

KEYS = page_keys(9)
WEIGHTS={'likeness':25,'consistency':25,'aesthetics':15,'scene':15,'safety':10,'technical':10}
def requires_detailed_review(o):
    """All live 13-page pilots, plus existing strict-reference orders."""
    return bool(o.get('strict_character') or (o.get('mode')!='DEMO_FIXTURE' and len(o['plan']['pages'])==12))


def image_signals(path):
    """Non-biometric technical signals; near matches require visual inspection."""
    with Image.open(path) as source:
        rgb=source.convert('RGB')
        blank=all(lo==hi for lo,hi in rgb.getextrema())
        thumb=rgb.convert('L').resize((9,8),Image.Resampling.LANCZOS)
        pixels=list(thumb.get_flattened_data() if hasattr(thumb,'get_flattened_data') else thumb.getdata())
    bits=0
    for y in range(8):
        for x in range(8):bits=(bits<<1)|int(pixels[y*9+x]>pixels[y*9+x+1])
    return blank,bits


def near_pairs(hashes):
    return [[left,right] for i,(left,a) in enumerate(hashes) for right,b in hashes[i+1:]
            if (a^b).bit_count()<=4]

def review_digest(o):
    record={'revision':o['revision'],'models':o['models'],'assets':o['assets'],'plan':o['plan'],'approval':o['approval']}
    if o.get('strict_character'):record['character_lock']=o.get('character_lock')
    if o.get('scene_reference_policy') is not None:record['scene_reference_policy']=o['scene_reference_policy']
    return hashlib.sha256(json.dumps(record,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
def inspect(o,asset):
    master=o['assets']['master']['sha256'];angle=o['assets']['angle']['sha256']
    asset(o,'master');asset(o,'angle');asset(o,'book')
    references = [master, angle]
    if o.get('strict_character') and len(o['plan']['pages']) == 12:
        asset(o, 'sheet')
        references.append(o['assets']['sheet']['sha256'])
    if o.get('scene_reference_policy') is not None:
        from studio_pipeline import single_master_scene
        if not single_master_scene(o):raise ValueError('Invalid scene policy')
        references=[master]
    detailed=requires_detailed_review(o);rows={};hashes=[];perceptual=[]
    for k in page_keys(len(o['plan']['pages'])):
        p=asset(o,k);meta=o['assets'][k];hashes.append(meta['sha256'])
        with Image.open(p) as im:w,h=im.size;im.verify()
        rows[k]={'width':w,'height':h,'reference_match':meta['reference_sha256']==references,'resolution_ok':min(w,h)>=768,'sha256':meta['sha256']}
        if detailed:
            blank,bits=image_signals(p);rows[k]['blank_image']=blank;perceptual.append((k,bits))
    dup=len(set(hashes))!=len(hashes)
    reference_ok=(o['assets']['angle']['reference_sha256']==[master] and all(v['reference_match'] for v in rows.values()))
    if o.get('strict_character'):
        import strict_character
        strict_character.assert_lock(o,asset)
        for k,v in rows.items():
            v['strict_policy_match']=o['assets'][k].get('policy_sha256')==strict_character.POLICY_SHA and bool(o['assets'][k].get('prompt_sha256'));v['visual_status']='REVIEW_REQUIRED'
        reference_ok=reference_ok and all(v['strict_policy_match'] for v in rows.values())
    result={'pages':rows,'master_sha256':master,'angle_sha256':angle,'reference_ok':reference_ok,'exact_duplicate':dup,'technical_pass':reference_ok and not dup and all(v['resolution_ok'] for v in rows.values()),'visual_status':'NOT_REVIEWED','note':'Hash/dimension checks are not a visual quality assessment.'}
    if detailed:
        blanks=[k for k,v in rows.items() if v['blank_image']]
        result['technical_pass']=result['technical_pass'] and not blanks
        result['visual_review_required']=True
        result['technical_signals']={'blank_pages':blanks,'near_duplicate_pairs':near_pairs(perceptual),'method':'64-bit grayscale dHash, Hamming distance <= 4; advisory only, not a face or semantic match'}
    return result
def evaluate(review,qa):
    if not isinstance(review,dict) or set(review)!={'pages','language_ok','layout_ok'} or type(review['language_ok']) is not bool or type(review['layout_ok']) is not bool:raise ValueError('Complete human quality review required')
    pages=review['pages']
    if not isinstance(pages,dict) or set(pages)!=set(qa.get('pages',KEYS)):raise ValueError('Every page must be reviewed')
    results={}
    for k,ratings in pages.items():
        if not isinstance(ratings,dict) or set(ratings)!=set(WEIGHTS) or any(type(v) is not int or not 1<=v<=5 for v in ratings.values()):raise ValueError('Six integer ratings (1-5) required per page')
        score=sum(ratings[f]*weight for f,weight in WEIGHTS.items())/5
        passed=score>=80 and min(ratings[x] for x in ('likeness','consistency','scene','safety','technical'))>=4
        results[k]={'ratings':ratings,'score':score,'pass':passed}
    return {'pages':results,'average':sum(r['score'] for r in results.values())/len(results),'language_ok':review['language_ok'],'layout_ok':review['layout_ok'],'accepted':qa['technical_pass'] and review['language_ok'] and review['layout_ok'] and all(r['pass'] for r in results.values()),'review_type':'OPERATOR_ATTESTATION_NOT_INDEPENDENT_VALIDATION'}
