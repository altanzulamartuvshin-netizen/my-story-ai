"""Private, local parent questionnaire and still-image storage. No face recognition.
Real photo cloud transfer is deliberately denied; offline Qwen is a separately gated pilot.
"""
import hashlib, io, json, re, time, uuid
from PIL import Image, ImageStat, ImageFilter
import config, engine, knowledge
import cast_policy
CONSENT_VERSION='local-photo-consent-v1-20261201'
FIELDS={'toy':80,'animal':50,'color':40,'clothing':80,'goal':220,'daily_context':350,'practice':180,'setting':100,'interests':120,'appearance':120}
INTERESTS={'art','garden','toys','animals','music'}
# Allowlisted visual attributes: no nickname or raw questionnaire text is sent to AI.
VISUAL_CHOICES = {"gender":{"girl":"girl","boy":"boy","other":"gender-neutral"},"hair_color":{"black":"black","brown":"brown","blond":"blond","red":"auburn"},"hair_style":{"short":"short straight","long":"long straight","curly":"curly","braids":"braided","wavy":"wavy"},"eye_color":{"brown":"brown","black":"dark brown","hazel":"hazel","blue":"blue","green":"green"},"skin_tone":{"light":"light","medium":"medium","tan":"tan","dark":"dark"},"face_shape":{"round":"round face","oval":"oval face","freckles":"freckles"},"outfit_style":{"green":"green jacket and yellow scarf","blue":"blue sweater and dark trousers","red":"red shirt and blue trousers","traditional":"traditional Mongolian deel"}}
def description_order_fields(p):
    if not p or p['profile_mode']!='description' or not p['fictional']:
        return {}
    a=p['answers']
    if not a.get('hair_color'):
        return {}  # Legacy profiles retain their existing reference contract.
    def selected(field):
        return VISUAL_CHOICES[field].get(a.get(field,''),'')
    return {'reference_kind':'description','gender':a.get('gender',''),
            'outfit':selected('outfit_style') or 'Fictional teal outfit',
            'appearance':{'hair_color':selected('hair_color'),'hair_style':selected('hair_style'),
                          'eye_color':selected('eye_color'),'skin_tone':selected('skin_tone'),
                          'features':selected('face_shape')}}

GOAL_WORDS={
 'RECON-FEELING':('мэдрэмж','сэтгэл'), 'RECON-HELP':('тусламж','тусла'),
 'RECON-UPSET':('уйл','бухим'), 'RECON-WAIT':('хүлээ','ээлж'),
 'RECON-CHOICE':('сонголт','өөр сонго'), 'RECON-CLOTHES':('хувцас','даашинз'),
 'RECON-HAIR':('үсний','үсээ','үс зас'), 'RECON-CONFIDENCE':('итгэл','итгэх'),
 'RECON-FRIEND':('найз','хуваалц'), 'RECON-HABIT':('дадал','шүд','гараа уга')}

