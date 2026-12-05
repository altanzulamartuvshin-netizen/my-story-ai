"""Read-only W12 app readiness report. This CLI cannot generate or reserve."""
import argparse
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import config
import page10_trial as trial
import provider_usage
import providers


def collect(probe_app=False):
    report={'checked_at_utc':datetime.now(timezone.utc).isoformat(),'mode':'READ_ONLY_NO_EXECUTION',
        'authoritative_data_path_matches':config.DATA.resolve()==trial.AUTHORITATIVE_DATA.resolve(),
        'app_credential_presence':{'account':bool(config.CF_ACCOUNT),'token':bool(config.CF_TOKEN)},
        'app_account_matches_connected_owner':bool(config.CF_ACCOUNT) and trial.sha(config.CF_ACCOUNT.encode())==trial.ACCOUNT_REF,
        'ai_enabled':config.LIVE,'free_plan_attested':config.FREE_CONFIRMED,
        'configured_process_global_image_limit':config.IMAGE_LIMIT,'ordinary_per_order_limit':config.MAX_ORDER_IMAGES,
        'note':'Local process settings are not the unavailable remote runtime environment.',
        'app_token_verified':False,'fresh_app_quota':None,'global_headroom':None,'blockers':[],
        'new_image_requests':0,'reservations':0,'quota_mutations':0,'credentials_exported':False}
    if not report['authoritative_data_path_matches']:report['blockers'].append('ORIGINAL_AUTHORITATIVE_RUNTIME_UNAVAILABLE_HERE')
    if not all(report['app_credential_presence'].values()):report['blockers'].append('APP_ACCOUNT_TOKEN_UNAVAILABLE')
    elif not report['app_account_matches_connected_owner']:report['blockers'].append('APP_ACCOUNT_DIFFERS_FROM_AUTHORIZED_OWNER_ACCOUNT')
    if not config.LIVE or not config.FREE_CONFIRMED:report['blockers'].append('LOCAL_REVIEW_OFFLINE_CONFIGURATION_NOT_EXECUTION_RUNTIME')
    if trial.MANIFEST_FILE.exists():
        packet=json.loads(trial.MANIFEST_FILE.read_bytes());report['request_sha256']=packet['request_sha256']
        if packet['request']['operator_reference_approval'].get('status')!='APPROVED_FOR_W12_TRIAL':report['blockers'].append('OPERATOR_EXACT_REFERENCE_APPROVAL_PENDING')
    else:report['blockers'].append('FINAL_INPUT_NOT_PREPARED')
    db=config.DATA/'orders.sqlite3'
    if not db.is_file():report['blockers'].append('ORIGINAL_DATABASE_UNAVAILABLE_IN_THIS_PROCESS')
    if report['authoritative_data_path_matches'] and db.is_file():
        with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro',uri=True)) as c:
            total=c.execute("SELECT count(*) FROM usage WHERE kind='image'").fetchone()[0]
            report['global_headroom']=max(0,config.IMAGE_LIMIT-total)
            matches=[json.loads(raw) for identity,raw in c.execute('SELECT id,data FROM orders') if trial.sha(identity.encode())==trial.authorization()['original_order_ref_sha256']]
            if len(matches)!=1:report['blockers'].append('ORIGINAL_ORDER_NOT_UNIQUE_IN_AUTHORITATIVE_RUNTIME')
            elif trial.MANIFEST_FILE.exists():
                try:trial.validate(matches[0],packet)
                except (ValueError,OSError,KeyError):report['blockers'].append('INPUT_OR_SOURCE_GUARD_NOT_READY')
            if total>=config.IMAGE_LIMIT:report['blockers'].append('GLOBAL_HEADROOM_UNAVAILABLE_NO_CAP_INCREASE_ALLOWED')
            if probe_app and not report['blockers']:
                try:
                    trial._credential_preflight();report['app_token_verified']=True
                    midnight=datetime.now(timezone.utc).replace(hour=0,minute=0,second=0,microsecond=0).timestamp()
                    today=c.execute("SELECT count(*) FROM usage WHERE kind='image' AND created>=?",(midnight,)).fetchone()[0]
                    report['fresh_app_quota']=provider_usage.check_flux_quota(datetime.now(timezone.utc),round(today*providers.flux_image_neurons(4),2),providers.flux_image_neurons(4))
                except (ValueError,OSError):report['blockers'].append('APP_CREDENTIAL_OR_FREE_QUOTA_PRECHECK_FAILED')
    report['status']=('APP_PREFLIGHT_PASS_ADMIN_ACTION_RECHECKS_AT_RESERVATION' if probe_app else 'OFFLINE_INPUT_READY_APP_PREFLIGHT_NOT_RUN') if not report['blockers'] else 'BLOCKED_NO_IMAGE_REQUEST'
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--probe-app',action='store_true');p.add_argument('--output',type=Path)
    a=p.parse_args();value=collect(a.probe_app);raw=json.dumps(value,ensure_ascii=False,indent=2)+'\n'
    if a.output:a.output.write_text(raw,encoding='utf-8')
    print(raw,end='')
