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


def repaired_cover_reference_ok(o, asset, master, angle):
    """Validate the dedicated, explicitly approved one-master cover repair.

    Do not infer reference use from image appearance or rewrite provenance.
    Every other page and every other workflow retains its existing policy.
    Both the replaced artifacts and the approved repaired preview must exist.
    This check does not perform or replace final human visual approval.
    """
    try:
        repair = o.get('preview_cover_repair')
        profile = o.get('personalization', {})
        if not (o.get('mode') == 'FREE_CF_BOOK' and o.get('synthetic_only') is True
                and o.get('reference_kind') == 'description'
                and profile.get('fictional') is True and profile.get('mode') == 'description'
                and profile.get('source_asset_ids') == [] and not o.get('strict_character')
                and o.get('scene_reference_policy') is None and len(o['plan']['pages']) == 12
                and o['plan']['cover_scene'] == 'A fictional young child holding a handmade paper bird with blue wings beside a sunny window, warm picture book art.'
                and isinstance(repair, dict) and repair.get('status') == 'READY_FOR_REVIEW'):
            return False
        assets = o['assets']; cover = assets['cover']; preview = assets['preview']
        original = repair['original_cover']; old_preview = repair['original_preview']
        rev = o['revision']; approval = o['approval']
        story = hashlib.sha256(json.dumps(o['plan'], sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        if not (cover['file'] == f'r{rev}-cover_candidate.png'
                and original['file'] == f'r{rev}-cover.png'
                and old_preview['file'] == 'preview.pdf'
                and preview['file'] == 'preview-cover-repair1.pdf'
                and cover['sha256'] != original['sha256']
                and preview['sha256'] != old_preview['sha256']
                and approval['revision'] == rev and approval['master_sha256'] == master
                and approval['angle_sha256'] == angle
                and approval['plan_sha256'] == story == o.get('story_approval_sha256')
                and preview['sha256'] == o.get('preview_approval_sha256') == o.get('preview_visual_review_sha256')):
            return False
        def receipt(meta, references):
            if not (meta['generation_revision'] == rev and meta['models'] == o['models']
                    and meta['reference_sha256'] == references):
                return None
            matches = [r for r in o['image_receipts'] if r.get('receipt_id') == meta['receipt_id']]
            if len(matches) != 1:
                return None
            r = matches[0]
            if (r.get('asset') == 'cover' and r.get('status') == 'ASSET_VALIDATED'
                    and r.get('revision') == rev and r.get('requested_model') == o['models'][0]
                    and r.get('asset_sha256') == meta['sha256'] and r.get('reference_sha256') == references
                    and isinstance(r.get('prompt_sha256'), str) and len(r['prompt_sha256']) == 64
                    and all(c in '0123456789abcdef' for c in r['prompt_sha256'])):
                return r
            return None
        before = receipt(original, [master, angle]); after = receipt(cover, [master])
        if not (before and after and before['receipt_id'] != after['receipt_id']
                and before['at'] <= repair['at'] <= after['at']):
            return False
        asset(o, 'preview')
        # Check the original bytes using the same hash-checking asset reader,
        # without changing the stored order or any historical receipt.
        history = dict(o, assets=dict(assets, cover=original, preview=old_preview))
        asset(history, 'cover'); asset(history, 'preview')
        return True
    except (KeyError, TypeError, ValueError, OSError, AttributeError, IndexError):
        return False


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
        reference_match = meta['reference_sha256'] == references
        if k == 'cover' and not reference_match and references == [master, angle]:
            reference_match = repaired_cover_reference_ok(o, asset, master, angle)
        rows[k]={'width':w,'height':h,'reference_match':reference_match,'resolution_ok':min(w,h)>=768,'sha256':meta['sha256']}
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
