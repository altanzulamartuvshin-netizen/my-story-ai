"""Read-only staged evidence retrieval. No personal data, provider calls or promotion."""
import json
from pathlib import Path
from urllib.parse import urlsplit

PATH=Path(__file__).resolve().parent/'research/evidence_exec09/evidence.json'

def _need(ok, message):
    if not ok:
        raise ValueError(message)

def _index(rows,key):
    result={r[key]:r for r in rows}
    _need(len(result)==len(rows),'Duplicate evidence ID')
    return result

def _months(age):
    _need(type(age) is int and 0<=age<=131,'Age months must be integer 0–131')
    return age

def _span(a,b):
    _months(a);_months(b);_need(a<=b,'Reversed age span')

def load(path=PATH):
    pack=json.loads(Path(path).read_text(encoding='utf8'))
    _need(pack['status']=='STAGED_NOT_PROMOTED' and pack['active_seed_changed'] is False and pack['clinical_review']=='NOT_REVIEWED' and pack['commercial_readiness']=='NO_GO','Staged evidence cannot enable production')
    ss=_index(pack['sources'],'source_id');cc=_index(pack['claims'],'claim_id');cards=_index(pack['cards'],'card_id');_index(pack['age_bands'],'id');_index(pack['design_rules'],'rule_id')
    for s in ss.values():
        url=urlsplit(s['url']);_need(url.scheme=='https' and bool(url.hostname) and not url.username and not url.password,'Invalid source URL')
        _need(s['source_content_status']=='CONTENT_CHECKED' and s['professional_review']=='NOT_REVIEWED','Unreviewed source status must remain explicit')
    for c in cc.values():
        _need(c['source_id'] in ss and c['content_check']=='SOURCE_CONTENT_CHECKED' and c['human_review']=='NOT_REVIEWED','Unresolved or unreviewed claim')
        _need(bool(c['source_summary_mn'].strip() and c['limitations'].strip()),'Missing evidence limitation')
        if c['age_scope_months'] is not None: _span(*c['age_scope_months'])
    for t in cards.values():
        _span(t['min_months'],t['max_months'])
        _need(t['promotion_allowed'] is False and t['professional_review']=='NOT_REVIEWED' and t['commercial_status']=='NO_GO' and t['application_status']=='EDITORIAL_APPLICATION_NOT_TESTED','No auto promotion or human-review claim')
        _need(t['claim_ids'] and len(set(t['claim_ids']))==len(t['claim_ids']),'Missing or repeated evidence claim')
        for k in t['claim_ids']:
            _need(k in cc,'Unknown claim'); c=cc[k]
            _need(c['age_scope_months'] is not None and c['age_scope_months'][0]<=t['min_months']<=t['max_months']<=c['age_scope_months'][1] and c['reading_stage'] is None,'Evidence age/scope mismatch')
        _need(t['story_application'] and t['caregiver_prompt'] and t['visual_application'],'Missing editorial application')
        if t['min_months']<24:_need(t['reading_mode']=='CAREGIVER_PRINT_OR_REAL_WORLD','Infant/toddler screen-first route forbidden')
    months=[]
    for b in pack['age_bands']:
        _span(b['min_months'],b['max_months']);months+=list(range(b['min_months'],b['max_months']+1))
    _need(sorted(months)==list(range(132)),'Age routing gap or overlap')
    for r in pack['design_rules']:
        _span(r['min_months'],r['max_months']);_need(r['claim_id'] in cc,'Unknown visual claim')
        c=cc[r['claim_id']];_need(r['status']=='EDITORIAL_APPLICATION_NOT_TESTED' and r['reading_stage']==c['reading_stage'],'Visual evidence stage mismatch')
        if c['age_scope_months']:_need(c['age_scope_months'][0]<=r['min_months']<=r['max_months']<=c['age_scope_months'][1],'Visual evidence age mismatch')
    for k in pack['general_context_claim_ids']:_need(k in cc,'Unknown general claim')
    return pack

def coverage(pack=None):
    p=load() if pack is None else pack
    rows=[]
    for b in p['age_bands']:
        ids=[t['card_id'] for t in p['cards'] if t['min_months']<=b['min_months'] and t['max_months']>=b['max_months']]
        rows.append(b|{'staged_card_count':len(ids),'staged_card_ids':ids,'commercially_approved_count':0,'status':'STAGED_EDITORIAL_COVERAGE' if ids else 'EVIDENCE_GAP'})
    return {'version':p['version'],'source_count':len(p['sources']),'claim_count':len(p['claims']),'staged_card_count':len(p['cards']),'covered_routing_bands':sum(x['staged_card_count']>0 for x in rows),'total_routing_bands':len(rows),'commercially_approved_count':0,'promotion_allowed':False,'bands':rows}

def query(age_months,reading_stage=None,card_id=None):
    age=_months(age_months);_need(reading_stage in (None,'GRADE_1_OR_2'),'Unsupported reading stage')
    p=load(); ss=_index(p['sources'],'source_id'); cc=_index(p['claims'],'claim_id')
    eligible=[t for t in p['cards'] if t['min_months']<=age<=t['max_months'] and (card_id is None or t['card_id']==card_id)]
    rules=[r for r in p['design_rules'] if r['min_months']<=age<=r['max_months'] and (r['reading_stage'] is None or r['reading_stage']==reading_stage)]
    claimids=set(p['general_context_claim_ids'])|{c for t in eligible for c in t['claim_ids']}|{r['claim_id'] for r in rules}
    sids={cc[c]['source_id'] for c in claimids}
    return {'version':p['version'],'age_months':age,'status':'STAGED_NOT_PROMOTED' if eligible else 'INSUFFICIENT_EVIDENCE','professional_review':'NOT_REVIEWED','commercial_readiness':'NO_GO','promotion_allowed':False,'cards':eligible,'claims':[c for c in p['claims'] if c['claim_id'] in claimids],'sources':[s for s in p['sources'] if s['source_id'] in sids],'design_rules':rules,'general_context_claim_ids':p['general_context_claim_ids'],'limitations':p['limitations']}

def review_response(age_months=None,reading_stage=None):
    p=load()
    return coverage(p) if age_months is None else query(age_months,reading_stage)

if __name__=='__main__':
    import argparse
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('--age-months',type=int);a.add_argument('--reading-stage',choices=['GRADE_1_OR_2']);args=a.parse_args()
    print(json.dumps(review_response(args.age_months,args.reading_stage),ensure_ascii=False,indent=2))
