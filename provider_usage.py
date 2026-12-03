"""Read-only sanitized export of local provider attempts; no raw content or secrets."""
import argparse,hashlib,json,sqlite3,pathlib,datetime
import config

def collect(data):
    data=pathlib.Path(data);result={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'LOCAL_LEDGER_ONLY; compare with provider dashboard; mocks are not live evidence','attempts':{},'drafts':[],'images':[],'cloud_stop':False}
    def read(name):return sqlite3.connect((data/name).resolve().as_uri()+'?mode=ro',uri=True)
    if (data/'orders.sqlite3').exists():
        with read('orders.sqlite3') as c:
            result['attempts']=dict(c.execute('SELECT kind,count(*) FROM usage GROUP BY kind').fetchall());result['cloud_stop']=bool(c.execute('SELECT 1 FROM cloud_stop').fetchone())
            for (raw,) in c.execute('SELECT data FROM orders'):
                o=json.loads(raw)
                if o.get('image_receipts'):result['images'].append({'order_ref_sha256':hashlib.sha256(o['id'].encode()).hexdigest(),'receipts':o['image_receipts']})
    if (data/'studio.sqlite3').exists():
        with read('studio.sqlite3') as c:
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='live_drafts'").fetchone():
                for state,receipt in c.execute('SELECT state,receipt FROM live_drafts'):
                    result['drafts'].append({'state':state,'receipt':json.loads(receipt) if receipt else None})
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',default=str(config.DATA));p.add_argument('--output');a=p.parse_args();out=json.dumps(collect(a.data),ensure_ascii=False,indent=2)+'\n'
    if a.output:
        with open(a.output,'x',encoding='utf8') as f:f.write(out)
    else:print(out,end='')
