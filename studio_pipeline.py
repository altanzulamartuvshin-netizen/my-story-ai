"""New orchestration over preserved V4 asset, provider, consent and quota primitives."""
import io, hashlib, json, os, time, copy, uuid, sqlite3
from PIL import Image, ImageEnhance, ImageFilter, ImageOps, ImageDraw
import engine, config, providers, renderer, character_qa, knowledge, strict_character, print_pdf
from flipbook.build_flipbook import build as flipbook
# One identity, three finishes. The canon string is what Style Lock stores and reapplies.
IDENTITY='STYLE LOCK IDENTITY: identical face structure, hair, apparent age, clothing, toy, pose and story event. Change only the rendering medium. Do not redesign the character on later pages.'
STYLES={
 'A':'STYLE_A_CLEAR_2D. Clear 2D storybook: clean outlines, expressive character, balanced vivid colors, simple background, clear focal action, professional children\'s picture book illustration.',
 'B':'STYLE_B_SOFT_WATERCOLOR. Soft watercolor storybook: traditional watercolor texture, soft brushwork, gentle colors, warm natural light, subtle paper texture, artistic children\'s book illustration.',
 'C':'STYLE_C_WARM_3D. Warm 3D animated storybook: stylized 3D cartoon character, rounded natural facial features, expressive eyes, detailed curly hair, soft cinematic lighting, realistic fabric texture, warm atmosphere, age-appropriate body proportions, professional animated children\'s storybook aesthetic.',
}
def style_lock_record(style_id, sample_sha):
    if style_id not in STYLES: raise ValueError('Choose available style')
    return {'id':style_id,'sample_sha256':sample_sha,'canon':STYLES[style_id],'identity':IDENTITY}
def locked_style(o):
    lock=o.get('style_lock') or {}
    sid=lock.get('id')
    if sid not in STYLES: raise ValueError('Style Lock missing')
    if lock.get('canon')!=STYLES[sid] or lock.get('identity')!=IDENTITY: raise ValueError('Style Lock changed')
    return lock['canon'], lock['identity']
def style_clause(canon, identity):
    return canon+' '+identity


class StudioFixtureProvider:
    """Deterministic visual QA fixture. NOT AI, not a likeness or actual style benchmark."""
    def edit(self,refs,prompt):
        from fixture_visual import art
        return art(prompt,STYLES)

def single_master_scene(o):
    """Explicit opt-in for the isolated, description-only EXEC17 synthetic pilot."""
    policy=o.get('scene_reference_policy')
    if policy is None:return False
    if (policy!='EXEC17_SINGLE_MASTER_SCENE_V1' or o.get('mode')!='FREE_CF_BOOK'
        or o.get('synthetic_only') is not True or o.get('strict_character')
        or o.get('story_origin')!='AI_DRAFT_EDITED'
        or o.get('scene_repair',{}).get('status')!='CANDIDATE_READY'
        or o.get('cover_repair',{}).get('status')!='CANDIDATE_READY'):
        raise ValueError('Unknown or incomplete single-master scene policy')
    return True

def single_master_prompt(o,scene,*,cover=False):
    desc,_=locked_style(o)
    action=('Make the completed round yellow sun with rays clearly visible ON THE PAPER held toward the viewer; '
            'child and mother seated at the small wooden table, warm book-cover composition. '
            'Leave a little breathing room; no written title or lettering. ') if cover else ''
    return (
        'Create ONE NEW complete storybook illustration, not a portrait or a reference sheet. '
        'SCENE AND ACTION FIRST: '+scene+' '+action+
        'Use the single supplied master image ONLY as the fictional child identity and outfit reference: '
        'same curly brown hair, rounded face, apparent preschool age, teal/green coat, mustard scarf, trousers and shoes. '
        'When the mother appears, show the same kind adult with brown hair tied back, beige knit sweater and dark trousers. '
        'Change pose, gaze, expression, camera, composition and environment to match THIS scene. '
        'Keep the cozy indoor setting, small wooden drawing table and bright yellow sun drawing on paper when called for. '
        'Do not copy the standing reference pose, its plain backdrop or floating sun. '
        'One continuous illustration, no split screen, collage, diptych, duplicate child, text, labels or logos. '+desc)

def provider(o):
    return StudioFixtureProvider() if o['mode']=='DEMO_FIXTURE' else engine.provider(o)

