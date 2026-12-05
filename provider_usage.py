"""Read-only sanitized export of local provider attempts; no raw content or secrets."""
import argparse,hashlib,json,sqlite3,pathlib,datetime,math
from contextlib import closing
import requests
import config
from cloudflare_preflight import API, DAILY_FREE, PILOT_CAP, QUERY


def check_flux_quota(now, reserved_neurons, next_neurons):
    """Hold locally reserved quota while account analytics catch up."""
    try:
        response = requests.post(
            API + '/graphql',
            json={'query': QUERY, 'variables': {'account': config.CF_ACCOUNT, 'day': now.date().isoformat()}},
            headers={'Authorization': 'Bearer ' + config.CF_TOKEN},
            timeout=(10, 20),
            allow_redirects=False,
        )
        if response.status_code != 200:
            raise ValueError
        payload = response.json()
        accounts = payload['data']['viewer']['accounts']
        if payload.get('errors') or payload.get('success') is False or not isinstance(accounts, list) or len(accounts) != 1:
            raise ValueError
        rows = accounts[0]['today']
        if not isinstance(rows, list) or len(rows) > 1:
            raise ValueError
        used = rows[0]['sum']['totalNeurons'] if rows else 0
        if type(used) not in (int, float) or not 0 <= used < 1e12 or not math.isfinite(used):
            raise ValueError
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        raise ValueError('Cloudflare neuron quota unavailable; no image request sent') from None

    remaining = min(DAILY_FREE, PILOT_CAP) - used - reserved_neurons
    if remaining < next_neurons:
        raise ValueError('Cloudflare neuron quota insufficient; no image request sent')
    return {'checked_at': now.isoformat(), 'account_neurons_today': used,
            'daily_free_remaining': round(max(0, DAILY_FREE - used), 2),
            'pilot_remaining_after_local_margin': round(remaining, 2),
            'local_reservation_margin_neurons': reserved_neurons}

def collect(data):
    data=pathlib.Path(data);result={'observed_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'scope':'LOCAL_LEDGER_ONLY; compare with provider dashboard; mocks are not live evidence','attempts':{},'drafts':[],'images':[],'cloud_stop':False}
    def read(name):return sqlite3.connect((data/name).resolve().as_uri()+'?mode=ro',uri=True)
    if (data/'orders.sqlite3').exists():
        with closing(read('orders.sqlite3')) as c:
            result['attempts']=dict(c.execute('SELECT kind,count(*) FROM usage GROUP BY kind').fetchall());result['cloud_stop']=bool(c.execute('SELECT 1 FROM cloud_stop').fetchone())
            for (raw,) in c.execute('SELECT data FROM orders'):
                o=json.loads(raw)
                if o.get('image_receipts'):result['images'].append({'order_ref_sha256':hashlib.sha256(o['id'].encode()).hexdigest(),'receipts':o['image_receipts']})
    if (data/'studio.sqlite3').exists():
        with closing(read('studio.sqlite3')) as c:
            if c.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='live_drafts'").fetchone():
                for state,receipt in c.execute('SELECT state,receipt FROM live_drafts'):
                    result['drafts'].append({'state':state,'receipt':json.loads(receipt) if receipt else None})
    return result
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--data',default=str(config.DATA));p.add_argument('--output');a=p.parse_args();out=json.dumps(collect(a.data),ensure_ascii=False,indent=2)+'\n'
    if a.output:
        with open(a.output,'x',encoding='utf8') as f:f.write(out)
    else:print(out,end='')
