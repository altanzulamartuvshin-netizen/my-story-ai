"""Bounded benchmark: same fictional source and fixed Mongolian story for model comparison.
No real child, no paid fallback, no automatic visual acceptance.
"""
import argparse,base64,json,time
from pathlib import Path
from PIL import Image,ImageDraw
import config,engine,character_qa

def sheet(o,keys,name):
    target=engine.root(o)/name
    tiles=Image.new('RGB',(3*340,((len(keys)+2)//3)*365),'#f3eee4');d=ImageDraw.Draw(tiles)
    for i,k in enumerate(keys):
        p=engine.root(o)/'photo-1.png' if k=='source' else engine.asset(o,k)
        sha=engine.digest(p.read_bytes())
        with Image.open(p) as im:
            im=im.convert('RGB');im.thumbnail((320,320));x=i%3*340+10;y=i//3*365+8;tiles.paste(im,(x+(320-im.width)//2,y));d.text((x,y+325),k+' '+sha[:10],fill='#263b3a')
    tiles.save(target,'PNG');return target

def report(o,status,timing):
    rec={'status':status,'mode':o['mode'],'models':o['models'],'source_sha256':o.get('source_hashes'),'revision':o['revision'],'attempts':o['cost_attempts'],'state':o['state'],'release_class':o['release_class'],'elapsed_seconds':timing,'assets':o['assets'],'quality':o.get('quality'),'review_digest':o.get('review_digest'),'note':'Fixture and mock runs do not establish AI quality. No face recognition. Operator rating is not independent validation.'}
    p=engine.root(o)/'quality_evidence.json';engine.atomic(p,json.dumps(rec,ensure_ascii=False,indent=2).encode());return p

def main():
    a=argparse.ArgumentParser();a.add_argument('--mode',choices=config.MODES,default='DEMO_FIXTURE');a.add_argument('--synthetic-reference',type=Path);a.add_argument('--fixture-auto',action='store_true');args=a.parse_args()
    if args.fixture_auto and args.mode!='DEMO_FIXTURE':raise SystemExit('Automatic approval is demo-only.')
    if not config.ready(args.mode):raise SystemExit('BLOCKED: selected provider not configured; no request sent.')
    if args.mode!='DEMO_FIXTURE' and not args.synthetic_reference:raise SystemExit('Supply --synthetic-reference with a fictional child illustration; never a real child.')
    if args.mode!='DEMO_FIXTURE' and input('Confirm adult operator, fictional reference, provider terms and free-plan check. Type PILOT: ')!='PILOT':return
    engine.init();timing={}
    o=engine.new({'mode':args.mode,'nickname':'Ану','age':5,'theme':'Ид шидийн ой','theme_code':'forest','outfit':'Teal coat, yellow scarf, dark bob haircut','consent':True,'external_consent':True,'adult_operator':True,'synthetic_only':True});i,t=o['id'],o['token']
    try:
        if args.synthetic_reference and args.mode!='DEMO_FIXTURE':engine.upload(i,t,{'data':base64.b64encode(args.synthetic_reference.read_bytes()).decode(),'synthetic_confirmed':True})
        else:engine.upload(i,t,{'fixture':True})
        start=time.monotonic();engine.prepare(i,t,{'confirm_api_calls':True});timing['preview']=round(time.monotonic()-start,3);o=engine.load(i,t)
        print('Preview:',sheet(o,['source','master','angle','cover','page01'],'preview_review.png'),flush=True)
        checks={'source_match':True,'same_character':True,'safe':True,'story_sample':True}
        if not args.fixture_auto:
            for k in checks:checks[k]=input('Review '+k+' YES/NO: ')=='YES'
            if not all(checks.values()):print(report(o,'PREVIEW_NOT_APPROVED',timing));return
        engine.approve(i,t,{'revision':o['revision'],'approve':True,'preview_review':checks});start=time.monotonic();engine.build(i,t,{'build':True,'confirm_api_calls':True});timing['build']=round(time.monotonic()-start,3);o=engine.load(i,t)
        print('10-page PDF:',engine.asset(o,'book'));print('Visual review:',sheet(o,['source','master','angle']+character_qa.KEYS,'book_review.png'))
        if args.fixture_auto: print(report(o,'FIXTURE_QA_ONLY',timing));return
        pages={}
        for k in character_qa.KEYS:
            pages[k]={}
            for f in character_qa.WEIGHTS:
                while True:
                    score=input(k+' '+f+' (1-5): ').strip()
                    if score in ('1','2','3','4','5'):pages[k][f]=int(score);break
        review={'pages':pages,'language_ok':input('Mongolian language reviewed and correct YES/NO: ')=='YES','layout_ok':input('All rendered PDF pages reviewed and correct YES/NO: ')=='YES'}
        try:engine.finish(i,t,{'approve_book':True,'review_digest':o['review_digest'],'review':review});status='OPERATOR_REVIEW_PASS'
        except ValueError:status='OPERATOR_REVIEW_FAILED'
        print(report(engine.load(i,t),status,timing))
    except Exception:
        print(report(engine.load(i,t),'FAILED_OR_BLOCKED',timing));raise
if __name__=='__main__':main()