def parse(b):
    q=b.get('questionnaire'); fictional=b.get('fictional')
    if not isinstance(q,dict) or type(fictional) is not bool or b.get('consent') is not True or q.get('guardian') is not True or q.get('local_processing_consent') is not True:raise ValueError('Guardian consent and local processing consent required')
    if not fictional and not config.PRIVATE_PHOTO_STORAGE_CONFIRMED:raise ValueError('Real child profiles disabled until owner confirms protected local storage and retention controls')
    m=q.get('age_months'); mode=q.get('profile_mode')
    if type(m) is not int or not 0<=m<=131 or mode not in ('description','photo'):raise ValueError('Invalid age in months or profile mode')
    if config.DESCRIPTION_ONLY and (not fictional or mode!='description'):
        raise ValueError('Энэ туршилтад зөвхөн зураггүй зохиомол дүр зөвшөөрнө.')
    a={}
    for field, choices in VISUAL_CHOICES.items():
        v=q.get(field,'')
        if not isinstance(v,str) or (v and v not in choices):
            raise ValueError('Invalid visual choice: '+field)
        if v:a[field]=v
    if any(a.get(k) for k in VISUAL_CHOICES if k!='gender') and not a.get('hair_color'):
        raise ValueError('Үсний өнгийг сонгоно уу.')
    for k,n in FIELDS.items():
        v=q.get(k,'')
        if v!='':a[k]=engine.safe_str(v,n)
    interest=q.get('interest','art')
    if interest not in INTERESTS:raise ValueError('Invalid interest')
    a['interest']=interest
    pages = q.get('pages', 10)
    if q.get('language','mn') != 'mn' or type(pages) is not int or pages not in (10, 13):
        raise ValueError('Ном монгол хэлээр, хавтастайгаа 10 эсвэл 13 хуудастай байна.')
    a.update(language='mn', pages=pages)
    companion=cast_policy.parse(q.get('companion'),fictional=fictional,mode=mode,pages=pages)
    if companion:a['companion']=companion
    topic=q.get('goal_topic','')
    if topic:knowledge.topic_for(m//12,topic);a['goal_topic']=topic
    return m//12,{'fictional':int(fictional),'profile_mode':mode,'age_months':m,'answers':a,'consent_version':CONSENT_VERSION,'guardian_consent_at':int(time.time()),'local_processing_consent':1}

def record(c,i,p):
    c.execute('INSERT INTO child_questionnaires VALUES (?,?,?,?,?,?,?,?)',(i,p['fictional'],p['profile_mode'],p['age_months'],json.dumps(p['answers'],ensure_ascii=False),p['consent_version'],p['guardian_consent_at'],p['local_processing_consent']))

def get(c,i):
    r=c.execute('SELECT * FROM child_questionnaires WHERE child_id=?',(i,)).fetchone()
    if not r:return None
    d=dict(r);d['answers']=json.loads(d['answers']);d['fictional']=bool(d['fictional']);return d

def photos(c,i,include_data=False):
    cols='id,sha256,quality,created'+(',data' if include_data else '')
    rows=[dict(r) for r in c.execute('SELECT '+cols+' FROM child_photos WHERE child_id=? ORDER BY created,rowid',(i,))]
    for r in rows:r['quality']=json.loads(r['quality'])
    return rows

def check_image(raw):
    clean=engine.normalized(raw)
    with Image.open(io.BytesIO(clean)) as im:
        if min(im.size)<256:raise ValueError('Use a clear picture at least 256 pixels on each side')
        gray=im.convert('L');gray.thumbnail((256,256));st=ImageStat.Stat(gray)
        mean=st.mean[0];contrast=st.stddev[0];edges=ImageStat.Stat(gray.filter(ImageFilter.FIND_EDGES).crop((1,1,gray.width-1,gray.height-1))).stddev[0]
        if not 25<=mean<=235 or contrast<10 or edges<3:raise ValueError('Picture appears too dark, bright, flat or blurred; upload a clearer picture')
        return clean,{'width':im.width,'height':im.height,'brightness':round(mean,2),'contrast':round(contrast,2),'edge_stddev':round(edges,2),'format':'PNG','metadata_removed':True,'technical_status':'HEURISTIC_PASS','face_visibility':'HUMAN_ATTESTATION_REQUIRED','person_count':'NOT_AUTOMATICALLY_VERIFIED'}

def upload(c,i,p,raw,attested):
    if config.DESCRIPTION_ONLY:raise ValueError('Зураг оруулах горим хаалттай.')
    if not p or p['profile_mode']!='photo' or not p['local_processing_consent'] or (not p['fictional'] and not config.PRIVATE_PHOTO_STORAGE_CONFIRMED):raise ValueError('Photo profile and active local consent required')
    if attested is not True:raise ValueError('Confirm one child only, no other people, clear face and authorized reference')
    if c.execute('SELECT 1 FROM orders WHERE child_id=?',(i,)).fetchone():raise ValueError('References locked while orders exist; delete orders first')
    existing=photos(c,i)
    if len(existing)>=3:raise ValueError('Maximum 3 reference photos')
    clean,quality=check_image(raw);h=hashlib.sha256(clean).hexdigest()
    if any(r['sha256']==h for r in existing):raise ValueError('Duplicate reference')
    key=uuid.uuid4().hex;created=int(time.time())
    c.execute('INSERT INTO child_photos VALUES (?,?,?,?,?,?,?)',(key,i,clean,h,json.dumps(quality),1,created));return {'id':key,'sha256':h,'quality':quality,'created':created}

def recommend(ch,p):
    supported=knowledge.topics(ch['age']);a=p['answers'] if p else {};goal=a.get('goal_topic');text=(a.get('goal','')+' '+a.get('practice','')).casefold()
    matches=[t for t in supported if t['topic_id']==goal] if goal else [t for t in supported if any(w in text for w in GOAL_WORDS.get(t['topic_id'],()))]
    return {'status':'SUPPORTED_TOPIC' if len(matches)==1 else 'NEEDS_TOPIC_SELECTION' if supported else 'INSUFFICIENT_EVIDENCE','recommended_topic_id':matches[0]['topic_id'] if len(matches)==1 else None,'candidates':matches or supported,'review_status':'NOT_REVIEWED','method':'RULE_BASED_ROUTING_NOT_DIAGNOSIS','question':None if len(matches)==1 else 'Хөгжлийн нэг зорилго сонгоно уу.' if supported else 'Энэ насны баталгаажуулсан эхний сэдэв одоогоор байхгүй.'}

def gate(p,mode,rows):
    if config.DESCRIPTION_ONLY and p and (not p['fictional'] or p['profile_mode']!='description' or rows):
        raise ValueError('Зурагтай эсвэл бодит хүүхдийн үйлдвэрлэл хаалттай.')
    if not p:return
    cast_policy.gate(cast_policy.from_profile(p),mode)
    if not p['local_processing_consent']:raise ValueError('Consent missing')
    if p['profile_mode']=='photo' and (not rows or mode=='DEMO_FIXTURE'):raise ValueError('Upload 1–3 references and choose a reference-based AI provider; no fixture substitution')
    if not p['fictional']:
        if mode!='LOCAL_QWEN' or not config.real_local_ready():raise ValueError('Real child generation BLOCKED: offline Qwen with verified rights, protected storage and model required. No external photo transfer.')
        if p['profile_mode']!='photo':raise ValueError('This real-child pilot requires an explicit reference photo; fictional description option is separate')
    if len(rows)>3:raise ValueError('Invalid reference count')
    for r in rows:
        if hashlib.sha256(r['data']).hexdigest()!=r['sha256']:raise ValueError('Reference data hash mismatch')
