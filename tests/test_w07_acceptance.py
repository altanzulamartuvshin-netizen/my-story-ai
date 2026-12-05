"""W07 guard/receipt tests only. No human labels, import rerun or model inference."""
from pathlib import Path
from types import SimpleNamespace
import json,sqlite3,tempfile,unittest
from unittest.mock import patch,Mock
import acceptance_runtime as runtime
import real_book_acceptance as acceptance
import product_quality as quality


class RuntimeGuard(unittest.TestCase):
    def test_only_login_and_review_writes_allowed(self):
        for path in ('/api/login','/api/logout','/api/admin/quality/review','/api/admin/quality/draft','/api/admin/quality/plan'):
            with self.subTest(path=path):self.assertTrue(runtime.allowed_post(path))
        for path in ('/api/orders','/api/signup','/api/admin/quality/import','/api/orders/abc/action','/api/admin/price','/api/admin/quality/review/extra'):
            with self.subTest(path=path):self.assertFalse(runtime.allowed_post(path))

    def test_blocked_post_never_reaches_existing_studio_and_cookie_isolation(self):
        class Base:
            def route(self):return 'existing route'
            def respond(self,*args):return args
        cls=runtime.handler_class(SimpleNamespace(Handler=Base),None);handler=object.__new__(cls)
        handler.command='POST';handler.path='/api/orders/abc/action';handler.guard=Mock()
        with self.assertRaises(PermissionError):handler.route()
        handler.path='/api/admin/quality/review';self.assertEqual(handler.route(),'existing route')
        handler.headers={'Cookie':'story_session=other_service; w07_review_session=local_review'}
        self.assertEqual(handler.token(),'local_review')
        args=handler.respond(200,b'{}',cookie='story_session=local; HttpOnly; SameSite=Strict')
        self.assertTrue(args[3].startswith('w07_review_session='));self.assertNotIn('story_session=',args[3])

    def test_existing_admin_is_preserved_without_credentials_reset(self):
        studio=SimpleNamespace(create_user=Mock())
        with patch.object(runtime,'inventory',return_value={'admin_count':1}):
            self.assertEqual(runtime.bootstrap_operator(studio,Path('unused'),8776),'EXISTING_ADMIN_PRESERVED')
        studio.create_user.assert_not_called()


class Acceptance(unittest.TestCase):
    def test_read_only_connection_cannot_change_database_and_closes(self):
        with tempfile.TemporaryDirectory() as folder:
            path=Path(folder)/'studio.sqlite3';c=sqlite3.connect(path);c.execute('CREATE TABLE sentinel(value)');c.commit();c.close()
            before=path.read_bytes()
            with acceptance.connect(folder) as handle:
                with self.assertRaises(sqlite3.OperationalError):handle.execute('INSERT INTO sentinel VALUES (1)')
            with self.assertRaises(sqlite3.ProgrammingError):handle.execute('SELECT 1')
            self.assertEqual(path.read_bytes(),before)

    def test_unreviewed_pages_never_gain_human_labels_or_bound_drafts(self):
        pages=[{'page_id':key,'review_status':'PENDING'} for key in acceptance.TARGETS]
        connection=Mock();draft=Mock()
        with patch.object(quality,'view',return_value={'pages':pages}),patch.object(quality,'source',return_value={}),patch.object(quality,'draft',draft):
            value=acceptance.update_reviewed_drafts(connection,1)
        self.assertEqual(value['updated'],[]);self.assertEqual(len(value['pending']),8)
        self.assertEqual(value['new_human_labels_created'],0);draft.assert_not_called();connection.execute.assert_not_called()

    def test_continuity_keeps_mother_shape_identity_unknown_and_expected_states(self):
        data=quality.source();value=acceptance.continuity(data,'page10')
        self.assertEqual(value['mother']['appearance_lock'],'UNKNOWN')
        self.assertEqual(value['mother']['required_pages'],['page07','page08','page12'])
        states={r['page_id']:r['state'] for r in value['paper_bird']['state_sequence']}
        self.assertEqual(states['page07'],'torn');self.assertEqual(states['page08'],'repaired');self.assertEqual(states['page09'],'blue_wings')
        self.assertEqual(value['paper_bird']['canonical_folded_shape'],'UNKNOWN');self.assertFalse(value['generation_authorized'])

    def test_post_review_update_requires_existing_actor_and_current_digest_without_creating_labels(self):
        pages=[{'page_id':key,'review_status':'PENDING'} for key in acceptance.TARGETS]
        pages[5]={'page_id':'page10','review_status':'REVIEWED','review_digest':'synthetic-unit-digest'}
        connection=Mock();connection.execute.side_effect=[Mock(fetchone=lambda:{'actor':'synthetic-admin'}),
            Mock(fetchone=lambda:{'id':'synthetic-admin'}),Mock()]
        draft=Mock(return_value={'status':'DRAFT','generation_authorized':False,'reservation_authorized':False})
        with patch.object(quality,'view',return_value={'pages':pages}),patch.object(quality,'draft',draft):
            result=acceptance.update_reviewed_drafts(connection,1)
        self.assertEqual(result['updated'],['page10']);self.assertEqual(len(result['pending']),7)
        self.assertEqual(result['new_human_labels_created'],0)
        self.assertEqual(draft.call_args.args[2]['review_digest'],'synthetic-unit-digest')
        self.assertFalse(any('quality_page_reviews SET' in str(call) or 'INSERT INTO quality_page_reviews' in str(call) for call in connection.execute.call_args_list))

    def test_missing_original_order_is_blocked_not_verified_by_historical_quota(self):
        with tempfile.TemporaryDirectory() as folder:
            value=acceptance.reconcile_local([folder])
        self.assertEqual(value['status'],'BLOCKED');self.assertFalse(value['original_usage_ledger_reconciled'])
        self.assertEqual(value['historical_image_usage'],20);self.assertFalse(value['quota_reset_or_increase'])

    def test_canonical_sqlite_storage_is_inspected_read_only_without_exposing_tokens(self):
        with tempfile.TemporaryDirectory() as folder:
            db=Path(folder)/'orders.sqlite3';c=sqlite3.connect(db)
            c.executescript('CREATE TABLE orders(id,data); CREATE TABLE usage(order_id,kind);')
            data=quality.source();order={'id':'synthetic-unit-order','assets':data['manifest']['images'],'approval':{},'private_token':'DO_NOT_EXPORT'}
            c.execute('INSERT INTO orders VALUES (?,?)',(order['id'],json.dumps(order)))
            c.executemany('INSERT INTO usage VALUES (?,?)',[(order['id'],'image')]*20);c.commit();c.close();before=db.read_bytes()
            value=acceptance.reconcile_local([folder]);self.assertEqual(db.read_bytes(),before)
        self.assertEqual(value['status'],'MANUAL_RECONCILIATION_REQUIRED')
        self.assertEqual(value['matching_original_orders'][0]['ledger_image_attempts'],20)
        self.assertNotIn('DO_NOT_EXPORT',json.dumps(value));self.assertFalse(value['original_approval_reconciled'])