def validated_asset(o,key):
    """A persisted image is reusable only with a matching completed receipt.
    Legacy complete receipts are supported; uncommitted/orphaned images are not.
    This is provenance validation, NOT visual likeness or a live-provider test.
    """
    path=engine.asset(o,key)
    if o['mode']=='DEMO_FIXTURE':return path
    meta=o['assets'][key]
    def matches(r):
        if (r.get('asset')!=key or r.get('status')!='ASSET_VALIDATED'
            or r.get('asset_sha256')!=meta['sha256']
            or r.get('requested_model')!=o['models'][0]
            or meta.get('models')!=o['models']
            or r.get('reference_sha256')!=meta.get('reference_sha256')):return False
        if meta.get('receipt_id') or meta.get('generation_revision') is not None:
            if (not meta.get('receipt_id') or r.get('receipt_id')!=meta['receipt_id']
                or type(meta.get('generation_revision')) is not int
                or r.get('revision')!=meta['generation_revision']
                or not 1<=meta['generation_revision']<=o['revision']):return False
        if o.get('strict_character'):
            return (r.get('policy_sha256')==meta.get('policy_sha256')==strict_character.POLICY_SHA
                    and bool(meta.get('prompt_sha256')) and r.get('prompt_sha256')==meta['prompt_sha256'])
        return True
    if not any(matches(r) for r in o.get('image_receipts',[])):
        raise ValueError('Image receipt missing or mismatched; operator reconciliation required')
    return path

def produce(o,key,p,refs,prompt):
    # Never replace an already registered image implicitly. Explicit repair removes
    # the selected asset from the manifest first.
    if key in o['assets']:raise ValueError('Image already registered')
    if o['mode']=='DEMO_FIXTURE':return engine.put(o,key,p.edit(refs,prompt),refs)
    if any(x.get('asset')==key and x.get('status')=='RESERVED_UNKNOWN' for x in o.get('image_receipts',[])):
        raise ValueError('Image attempt outcome unknown; reconcile before retry')
    receipt={'receipt_id':uuid.uuid4().hex,'revision':o['revision'],'asset':key,'requested_model':o['models'][0],'status':'RESERVED_UNKNOWN','at':time.time(),'prompt_sha256':engine.digest(prompt.encode()),'reference_sha256':[engine.digest(x.read_bytes()) for x in refs],'usage':None,'actual_model_version':None}
    o.setdefault('image_receipts',[]).append(receipt);engine.save(o)
    response_received=False;candidate=None
    try:
        raw=p.edit(refs,prompt);response_received=True;receipt['response_sha256']=engine.digest(raw)
        if o.get('strict_character') and getattr(p,'last_request_meta',None):receipt['transport']=p.last_request_meta.copy()
        # The provider may update cost_attempts on o. Copy AFTER it returns.
        # Write the file, then commit the asset and its completed receipt together.
        # A crash before the DB commit leaves an orphan file, never a usable asset.
        candidate=copy.deepcopy(o);r=candidate['image_receipts'][-1]
        path=engine.put(candidate,key,raw,refs,persist=False)
        meta=candidate['assets'][key];meta.update(receipt_id=r['receipt_id'],generation_revision=r['revision'])
        if o.get('strict_character'):
            meta.update(policy_sha256=strict_character.POLICY_SHA,prompt_sha256=r['prompt_sha256']);r['policy_sha256']=strict_character.POLICY_SHA
        r.update(status='ASSET_VALIDATED',asset_sha256=engine.digest(path.read_bytes()))
        engine.save(candidate)
        o.clear();o.update(candidate);return path
    except Exception:
        # A commit exception can be ambiguous. If the exact validated receipt
        # is already durable, reuse that image rather than rewriting the ledger.
        if candidate is not None:
            try:
                with engine.db() as c:
                    row=c.execute('SELECT data FROM orders WHERE id=?',(o['id'],)).fetchone()
                durable=json.loads(row['data']) if row else {}
                if durable.get('assets',{}).get(key,{}).get('receipt_id')==receipt['receipt_id']:
                    path=validated_asset(durable,key)
                    o.clear();o.update(durable);return path
            except (OSError,ValueError,KeyError,RuntimeError,TypeError, sqlite3.Error):
                pass
        receipt['status']='FAILED_OR_UNKNOWN'
        if o.get('strict_character') and getattr(p,'last_request_meta',None):receipt['transport']=p.last_request_meta.copy()
        # A response may have consumed quota even if local validation/commit failed.
        # Never automatically retry a hosted call after such an outcome.
        if response_received and o['mode'] in config.CLOUD_MODES:
            engine.stop_cloud('image','response_received_asset_not_committed')
        engine.save(o);raise

