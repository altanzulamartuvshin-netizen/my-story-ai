import unittest
import json
from urllib.parse import urlparse, parse_qs
import narrator_catalog as n
from reader_access import online_controls

class NarratorCatalog(unittest.TestCase):
    def setUp(self):
        self.order = {'state':'READY','mode':'DEMO_FIXTURE','synthetic_only':True,
                      'reference_kind':'description','personalization':{'fictional':True,'mode':'description','source_asset_ids':[]}}
        self.row = {'payment_state':'SANDBOX_PAID'}
    def test_six_unique_voices_fixed_model_no_call(self):
        self.assertEqual(len(n.VOICES),6)
        self.assertEqual(len({v[1] for v in n.VOICES}),6)
        for key, voice, _, _ in n.VOICES:
            r=n.audition_request(key)
            self.assertEqual(r['voice_id'],voice)
            self.assertEqual(r['method'],'POST')
            self.assertEqual(urlparse(r['url']).path, '/v1/text-to-speech/'+voice)
            self.assertEqual(parse_qs(urlparse(r['url']).query),{'output_format':['mp3_44100_128']})
            self.assertEqual(r['body'], {'text':'[warmly] '+n.AUDITION, 'model_id':'eleven_v4', 'language_code':'mn'})
            self.assertEqual(r['estimated_input_characters'],len('[warmly] '+n.AUDITION))
            self.assertFalse(r['generation_allowed'])
            self.assertFalse(r['commercial_rights_verified'])
        with self.assertRaises(ValueError):n.audition_request('not_allowed')
    def test_preview_selection_and_original_reader(self):
        raw=b'<html><main>book</main></html>'
        result=online_controls(raw,'a'*32,self.order,self.row).decode()
        self.assertEqual(result.count('<option value='),9)
        self.assertIn('Дуут ном · Eleven v4</h3>',result)
        self.assertNotIn('Eleven v4 Turbo',result)
        self.assertIn('value="F05" selected',result)
        self.assertIn('value="warm" selected',result)
        self.assertIn('<button disabled>Хуудас сонсох',result)
        self.assertIn('/asset/book',result)
        self.assertNotIn('https://',result)
        self.assertEqual(raw,b'<html><main>book</main></html>')
    def test_default_and_style_validation(self):
        self.assertEqual(n.audition_request(),n.audition_request('F05','warm'))
        self.assertTrue(n.audition_request('F05','sleep')['body']['text'].startswith('[softly] '))
        with self.assertRaises(ValueError):n.audition_request('F05','arbitrary')
    def test_complete_audio_only(self):
        good=[{'audio':'YWJj'},{'is_final_audio_for_turn':True},{'audio':'ZGVm'},{'is_final':True}]
        self.assertEqual(n.decode_frames(map(json.dumps,good)),b'abcdef')
        for bad in (good[:-1],[{'is_final':True}],[{'audio':'??'},{'is_final':True}],[{'error':'failure'}],good+[{'audio':'YWJj'}]):
            with self.assertRaises(ValueError):n.decode_frames(map(json.dumps,bad))
        with self.assertRaises(ValueError):n.decode_frames(map(json.dumps,good),max_bytes=5)
    def test_only_entitled_fictional_description_fixture(self):
        for fields in ({'mode':'FREE_CF_BOOK'},{'synthetic_only':False},{'state':'BOOK_REVIEW'},
                       {'reference_kind':'photo'},{'personalization':{'fictional':False,'mode':'description'}},
                       {'personalization':{'fictional':True,'mode':'description','source_asset_ids':['photo']}}):
            self.assertEqual(n.controls({**self.order,**fields},self.row),'')
        for state in ('UNPAID','REFUNDED','OPEN'):
            self.assertEqual(n.controls(self.order,{'payment_state':state}),'')

if __name__=='__main__':unittest.main()
