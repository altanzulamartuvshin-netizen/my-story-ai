"""Small provenance-aware seed, not a substitute for the missing canonical databases."""
import json, pathlib
ROOT=pathlib.Path(__file__).resolve().parent
KB=json.loads((ROOT/'research/seed_kb.json').read_text(encoding='utf8'))
SOURCES={s['source_id']:s for s in KB['sources']}
TOPICS={t['topic_id']:t for t in KB['topics']}
CLAIMS={c['claim_id']:c for c in KB.get('claims',[])}
IDEAS=[('Өнгийн харандаа','зураг зурах','харандаа'),('Жижигхэн цэцэрлэг','цэцэг услах','усны сав'),('Эвлүүлдэг тоглоом','эвлүүлдэг тоглоом угсрах','тоглоом')]

def validate():
    assert len(SOURCES)==len(KB['sources']) and len(TOPICS)==len(KB['topics'])
    for t in TOPICS.values():
        assert t['source_ids'] and set(t['source_ids'])<=SOURCES.keys() and 0<=t['min_age']<=t['max_age']<=10
        assert t['review_status']=='NOT_REVIEWED'
        assert t.get('claim_ids') and all(CLAIMS[c]['source_id'] in t['source_ids'] for c in t['claim_ids'])

def topics(age):
    if type(age)!=int or not 0<=age<=10: raise ValueError('Насыг 0–10 бүхэл тоогоор оруулна.')
    return [t for t in TOPICS.values() if t['min_age']<=age<=t['max_age']]

def topic_for(age,topic_id):
    t=TOPICS.get(topic_id)
    if t not in topics(age): raise ValueError('Энэ нас, сэдэвт баталгаажуулсан эхний өгөгдөл хүрэлцэхгүй.')
    return t

INTEREST_PLOTS={
 'toys':[('Эвлүүлдэг тоглоом','эвлүүлдэг тоглоом угсрах','тоглоом'),('Жижиг машин','тоглоомын зам хийх','машин'),('Бөмбөгний тоглоом','бөмбөгөөр тоглох','бөмбөг')],
 'animals':[('Бяцхан туулай','туулайтай танилцах','туулай'),('Шувууны цэцэрлэг','шувуу ажиглах','шувуу'),('Муурын булан','мууртай тоглох','муур')],
 'garden':[('Жижигхэн цэцэрлэг','цэцэг услах','усны сав'),('Үр суулгац','үр суулгах','үр'),('Навчны зураг','навч цуглуулах','навч')],
 'music':[('Бяцхан аялгуу','аялгуу сонсох','хөгжим'),('Хэмнэлтэй тоглоом','хэмнэл тогших','бөмбөр'),('Хамтын дуу','дуу дуулах','дуу')],
 'art':[('Өнгийн харандаа','зураг зурах','харандаа'),('Цаасан бүтээл','цаасаар бүтээл хийх','цаас'),('Өнгийн будаг','будах','будаг')]}
def ideas(n,age,topic_id,interest=None):
    t=topic_for(age,topic_id)
    return [{'id':i,'title':f'{n} ба {title.lower()}','summary':f'{n} {task} үед {t["objective"]} зорилготой богино үйл явдлыг туршина.','objective':t['objective'],'source_ids':t['source_ids']} for i,(title,task,obj) in enumerate(INTEREST_PLOTS.get(interest,IDEAS))]

def plan(n,age,topic_id,idea,interest=None):
    t=topic_for(age,topic_id)
    if type(idea)!=int or not 0<=idea<3: raise ValueError('Үлгэрийн санаа сонгоно.')
    title,task,obj=INTEREST_PLOTS.get(interest,IDEAS)[idea]
    texts=[f'{n} өнөөдөр {task} дуртай байлаа.',f'Гэтэл {obj} нь санаанд нь хүрсэнгүй. {n} бухимдав.',f'{n} түр зогсов. “Би бухимдаж байна” гэж аяархан хэллээ.',f'Дэргэд нь байсан том хүн “Би чамайг сонсож байна” гэлээ.',f'“Надад жаахан туслаач” гэж {n} хүсэв.',f'Тэд хамтдаа нэг жижиг алхам хийлээ.',f'{n} дахин оролдож үзэв. Одоо ч хэцүү санагдаж байлаа.',f'“Түр амрах уу, дахиад оролдох уу?” гэж том хүн асуулаа.',f'{n} өөрөө сонголт хийв. Тусламж хүсэж болохыг санаад инээмсэглэв.']
    if topic_id!='SEED-FEELINGS-01':
        texts=[f'{n} өнөөдөр {task} хийхээр бэлдлээ.',f'{n} хэсэг бодлоо. Яаж эхлэх вэ?',f'Том хүн {n}-ийн дэргэд сууж, сонсов.',f'“{t["practice_phrase"]}” гэж {n} хэлэв.',f'Том хүн “Чи хүсвэл хамт туршъя” гэлээ.',f'{n} нэг жижиг алхам хийлээ.',f'{n} түр амраад дахин бодов.',f'Том хүн {n}-ийн сонголтыг сонслоо.',f'{n} өнөөдөр туршсан зүйлээ гэрийнхэндээ ярив.']
    scenes=['child begins favorite activity','child pauses near difficult object, disappointed','child names a feeling calmly','caregiver sits nearby and listens','child asks caregiver for help','child and caregiver try one small step','child tries again, still thoughtful','caregiver offers a choice of resting or trying','child smiles gently after choosing']
    return {'title':f'{n} ба {title.lower()}','cover_scene':f'Child and caregiver in a familiar cozy setting, {obj}, calm hopeful mood','pages':[{'text':x,'scene':f'{y}; activity: {task}; object: {obj}; topic: {t.get("english_topic","feelings and help")}'} for x,y in zip(texts,scenes)]}

validate()
