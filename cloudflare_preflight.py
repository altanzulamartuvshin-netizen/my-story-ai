"""Read Cloudflare account metadata and today's usage without running a model."""
import argparse
import datetime
import json
import math
import re
from urllib.parse import quote, quote_plus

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


class PreflightError(ValueError):
    def __init__(self, reason, **details):
        super().__init__(reason)
        self.details = details


def _safe_errors(data, account, token):
    errors = data.get('errors') if isinstance(data, dict) else None
    if not isinstance(errors, list):
        return []

    def redact(message):
        message = re.sub(r'[\x00-\x1f\x7f]+', ' ', message)
        for secret in (account, token):
            for value in {secret, quote(secret, safe=''), quote_plus(secret)}:
                message = re.sub(re.escape(value), '[redacted]', message, flags=re.IGNORECASE)
        message = re.sub(r'(?i)\bbearer\s+[^\s,;]+', 'Bearer [redacted]', message)
        message = re.sub(r'''(?ix)
            \b(?:authorization|x-auth-key|x-auth-email|(?:api[-_\s]?)?token|
                 api[-_\s]?key|account[-_\s]?id|password|secret)
            ["']?\s*[:=]\s*(?:"[^"]*"|'[^']*'|(?:(?:Basic|Bearer)\s+)?[^\s,;]+)
            ''', '[redacted]', message)
        message = re.sub(r'(?i)https?://[^\s<>"\']+', '[redacted URL]', message)
        message = re.sub(r'\b[^\s@]+@[\w.-]+\.[a-zA-Z]{2,}\b', '[redacted email]', message)
        message = re.sub(r'[a-zA-Z0-9_+/=-]{24,}', '[redacted]', message)
        return ' '.join(message.split())[:240]

    safe = []
    for error in errors[:3]:
        if not isinstance(error, dict):
            continue
        entry = {}
        code = error.get('code')
        if type(code) is int and 0 <= code <= 999_999:
            entry['code'] = code
        elif isinstance(code, str) and re.fullmatch(r'[0-9]{1,6}', code):
            entry['code'] = int(code)
        if isinstance(error.get('message'), str):
            entry['message'] = redact(error['message'])
        if entry:
            safe.append(entry)
    return safe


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
        try:
            data = response.json()
        except ValueError:
            data = None
            response_json = False
        else:
            response_json = True
        if response.status_code != 200:
            details = {'http_status': response.status_code, 'response_json': response_json}
            errors = _safe_errors(data, account, token)
            if errors:
                details['cloudflare_errors'] = errors
            raise PreflightError(f'CLOUDFLARE_HTTP_{response.status_code}', **details)
        if not isinstance(data, dict) or data.get('errors') or data.get('success') is False:
            raise PreflightError('CLOUDFLARE_READ_REJECTED', http_status=response.status_code,
                                 cloudflare_errors=_safe_errors(data, account, token))
        return data

    step = 'model'
    try:
        schema = read('GET', f'/accounts/{account}/ai/models/schema',
                      params={'model': config.CF_MODEL})['result']
        if not isinstance(schema, dict) or not all(
            isinstance(schema.get(key), dict) and schema[key] for key in ('input', 'output')
        ):
            raise PreflightError('MODEL_SCHEMA_UNVERIFIED')
        report['model_schema_verified'] = True

        step = 'subscriptions'
        plans = read('GET', f'/accounts/{account}/subscriptions')['result']
        if not isinstance(plans, list):
            raise PreflightError('SUBSCRIPTIONS_UNVERIFIED')
        for subscription in plans:
            plan = subscription['rate_plan']
            labels = ' '.join(str(plan.get(key) or '') for key in ('id', 'public_name'))
            if not labels.strip() or 'worker' in labels.lower() and 'free' not in labels.lower():
                raise PreflightError('WORKERS_FREE_UNVERIFIED')
        report['workers_paid_subscription_seen'] = False

        step = 'usage'
        usage = read('POST', '/graphql', json={
            'query': QUERY, 'variables': {'account': account, 'day': now.date().isoformat()},
        })['data']['viewer']['accounts']
        if len(usage) != 1:
            raise PreflightError('ACCOUNT_USAGE_UNVERIFIED')
        rows = usage[0]['today']
        if not isinstance(rows, list) or len(rows) > 1:
            raise PreflightError('INVALID_USAGE')
        used = rows[0]['sum']['totalNeurons'] if rows else 0
        if type(used) not in (int, float) or not 0 <= used < 1e12 or not math.isfinite(used):
            raise PreflightError('INVALID_USAGE')
        return report | {'status': 'READ_VERIFIED', 'account_neurons_today': used,
                         'daily_free_remaining': max(0, DAILY_FREE - used),
                         'pilot_remaining_if_all_today_usage_counted': max(0, PILOT_CAP - used)}
    except PreflightError as error:
        return report | {'step': step, 'reason': str(error)} | error.details
    except requests.RequestException:
        return report | {'step': step, 'reason': 'CLOUDFLARE_TRANSPORT_ERROR'}
    except (ValueError, KeyError, TypeError, AttributeError):
        return report | {'step': step, 'reason': 'CLOUDFLARE_RESPONSE_UNVERIFIED'}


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
