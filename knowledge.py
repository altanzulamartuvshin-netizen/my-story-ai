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

def plan(n,age,topic_id,idea,interest=None,interior_pages=9):
    t=topic_for(age,topic_id)
    if type(idea)!=int or not 0<=idea<3: raise ValueError('Үлгэрийн санаа сонгоно.')
    title,task,obj=INTEREST_PLOTS.get(interest,IDEAS)[idea]
    if interior_pages == 12:
        return twelve_page_plan(n, age, title, task, obj, t)
    texts=[f'{n} өнөөдөр {task} дуртай байлаа.',f'Гэтэл {obj} нь санаанд нь хүрсэнгүй. {n} бухимдав.',f'{n} түр зогсов. “Би бухимдаж байна” гэж аяархан хэллээ.',f'Дэргэд нь байсан том хүн “Би чамайг сонсож байна” гэлээ.',f'“Надад жаахан туслаач” гэж {n} хүсэв.',f'Тэд хамтдаа нэг жижиг алхам хийлээ.',f'{n} дахин оролдож үзэв. Одоо ч хэцүү санагдаж байлаа.',f'“Түр амрах уу, дахиад оролдох уу?” гэж том хүн асуулаа.',f'{n} өөрөө сонголт хийв. Тусламж хүсэж болохыг санаад инээмсэглэв.']
    if topic_id!='SEED-FEELINGS-01':
        texts=[f'{n} өнөөдөр {task} хийхээр бэлдлээ.',f'{n} хэсэг бодлоо. Яаж эхлэх вэ?',f'Том хүн {n}-ийн дэргэд сууж, сонсов.',f'“{t["practice_phrase"]}” гэж {n} хэлэв.',f'Том хүн “Чи хүсвэл хамт туршъя” гэлээ.',f'{n} нэг жижиг алхам хийлээ.',f'{n} түр амраад дахин бодов.',f'Том хүн {n}-ийн сонголтыг сонслоо.',f'{n} өнөөдөр туршсан зүйлээ гэрийнхэндээ ярив.']
    scenes=['child begins favorite activity','child pauses near difficult object, disappointed','child names a feeling calmly','caregiver sits nearby and listens','child asks caregiver for help','child and caregiver try one small step','child tries again, still thoughtful','caregiver offers a choice of resting or trying','child smiles gently after choosing']
    return {'title':f'{n} ба {title.lower()}','cover_scene':f'Child and caregiver in a familiar cozy setting, {obj}, calm hopeful mood','pages':[{'text':x,'scene':f'{y}; activity: {task}; object: {obj}; topic: {t.get("english_topic","feelings and help")}'} for x,y in zip(texts,scenes)]}

def twelve_page_plan(name, age, title, task, obj, topic):
    phrase = topic.get('practice_phrase', 'Надад жаахан туслаач')
    rows = [
        (f'{name} {task} гэж бэлдлээ.', 'child begins favorite activity', 'curious'),
        ('Гэтэл санаанд нь хүрсэнгүй. Одоо яах вэ?', 'child pauses near difficult object', 'disappointed'),
        ('“Нэг жижиг алхам” гэж хүүхэд шивнэлээ.', 'child names a feeling while speaking quietly', 'thoughtful'),
        ('Том хүн дэргэд нь суугаад сонсов.', 'caregiver sits nearby and listens', 'reassured'),
        (f'“{phrase}” гэж {name} хэлэв.', 'child asks caregiver for help', 'hopeful'),
        ('Тэд нэг жижиг алхам хийлээ.', 'child and caregiver try together', 'focused'),
        ('Хүүхэд өөрөө дахин оролдов.', 'child tries again', 'determined'),
        ('“Түр амрах уу?” гэж том хүн асуулаа.', 'caregiver offers a choice', 'thoughtful'),
        ('Хүүхэд түр амрахаар шийдлээ. Чи яах байсан бэ?', 'child takes a quiet pause with hands in lap', 'calm'),
        ('“Нэг жижиг алхам” гэж хэлээд хүүхэд бослоо.', 'child stands and reaches toward the activity', 'ready'),
        ('Хүүхэд хийсэн зүйлээ том хүнд үзүүллээ.', 'child shows the result to the caregiver', 'proud'),
        (f'{name} инээмсэглэв. “Тусалсанд баярлалаа!”', 'child smiles gently after choosing', 'happy'),
    ]
    extra = (
        'Өрөө дулаахан байлаа. Том хүн ширээний дэргэд байв.', 'Хүүхэд гараа түр амраав.',
        'Яарах хэрэггүй байлаа. Хүүхэд нэг удаа гүнзгий амьсгаа авав.',
        'Хүүхэд үгээ бодов. Том хүн яаруулсангүй.',
        'Том хүн толгой дохив. Хүүхэд арай тайвшрав.',
        'Тэд яарсангүй. Хүүхэд юу болж байгааг ажиглав.',
        'Энэ удаа арай амар байлаа. Гэхдээ жаахан хэцүү хэвээр байв.',
        'Хүүхэд хоёр сонголтыг бодов. Том хүн хариуг нь хүлээв.',
        'Хүүхэд гараа өвдөг дээрээ тавив.', 'Том хүн дэргэд нь байлаа. Хүүхэд дахин оролдож болно гэдгээ мэдэв.',
        'Том хүн ойроос харав. Хүүхэд жижигхэн ахиц гаргаснаа анзаарав.',
        'Том хүн инээмсэглэн толгой дохив.',
    )
    location = 'The same room, same window behind the table, warm daylight from the right'
    pages = []
    for index, (text, action, emotion) in enumerate(rows):
        if age >= 6:
            text += ' ' + extra[index]
        scene = f'{action}. Main object: {obj}. {location}. Child emotion: {emotion}. No written text.'
        pages.append({'text': text, 'scene': scene, 'emotion': emotion, 'props': [obj], 'location': location})
    return {'title':f'{name} ба {title.lower()}','cover_scene':f'Child and caregiver in a familiar cozy setting with {obj}, calm hopeful mood, no written text','pages':pages}

validate()
