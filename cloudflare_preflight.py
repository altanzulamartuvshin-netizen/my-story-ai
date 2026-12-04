"""Read Cloudflare account metadata and today's usage without running a model."""
import argparse
import datetime
import json
import math
import re

import requests

import config


API = 'https://api.cloudflare.com/client/v4'
DAILY_FREE = 10_000
PILOT_CAP = 5_000
QUERY = '''
query PilotUsage($account: string!, $day: Date!) {
  viewer {
    accounts(filter: {accountTag: $account}) {
      today: aiInferenceAdaptiveGroups(limit: 1, filter: {date: $day}) {
        count
        sum { totalNeurons }
      }
    }
  }
}
'''


def preflight(session=None):
    account = config.CF_ACCOUNT
    token = config.CF_TOKEN
    now = datetime.datetime.now(datetime.timezone.utc)
    report = {
        'checked_at': now.isoformat(), 'status': 'HOLD',
        'account_configured': bool(account), 'token_configured': bool(token),
        'model': config.CF_MODEL, 'provider_inference_requests': 0,
    }
    if not re.fullmatch(r'[a-fA-F0-9]{32}', account) or not token:
        return report | {'reason': 'CLOUDFLARE_CREDENTIALS_UNAVAILABLE'}

    send = (session or requests).request

    def read(method, path, **params):
        response = send(method, API + path, headers={'Authorization': 'Bearer ' + token},
                        timeout=(10, 30), allow_redirects=False, **params)
        if response.status_code != 200:
            raise ValueError(f'CLOUDFLARE_HTTP_{response.status_code}')
        data = response.json()
        if not isinstance(data, dict) or data.get('errors') or data.get('success') is False:
            raise ValueError('CLOUDFLARE_READ_REJECTED')
        return data

    step = 'model'
    try:
        models = read('GET', f'/accounts/{account}/ai/models/search',
                      params={'search': config.CF_MODEL.split('/')[-1]})['result']
        if not any(model['name'] == config.CF_MODEL for model in models):
            raise ValueError('MODEL_NOT_LISTED')
        report['model_listed'] = True

        step = 'subscriptions'
        plans = read('GET', f'/accounts/{account}/subscriptions')['result']
        if not isinstance(plans, list):
            raise ValueError('SUBSCRIPTIONS_UNVERIFIED')
        for subscription in plans:
            plan = subscription['rate_plan']
            labels = ' '.join(str(plan.get(key) or '') for key in ('id', 'public_name'))
            if not labels.strip() or 'worker' in labels.lower() and 'free' not in labels.lower():
                raise ValueError('WORKERS_FREE_UNVERIFIED')
        report['workers_paid_subscription_seen'] = False

        step = 'usage'
        usage = read('POST', '/graphql', json={
            'query': QUERY, 'variables': {'account': account, 'day': now.date().isoformat()},
        })['data']['viewer']['accounts']
        if len(usage) != 1:
            raise ValueError('ACCOUNT_USAGE_UNVERIFIED')
        rows = usage[0]['today']
        if not isinstance(rows, list) or len(rows) > 1:
            raise ValueError('INVALID_USAGE')
        used = rows[0]['sum']['totalNeurons'] if rows else 0
        if type(used) not in (int, float) or not 0 <= used < 1e12 or not math.isfinite(used):
            raise ValueError('INVALID_USAGE')
        return report | {'status': 'READ_VERIFIED', 'account_neurons_today': used,
                         'daily_free_remaining': max(0, DAILY_FREE - used),
                         'pilot_remaining_if_all_today_usage_counted': max(0, PILOT_CAP - used)}
    except requests.RequestException:
        return report | {'step': step, 'reason': 'CLOUDFLARE_TRANSPORT_ERROR'}
    except (ValueError, KeyError, TypeError, AttributeError) as error:
        # The SDK may attach request information to exceptions. Emit only the
        # fixed reason or HTTP status raised by this module.
        reason = str(error)
        if not re.fullmatch(r'[A-Z][A-Z0-9_]{2,80}', reason):
            reason = 'CLOUDFLARE_RESPONSE_UNVERIFIED'
        return report | {'step': step, 'reason': reason}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--minimum-pilot-neurons', type=int, default=0)
    args = parser.parse_args()
    result = preflight()
    if (result['status'] == 'READ_VERIFIED' and
            result['pilot_remaining_if_all_today_usage_counted'] < args.minimum_pilot_neurons):
        result.update(status='HOLD', reason='INSUFFICIENT_PILOT_NEURONS')
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['status'] == 'READ_VERIFIED' else 2)
