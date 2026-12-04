"""Bounded, fictional supporting-cast pilot and honest attempt accounting.
No extra-character AI production, price changes, or external requests.
"""
import copy
import re
import config
import engine

ROLES={'mother':('Ээж нь','the child\'s mother'), 'father':('Аав нь','the child\'s father'),
       'sister':('Эгч нь','an older sister'), 'brother':('Ах нь','an older brother'),
       'grandmother':('Эмээ нь','a grandmother'), 'grandfather':('Өвөө нь','a grandfather'),
       'friend':('Найз нь','a fictional friend'), 'cat':('Муур нь','a pet cat'),
       'dog':('Нохой нь','a pet dog'), 'rabbit':('Туулай нь','a pet rabbit')}
PETS={'cat','dog','rabbit'}
LOOKS={'human':{'black_hair','brown_hair','blond_hair'}, 'pet':{'white_fur','brown_fur','black_fur'}}

def parse(raw, *, fictional, mode, pages):
    if raw is None:return None
    if not fictional or mode!='description' or pages!=13:
        raise ValueError('Нэмэлт дүр зөвхөн зураггүй зохиомол 13 хуудаст туршилтад боломжтой.')
    if not isinstance(raw,dict) or set(raw)-{'kind','role','nickname','look'}:
        raise ValueError('Нэг нэмэлт дүрийн мэдээлэл оруулна уу.')
    kind,role=raw.get('kind'),raw.get('role')
    if kind not in ('general','personalized') or not isinstance(role,str) or role not in ROLES:
        raise ValueError('Нэмэлт дүрийн төрөл, үүргийг сонгоно уу.')
    name=raw.get('nickname','');look=raw.get('look','')
    if not isinstance(name,str) or not isinstance(look,str):raise ValueError('Нэмэлт дүрийн мэдээлэл буруу.')
    name=name.strip()
    if name:
        name=engine.safe_str(name,20)
        if not re.fullmatch(r'[^\W\d_]+(?:[ -][^\W\d_]+)*',name):raise ValueError('Зөвхөн зохиомол хоч оруулна уу.')
    if kind=='general' and look:raise ValueError('Төрхийн тусгай сонголт нь хувьчилсан дүрд хамаарна.')
    if kind=='personalized' and (not name or look not in LOOKS['pet' if role in PETS else 'human']):
        raise ValueError('Хувьчилсан дүрд зохиомол хоч ба төрхийн тохирох сонголт шаардлагатай.')
    return {'kind':kind,'role':role,'nickname':name,'look':look}

def from_profile(profile):
    return (profile or {}).get('answers',{}).get('companion')

def gate(companion,mode):
    if not companion:return
    if companion.get('kind')!='general':raise ValueError('Хувьчилсан нэмэлт дүр хадгалагдсан. Олон дүрийн AI чанар баталгаажаагүй тул үйлдвэрлэл хаалттай.')
    if mode!='DEMO_FIXTURE':raise ValueError('Нэмэлт дүрийн үйлдвэрлэл одоогоор зөвхөн AI биш fixture туршилтад нээлттэй.')

def apply(plan,companion):
    if not companion:return plan
    gate(companion,'DEMO_FIXTURE')
    if len(plan['pages'])!=12:raise ValueError('Нэмэлт дүрд 12 өгүүлэмж шаардлагатай.')
    result=copy.deepcopy(plan);page=result['pages'][10];role=companion['role']
    label,english=ROLES[role];name=companion['nickname'] or label
    # Local nickname only in story text. Provider-facing scene is fixed allowlisted data.
    ending=' ч баярлав.' if role not in PETS else ' дэргэд нь байлаа.'
    page['text']=page['text']+' '+name+ending
    page['scene']+=f' Additional supporting character: {english}, present only in this scene. CAST_PILOT_{role.upper()}.'
    return engine.validate_plan(result)

def budget(order, *, revision_available=False):
    """Nominal distinct image tasks vs actual reserved attempts. Not a quote or quota guarantee."""
    pages=len(order['plan']['pages'])+1;strict=bool(order.get('strict_character'))
    tasks=pages+5+int(strict)
    with engine.db() as c:
        used={r['kind']:r['n'] for r in c.execute('SELECT kind,count(*) AS n FROM usage WHERE order_id=? GROUP BY kind',(order['id'],))}
    images=used.get('image',0);text=used.get('text',0)
    fixture=order['mode']=='DEMO_FIXTURE'
    return {'nominal_image_tasks':tasks,'character_revision_extra_tasks':2 if revision_available else 0,
            'additional_character_reference_tasks':0 if order.get('companion') else None,
            'image_attempts_reserved':images,'text_attempts_reserved':text,
            'image_attempt_cap':None if fixture else config.MAX_ORDER_IMAGES,
            'image_attempt_cap_remaining':None if fixture else max(0,config.MAX_ORDER_IMAGES-images),
            'provider_cost_usd':0 if fixture and images==text==0 else None,
            'commercial_price_verified':False,'additional_character_price_mnt':None,
            'draft_usage_separate':bool(order.get('draft_receipt')),
            'fixture_only':fixture,'quota_guaranteed':False}