def prepare_styles(i,t):
    with engine.LOCK:
        o=engine.load(i,t)
        if o['state'] not in ('PHOTO_UPLOADED','PREVIEW_FAILED') or o.get('preview_phase')=='select':raise ValueError('Style preview unavailable in current state')
        missing=[s for s in STYLES if 'style'+s not in o['assets']]
        strict=bool(o.get('strict_character'))
        for s in STYLES:
            if 'style'+s in o['assets']:validated_asset(o,'style'+s)
        if missing:engine.capacity(o,len(missing)+12+int(strict))
        p=provider(o) if missing else None
        o['state']='PREPARING';o['preview_phase']='styles';o['revision']=1;o['progress']=3-len(missing);engine.save(o)
        try:
            refs=strict_character.source_paths(o,engine.root(o)) if strict else [engine.root(o)/'photo-1.png']
            if engine.digest(refs[0].read_bytes())!=o['source_hashes'][0]:raise ValueError('Reference changed')
            visual=o.get('topic_snapshot',{}).get('visual_rule','One clear focal event, low clutter')
            same='Identical camera, pose, clothing, hair, toy and event for styles A, B and C. '+IDENTITY
            for style,description in STYLES.items():
                key='style'+style
                if key in o['assets']:validated_asset(o,key);continue
                prompt=strict_character.build(o,'preview',style_clause(description,IDENTITY),o['plan']['pages'][0]['scene'],refs) if strict else f'{style_clause(description,IDENTITY)} {same} Same fictional child from image 0. Visual rule: {visual}. Scene: {o["plan"]["pages"][0]["scene"]}. No text.'
                produce(o,key,p,refs,prompt);o['progress']+=1;engine.save(o)
            if len({o['assets']['style'+s]['sha256'] for s in STYLES})!=3:raise ValueError('Duplicate style previews; operator review required')
            o['state']='STYLE_PREVIEW';engine.save(o)
        except Exception:
            o['state']='PREVIEW_FAILED';engine.save(o);raise

def select_style(i,t,s):
    with engine.LOCK:
        o=engine.load(i,t)
        if s not in STYLES or not (o['state']=='STYLE_PREVIEW' or (o['state']=='PREVIEW_FAILED' and o.get('preview_phase')=='select' and o.get('style_lock',{}).get('id')==s)):raise ValueError('Choose available style')
        sample=validated_asset(o,'style'+s);strict=bool(o.get('strict_character'));refs0=strict_character.source_paths(o,engine.root(o)) if strict else [engine.root(o)/'photo-1.png']
        if engine.digest(refs0[0].read_bytes())!=o['source_hashes'][0]:raise ValueError('Reference changed')
        lock=style_lock_record(s,engine.digest(sample.read_bytes()))
        if o.get('style_lock') and o['style_lock']!=lock:raise ValueError('Style lock changed')
        keys=('master','angle','cover','page01')+ (('sheet',) if strict else ())
        for key in keys:
            if key in o['assets']:validated_asset(o,key)
        missing=sum(k not in o['assets'] for k in keys)
        if missing:engine.capacity(o,missing+sum(f'page{x:02d}' not in o['assets'] for x in range(2,10)))
        p=provider(o) if missing else None
        o['state']='PREPARING';o['preview_phase']='select';o['style_lock']=lock;engine.save(o)
        def make(key,refs,prompt):return validated_asset(o,key) if key in o['assets'] else produce(o,key,p,refs,prompt)
        try:
            desc,ident=locked_style(o);clause=style_clause(desc,ident)
            if strict:
                master_refs=refs0+[sample]
                master=make('master',master_refs,strict_character.build(o,'master',clause,'Front portrait and full body',master_refs))
                angle=make('angle',[master],strict_character.build(o,'angle',clause,'45-degree second angle',[master]));refs=[master,angle]
                make('sheet',refs,strict_character.build(o,'sheet',clause,'Front, side, full body, expression reference panels',refs))
                for key,scene in [('cover',o['plan']['cover_scene']),('page01',o['plan']['pages'][0]['scene'])]:
                    variation=o.get('repair_counts',{}).get(key,0)
                    make(key,refs,strict_character.build(o,'page',clause,scene+f' Repair variation {variation}',refs))
            else:
                master=make('master',[refs0[0],sample],f'MASTER PORTRAIT. {clause} Keep fictional reference child, same clothing and age. Full body, neutral background, no text.');angle=make('angle',[master],f'{clause} Exact same child, three-quarter view, same face and outfit, no text.');refs=[master,angle]
                for key,scene in [('cover',o['plan']['cover_scene']),('page01',o['plan']['pages'][0]['scene'])]:make(key,refs,f'{clause} Same child from references, no letters. {o.get("topic_snapshot",{}).get("visual_rule","")} {scene}')
            o['state']='PREVIEW_READY';o['progress']=4+int(strict);engine.save(o)
        except Exception:
            o['state']='PREVIEW_FAILED';engine.save(o);raise

