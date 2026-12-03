"""Quarantine canonical research candidate; never promotes a raw file to verified knowledge."""
from contextlib import closing
import argparse,json,hashlib,shutil,sqlite3,zipfile
from pathlib import Path
MAX=128*1024*1024

def stage(source,dest):
    p=Path(source);dest=Path(dest)
    if p.suffix.lower() not in ('.json','.sqlite','.db','.pdf','.xlsx','.zip') or not p.is_file() or not 0<p.stat().st_size<=MAX:raise ValueError('Unsupported source or size')
    raw=p.read_bytes();h=hashlib.sha256(raw).hexdigest();root=dest/h;root.mkdir(parents=True,exist_ok=True);target=root/('candidate'+p.suffix.lower())
    if target.exists() and target.read_bytes()!=raw:raise ValueError('Conflict')
    info={}
    if p.suffix.lower()=='.json':
        data=json.loads(raw);info={'root_type':type(data).__name__,'top_level_keys':list(data)[:100] if isinstance(data,dict) else []}
    elif p.suffix.lower() in ('.sqlite','.db'):
        with closing(sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True)) as c:info={'tables':[r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")]}
    elif p.suffix.lower() in ('.xlsx','.zip'):
        with zipfile.ZipFile(p) as z:info={'entries':len(z.infolist()),'not_extracted':True}
    target.write_bytes(raw);receipt={'sha256':h,'bytes':len(raw),'original_name':p.name,'status':'PENDING_SOURCE_VERIFICATION','canonical_mapping':'PENDING_MAPPING','professional_review':'NOT_REVIEWED','info':info}
    (root/'RECEIPT.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2),encoding='utf8');return receipt
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('source');p.add_argument('--destination',default='data/research_quarantine');a=p.parse_args();print(json.dumps(stage(a.source,a.destination),ensure_ascii=False,indent=2))
