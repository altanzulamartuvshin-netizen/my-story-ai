import json
import unittest
from unittest.mock import Mock, patch
from urllib.parse import quote

import cloudflare_preflight as cf


ACCOUNT = '0a' * 16
TOKEN = 'synthetic/key+for=test'
SCHEMA = {
    'success': True,
    'result': {'input': {'type': 'object'}, 'output': {'type': 'object'}},
}


def response(status, body):
    return Mock(status_code=status, json=Mock(return_value=body))


class CloudflarePreflightTests(unittest.TestCase):
    def setUp(self):
        credentials = patch.multiple(cf.config, CF_ACCOUNT=ACCOUNT, CF_TOKEN=TOKEN)
        credentials.start()
        self.addCleanup(credentials.stop)
        self.session = Mock()

    def test_schema_is_followed_by_plan_and_account_usage_checks(self):
        self.session.request.side_effect = [
            response(200, SCHEMA),
            response(200, {'result': [{'rate_plan': {'public_name': 'R2 Paid'}}]}),
            response(200, {'data': {'viewer': {'accounts': [
                {'today': [{'sum': {'totalNeurons': 480.5}}]},
            ]}}}),
        ]
        report = cf.preflight(self.session)
        self.assertEqual(report['status'], 'READ_VERIFIED', report)
        self.assertTrue(report['model_schema_verified'])
        self.assertEqual(report['daily_free_remaining'], 9519.5)
        self.assertEqual(report['pilot_remaining_if_all_today_usage_counted'], 4519.5)
        self.assertEqual(report['provider_inference_requests'], 0)
        model, plans, usage = self.session.request.call_args_list
        self.assertEqual(model.args, ('GET', f'{cf.API}/accounts/{ACCOUNT}/ai/models/schema'))
        self.assertEqual(model.kwargs['params'], {'model': cf.config.CF_MODEL})
        self.assertEqual(plans.args, ('GET', f'{cf.API}/accounts/{ACCOUNT}/subscriptions'))
        self.assertEqual(usage.args, ('POST', f'{cf.API}/graphql'))
        self.assertEqual(usage.kwargs['json']['variables']['account'], ACCOUNT)

    def test_http_400_preserves_code_and_redacts_credentials(self):
        self.session.request.return_value = response(400, {
            'errors': [{'code': 7003, 'message': (
                f'Invalid model query for {ACCOUNT}: Bearer {TOKEN}; '
                f'proxy saw {quote(TOKEN, safe="")}; password="short secret"; '
                'Authorization: Basic encoded-value'
            )}],
        })
        report = cf.preflight(self.session)
        self.assertEqual(
            (report['status'], report['step'], report['reason'], report['http_status']),
            ('HOLD', 'model', 'CLOUDFLARE_HTTP_400', 400),
        )
        self.assertEqual(report['cloudflare_errors'][0]['code'], 7003)
        self.assertIn('Invalid model query', report['cloudflare_errors'][0]['message'])
        for secret in (ACCOUNT, TOKEN, quote(TOKEN, safe=''), 'short secret', 'encoded-value'):
            self.assertNotIn(secret, json.dumps(report))
        self.session.request.assert_called_once()

    def test_non_json_400_does_not_copy_response_body(self):
        self.session.request.return_value = Mock(
            status_code=400, json=Mock(side_effect=ValueError(TOKEN)),
        )
        report = cf.preflight(self.session)
        self.assertEqual(report['reason'], 'CLOUDFLARE_HTTP_400')
        self.assertFalse(report['response_json'])
        self.assertNotIn(TOKEN, json.dumps(report))

    def test_schema_missing_output_stops_preflight(self):
        self.session.request.return_value = response(200, {'result': {'input': {'type': 'object'}}})
        report = cf.preflight(self.session)
        self.assertEqual(report['reason'], 'MODEL_SCHEMA_UNVERIFIED')
        self.session.request.assert_called_once()

    def test_paid_workers_stops_before_usage(self):
        self.session.request.side_effect = [
            response(200, SCHEMA),
            response(200, {'result': [{'rate_plan': {'public_name': 'Workers Paid'}}]}),
        ]
        report = cf.preflight(self.session)
        self.assertEqual((report['status'], report['step'], report['reason']),
                         ('HOLD', 'subscriptions', 'WORKERS_FREE_UNVERIFIED'))
        self.assertEqual(self.session.request.call_count, 2)

    def test_graphql_errors_hold_even_when_http_passes(self):
        self.session.request.side_effect = [
            response(200, SCHEMA),
            response(200, {'result': []}),
            response(200, {'errors': [{'message': 'Analytics access denied'}]}),
        ]
        report = cf.preflight(self.session)
        self.assertEqual((report['status'], report['step']), ('HOLD', 'usage'))
        self.assertEqual(report['cloudflare_errors'], [{'message': 'Analytics access denied'}])