def build_book(i,t):
    with engine.LOCK:
        o=engine.load(i,t)
        if o['state'] not in ('APPROVED','BUILD_FAILED'):raise ValueError('Approved master and style required')
        a=o['approval']; desc,ident=locked_style(o); clause=style_clause(desc,ident); style=o['style_lock']['id']; master=validated_asset(o,'master');angle=validated_asset(o,'angle');cover=validated_asset(o,'cover');sample=validated_asset(o,'page01');choice=validated_asset(o,'style'+style)
        if a['revision']!=o['revision'] or a['master_sha256']!=engine.digest(master.read_bytes()) or a['angle_sha256']!=engine.digest(angle.read_bytes()) or a['cover_sha256']!=engine.digest(cover.read_bytes()) or a['sample_sha256']!=engine.digest(sample.read_bytes()) or a['plan_sha256']!=engine.digest(json.dumps(o['plan'],sort_keys=True,ensure_ascii=False).encode()) or o['style_lock']['sample_sha256']!=engine.digest(choice.read_bytes()):raise ValueError('Locked assets changed')
        strict=bool(o.get('strict_character'))
        single=single_master_scene(o)
        if single:
            for k in ('cover','page01'):
                if o['assets'][k].get('reference_sha256')!=[o['assets']['master']['sha256']]:
                    raise ValueError('Single-master preview reference mismatch')
        if strict:
            strict_character.assert_lock(o,validated_asset);strict_character.source_paths(o,engine.root(o))
        missing=sum(f'page{x:02d}' not in o['assets'] for x in range(2,10))
        # Finalize already generated pages without a provider or additional quota.
        # No request is made when all ten image assets have completed receipts.
        for x in range(2,10):
            key=f'page{x:02d}'
            if key in o['assets']:validated_asset(o,key)
        if missing:engine.capacity(o,missing)
        p=provider(o) if missing else None
        o['state']='BUILDING';engine.save(o)
        try:
            for x,scene in enumerate(o['plan']['pages'],1):
                key=f'page{x:02d}'
                if key not in o['assets']:
                    refs=[master] if single else [master,angle]
                    variation=f' Repair variation {o.get("repair_counts",{}).get(key,0)}'
                    if single:prompt=single_master_prompt(o,scene['scene'])
                    elif strict:prompt=strict_character.build(o,'page',clause,scene['scene']+variation,refs)
                    else:prompt=f'{clause} Same fictional child, same clothes, hair, age and toy, no text. {o.get("topic_snapshot",{}).get("visual_rule","")} Scene {x}: {scene["scene"]}.'+variation
                    produce(o,key,p,refs,prompt)
                else:validated_asset(o,key)
                o['progress']=3+x;engine.save(o)
            root=engine.root(o);renderer.render(o['plan'],cover,[validated_asset(o,f'page{x:02d}') for x in range(1,10)],root/'book.tmp.pdf',o['mode']);os.replace(root/'book.tmp.pdf',root/'book.pdf')
            o['assets']['book']={'file':'book.pdf','sha256':engine.digest((root/'book.pdf').read_bytes())}
            pages=[validated_asset(o,f'page{x:02d}') for x in range(1,10)];lay=print_pdf.render_print(o['plan'],cover,pages,root/'print.tmp.pdf',o['mode']);os.replace(root/'print.tmp.pdf',root/'print.pdf')
            o['assets']['print']={'file':'print.pdf','sha256':engine.digest((root/'print.pdf').read_bytes()),'preflight':print_pdf.preflight(root/'print.pdf',lay)}
            o['quality']=character_qa.inspect(o,engine.asset)
            flipbook(root/'book.pdf',root/'flipbook.html',o['plan']['title']);o['assets']['flipbook']={'file':'flipbook.html','sha256':engine.digest((root/'flipbook.html').read_bytes())}
            import parent_guide
            parent_guide.render(guide(i,t,o['topic_id']),root/'guide.pdf');o['assets']['guide']={'file':'guide.pdf','sha256':engine.digest((root/'guide.pdf').read_bytes())}
            o['review_digest']=character_qa.review_digest(o);o['state']='BOOK_REVIEW';engine.save(o)
        except Exception:
            o['state']='BUILD_FAILED';engine.save(o);raise

def guide(i,t,topic_id):
    o=engine.load(i,t);topic=o.get('topic_snapshot') or knowledge.TOPICS[topic_id]
    return {'title':o['plan']['title'],'objective':topic['objective'],'guidance':topic['parent_guidance'],'sources':o.get('source_snapshot') or [knowledge.SOURCES[s] for s in topic['source_ids']],'limitations':topic['limitations'],'review_status':'NOT_REVIEWED','kb_version':o.get('kb_version',knowledge.KB['version']),'claim_ids':topic.get('claim_ids',[])}


def repair(i,t,b):
    engine.repair(i,t,b)
    o=engine.load(i,t)
    for k in ('flipbook','guide','print'):o['assets'].pop(k,None)
    engine.save(o)
