"""Cloudflare-hosted GPT-OSS draft generation; synthetic-only adult authoring.
No nickname, free-form personal data, or raw child photo leaves the application.
A single bounded call produces three alternatives with full storyboards.
No automatic retry after unknown outcome, no fallback. Output requires human review.
"""
import json, hashlib, re, time, secrets, copy
import config, engine, providers, knowledge, story_language, story_privacy
HERO='БААТАР'
INTERESTS={'art':'drawing','garden':'gardening','toys':'building blocks','animals':'animals','music':'music'}
SCHEMA={'type':'object','properties':{'ideas':{'type':'array','minItems':3,'maxItems':3,'items':{'type':'object','properties':{'summary':{'type':'string'},**providers.STORY_SCHEMA['properties']},'required':['summary','title','cover_scene','pages']}}},'required':['ideas']}

def digest(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
def schema_for(interior_pages):
    if type(interior_pages) is not int or interior_pages not in (9,12):raise ValueError('Unsupported draft page count')
    schema=copy.deepcopy(SCHEMA)
    pages=schema['properties']['ideas']['items']['properties']['pages']
    pages.update(minItems=interior_pages,maxItems=interior_pages)
    if interior_pages==12:
        item=pages['items']
        item['properties'].update(emotion={'type':'string'},location={'type':'string'},props={'type':'array','maxItems':10,'items':{'type':'string'}})
        item['required']+=['emotion','location','props']
    return schema

def validate(raw, *, interior_pages=9):
    schema_for(interior_pages)
    if not isinstance(raw,dict) or set(raw)!={'ideas'} or not isinstance(raw['ideas'],list) or len(raw['ideas'])!=3:raise ValueError('Three distinct complete ideas required')
    out=[]
    for row in raw['ideas']:
        if not isinstance(row,dict) or set(row)!={'summary','title','cover_scene','pages'}:raise ValueError('Invalid draft fields')
        plan=engine.validate_plan(row); summary=engine.safe_str(row['summary'],190)
        fields={'text','scene'}|({'emotion','location','props'} if interior_pages==12 else set())
        if len(plan['pages'])!=interior_pages or any(set(p)!=fields for p in row['pages']):raise ValueError('Unexpected draft page count or fields')
        texts=[plan['title'],summary]+[p['text'] for p in plan['pages']]
        fields_to_check = texts + [plan['cover_scene']] + [v for p in plan['pages'] for v in [p['scene'], p.get('emotion', ''), p.get('location', ''), *p.get('props', [])]]
        privacy_codes = sorted({code for value in fields_to_check for code in story_privacy.inspect(value)})
        if privacy_codes: raise story_language.EditorialHold(privacy_codes)
        if not all(re.search('[А-Яа-яЁёӨөҮү]',x) for x in texts):raise ValueError('Mongolian text required')
        if HERO not in plan['title'] or not any(HERO in x for x in texts[2:]):raise ValueError('Hero placeholder required')
        if any(HERO in x or not re.search('[A-Za-z]',x) for x in [plan['cover_scene']]+[p['scene'] for p in plan['pages']]):raise ValueError('Scene must be generic and English')
        if len({p['scene'] for p in plan['pages']})!=interior_pages or len({p['text'] for p in plan['pages']})!=interior_pages:raise ValueError('Repeated story pages')
        if interior_pages==12:
            details=[v for p in plan['pages'] for v in [p['emotion'],p['location'],*p['props']]]
            if any(HERO in v or not v.isascii() or not re.search('[A-Za-z]',v) for v in details):raise ValueError('Scene metadata must be generic English')
            story_language.require(plan)
        # Narrow defense in depth, NOT a complete semantic safety validator.
        if any(re.search(r'\b(зод|зодох|шийтгэ|шийтгэх|онош|эмчилнэ|залхуу|муу хүүхэд)\b',x,re.I) for x in texts):raise ValueError('Draft requires safety review; prohibited wording detected')
        out.append(plan|{'summary':summary})
    if len({x['title'] for x in out})!=3 or len({x['summary'] for x in out})!=3:raise ValueError('Duplicate ideas')
    return out

def generate(draft_id,age,topic_id,interest,post=None,receipt_hook=None,*,interior_pages=9):
    topic=knowledge.topic_for(age,topic_id)
    if interest not in INTERESTS:raise ValueError('Choose a predefined interest')
    if not config.ready('FREE_CF_BOOK'):raise ValueError('Cloudflare Free account and confirmed quota required')
    schema=schema_for(interior_pages)
    if interior_pages==12 and not config.extended_cloud_ready():raise ValueError('Extended cloud pilot not confirmed')
    # Age routing only, synthetic input; topic and interest are server-owned enums.
    payload={'model':config.CF_TEXT_MODEL,'messages':[{'role':'system','content':'Write original, child-safe Mongolian Cyrillic picture-book drafts for adult review. No diagnoses, shame, punishment, therapeutic guarantees or real personal details. Do not invent scientific claims or citations. Use БААТАР as literal hero placeholder. Each idea: title under 40 characters, summary under 140, 9 different narrative pages under 130 characters each and distinct English visual scenes under 250 characters, plus cover scene. One main action per page, no words in images. Return JSON only.'},{'role':'user','content':json.dumps({'age_band':'preschool 3-6','interest':INTERESTS[interest],'objective':topic['objective'],'story_rule':topic['story_rule'],'visual_rule':topic['visual_rule'],'evidence_claims':topic['claims'],'request':'Three distinct plots, each with complete 9-page storyboard.'},ensure_ascii=False)}],'max_tokens':7000 if interior_pages==9 else 9000,'temperature':0.4,'response_format':{'type':'json_schema','json_schema':schema}}
    if interior_pages==12:
        payload['messages'][0]['content']=payload['messages'][0]['content'].replace('9 different','12 different')+' For every page also provide English emotion, location and props (list of visible objects). Preserve outfit, recurring setting and object continuity. '+story_language.PROMPT
        data=json.loads(payload['messages'][1]['content']);data['request']='Three distinct plots, each with complete 12-page storyboard.'
        payload['messages'][1]['content']=json.dumps(data,ensure_ascii=False)
    shadow={'id':draft_id,'mode':'FREE_CF_BOOK','cost_attempts':{'text':0,'image':0}}
    receipt={'requested_model':config.CF_TEXT_MODEL,'request_sha256':digest(payload),'status':'RESERVED_UNKNOWN','actual_model':None,'usage':None,'interior_pages':interior_pages}
    # Persist safe request identity before transmission; never store credentials.
    if receipt_hook:receipt_hook(receipt)
    try:
        result=providers.call_remote(post or providers.requests.post,'https://api.cloudflare.com/client/v4/accounts/'+config.CF_ACCOUNT+'/ai/v1/chat/completions',{'Authorization':'Bearer '+config.CF_TOKEN,'Content-Type':'application/json'},'text',lambda k:engine.reserve(shadow,k),engine.stop_cloud,json=payload)
        choice=result['choices'][0]; receipt['actual_model']=result.get('model'); usage=result.get('usage',{});receipt['usage']={k:v for k,v in usage.items() if k in ('prompt_tokens','completion_tokens','total_tokens') and type(v) is int} if isinstance(usage,dict) else None
        if choice.get('finish_reason')!='stop':raise ValueError('Incomplete or blocked draft')
        if receipt['actual_model'] not in (config.CF_TEXT_MODEL,'gpt-oss-20b'):raise ValueError('Model identity missing or mismatched')
        ideas=validate(json.loads(choice['message']['content']),interior_pages=interior_pages);receipt.update(status='RESPONSE_VALIDATED',response_sha256=digest(ideas));return ideas,receipt
    except providers.ProviderStop:
        receipt['status']='STOPPED_OR_UNKNOWN'
        if receipt_hook:receipt_hook(receipt)
        raise
    except story_language.EditorialHold as e:
        receipt.update(status='EDITORIAL_HOLD',quality_codes=e.codes)
        if receipt_hook:receipt_hook(receipt)
        engine.stop_cloud('text','editorial_hold_no_automatic_retry')
        raise providers.ProviderStop('Story editorial hold; no automatic retry or fallback.') from None
    except (KeyError,IndexError,TypeError,ValueError,AttributeError) as e:
        receipt['status']='REJECTED_OR_NOT_SENT'
        if receipt_hook:receipt_hook(receipt)
        if shadow['cost_attempts']['text']:engine.stop_cloud('text','invalid_or_unverified_story_response')
        raise providers.ProviderStop('Story request stopped; no automatic retry or fallback.') from None

def localize(plan,nickname):
    result={'title':plan['title'].replace(HERO,nickname),'cover_scene':plan['cover_scene'],'pages':[{**p,'text':p['text'].replace(HERO,nickname)} for p in plan['pages']]}
    return engine.validate_plan(result)
