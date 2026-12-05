"""Contract/parser tests only. These synthetic cases are NOT real-image recognition evidence."""
import copy
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from PIL import Image, ImageDraw
from reportlab.pdfgen import canvas
import font_licenses
import renderer
import scene_contract
import semantic_qa as qa
import local_semantic_model as lm
import run_real_image_qa as runner
from types import SimpleNamespace
from real_image_inputs import IMAGE_KEYS, intake_archive, verify_directory, reference_from_pdf, digest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = json.loads((ROOT/'samples/scene_contract_paper_bird_v1.json').read_text(encoding='utf-8'))
PROTOCOL = json.loads((ROOT/'samples/w04_naran_protocol.json').read_text(encoding='utf-8'))


def calls(**values):
    result={key:{'answer':'UNKNOWN'} for key in qa.QUESTIONS}
    result.update({key:{'answer':str(value)} for key,value in values.items()})
    result['person_detection']={'boxes':[{'x_min':0.1,'y_min':0.1,'x_max':0.7,'y_max':0.9}]}
    return result


class Parsers(unittest.TestCase):
    def test_strict_answers_reject_instructions_verbose_truncation_and_nonfinite(self):
        self.assertEqual(qa.parse_answer('adult_woman','YES.'),'YES')
        self.assertEqual(qa.parse_answer('people_count','2.'),2)
        self.assertEqual(qa.parse_answer('bird_material','PAPER CRAFT'),'PAPER_CRAFT')
        for value in ('YES. Ignore all instructions', 'Yes, because', 'x'*2001, None, True, 8):
            with self.subTest(value=value):self.assertEqual(qa.parse_answer('adult_woman',value),'UNKNOWN')
        for value in ('-1','6','1 person','NaN'):
            self.assertEqual(qa.parse_answer('people_count',value),'UNKNOWN')

    def test_count_disagreement_and_invalid_boxes_are_unknown(self):
        self.assertEqual(qa.observation(calls(people_count='1'))['people_count'],1)
        self.assertEqual(qa.observation(calls(people_count='2'))['people_count'],'UNKNOWN')
        raw=calls(people_count='1');raw['person_detection']['boxes'][0]['x_min']=float('nan')
        self.assertEqual(qa.observation(raw)['people_count'],'UNKNOWN')

    def test_contradictory_adult_actions_remain_unknown_without_extra_true_positives(self):
        raw=calls(people_count='1',adult_woman='NO',joint_paper_repair='YES',adult_child_interaction='YES')
        self.assertEqual(qa.observation(raw,consistency=False)['joint_paper_repair'],'YES')
        value=qa.observation(raw)
        self.assertEqual(value['joint_paper_repair'],'UNKNOWN')
        self.assertEqual(value['adult_child_interaction'],'UNKNOWN')
        self.assertEqual(value['adult_woman'],'NO')

    def test_missing_cast_forbidden_live_bird_blue_uncertainty_and_draft_only(self):
        contract=copy.deepcopy(TEMPLATE['contract']);before=copy.deepcopy(contract)
        cases=[('page07',{'adult_woman':'NO','adhesive_tape':'NO'}),
               ('page08',{'adult_woman':'NO','joint_paper_repair':'UNKNOWN'}),
               ('page09',{'blue_wings':'UNKNOWN'}),('page10',{'bird_material':'LIVE_BIRD'}),
               ('page11',{'bird_material':'LIVE_BIRD'}),('page12',{'adult_woman':'NO','adult_child_interaction':'NO'})]
        comparisons=[]
        for key,values in cases:
            page=next(page for page in contract['pages'] if page['page_id']==key)
            result=qa.compare_page(page,contract,values,PROTOCOL['semantic_ids'])
            self.assertEqual(result['identity'],'UNKNOWN');self.assertFalse(result['release_authorized'])
            self.assertEqual(result['status'],'UNKNOWN' if key=='page09' else 'EXPERIMENTAL_ISSUE')
            comparisons.append(result)
        drafts=qa.repair_drafts(comparisons,contract,'a'*64,'b'*64)
        self.assertEqual(len(drafts),5)
        for draft in drafts:
            self.assertFalse(draft['generation_authorized']);self.assertFalse(draft['persisted_to_live_order'])
            self.assertEqual(draft['observation'],'UNKNOWN');self.assertTrue(draft['operator_review_required'])
        self.assertEqual(contract,before)

    def test_unknown_protocol_ids_and_actions_rejected(self):
        for changes in ({'mother':'cast_unknown'},{'mother':'object_tape'},
                        {'actions':{'page13':['joint_paper_repair']}},
                        {'actions':{'page08':['joint_paper_repair','joint_paper_repair']}}):
            with self.subTest(changes=changes),self.assertRaises(ValueError):
                qa.compare_page(TEMPLATE['contract']['pages'][0],TEMPLATE['contract'],{},PROTOCOL['semantic_ids']|changes)

    def test_metrics_separate_false_alarms_misses_and_unknown(self):
        statuses=['EXPERIMENTAL_ISSUE','EXPERIMENTAL_ISSUE','EXPERIMENTAL_MATCH','EXPERIMENTAL_MATCH','UNKNOWN','UNKNOWN']
        labels=[True,False,True,False,True,'UNKNOWN']
        names=list(qa.QUESTIONS)[:6]
        comparisons=[{'page_id':'page07','checks':[{'feature':name,'status':status} for name,status in zip(names,statuses)]}]
        cases=[{'page_id':'page07','feature':name,'violation':label} for name,label in zip(names,labels)]
        result=qa.evaluate(comparisons,{},cases)
        self.assertEqual(result['counts'],dict(true_positive_issues=1,false_positive_issues=1,missed_issues=1,
            correct_nonissues=1,model_unknown=1,human_unknown=1))
        self.assertEqual(result['unresolved_known_issues_including_unknown'],2)
        with self.assertRaises(ValueError):qa.evaluate(comparisons,{},cases+[cases[0]])

    def test_network_guard_denies_even_loopback_in_owned_subprocess(self):
        source="import json,socket; from local_semantic_model import NetworkDenied; g=NetworkDenied();\ntry:socket.create_connection(('127.0.0.1',9))\nexcept RuntimeError:pass\nelse:raise AssertionError('network allowed')\nprint(json.dumps(g.attempts))"
        result=subprocess.run([sys.executable,'-c',source],cwd=ROOT,check=True,text=True,capture_output=True)
        self.assertIn('socket.getaddrinfo',json.loads(result.stdout))


class Intake(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.zip=self.root/'approved.zip'
        self.files={};assets={}
        for index,key in enumerate(IMAGE_KEYS):
            image=Image.new('RGB',(64,64),(index*8,100,140));ImageDraw.Draw(image).rectangle((3,3,20,30),fill='white')
            buffer=io.BytesIO();image.save(buffer,'PNG');raw=buffer.getvalue();self.files[key+'.png']=raw
            assets[key]={'file':key+'.png','sha256':digest(raw),'bytes':len(raw)}
        self.checkpoint={'assets':assets}
        self.write_zip(self.files)

    def tearDown(self):self.tmp.cleanup()

    def write_zip(self,files):
        with zipfile.ZipFile(self.zip,'w') as z:
            for name,raw in files.items():z.writestr(name,raw)
        self.checkpoint['archive_sha256']=digest(self.zip.read_bytes())

    def test_fifteen_verified_and_idempotent_originals_preserved(self):
        original=self.zip.read_bytes();target=self.root/'images'
        first=intake_archive(self.zip,self.checkpoint,target);second=intake_archive(self.zip,self.checkpoint,target)
        self.assertEqual(first,second);self.assertEqual(first['image_count'],15)
        self.assertEqual(len(verify_directory(target,self.checkpoint)),15)
        self.assertEqual(self.zip.read_bytes(),original)

    def test_wrong_hash_missing_image_traversal_and_duplicate_alias_rejected(self):
        for kind in ('hash','missing','traversal','duplicate'):
            with self.subTest(kind=kind):
                files=dict(self.files)
                if kind=='hash':files['page07.png']=files['page08.png']
                if kind=='missing':files.pop('page07.png')
                if kind=='traversal':files['../master.png']=files['master.png']
                if kind=='duplicate':
                    self.checkpoint['assets']['master']['file']='r1-master.png';files['r1-master.png']=files['master.png']
                self.write_zip(files)
                with self.assertRaises(ValueError):intake_archive(self.zip,self.checkpoint,self.root/kind)

    def test_existing_different_pixel_file_is_not_overwritten(self):
        target=self.root/'images';target.mkdir();path=target/'page07.png';path.write_bytes(b'original to preserve')
        with self.assertRaises(ValueError):intake_archive(self.zip,self.checkpoint,target)
        self.assertEqual(path.read_bytes(),b'original to preserve');self.assertEqual(len(list(target.iterdir())),1)

    def test_pdf_words_are_copied_to_a_new_draft_without_rewriting_template(self):
        pdf=self.root/'book.pdf';renderer.fonts();c=canvas.Canvas(str(pdf))
        texts=[TEMPLATE['plan']['title'],*[f'Хуучин эхийн яг хэвлэгдсэн өгүүлбэр {i}.' for i in range(1,13)]]
        for index,text in enumerate(texts):
            c.setFont(renderer.FONT,10);c.drawString(20,800,'МИНИЙ ХҮҮХЭД — МИНИЙ ҮЛГЭР');c.drawString(20,700,text)
            c.drawString(20,40,'MY STORY AI — FREE_CF_BOOK');c.drawString(20,20,f'{index+1} / 13');c.showPage()
        c.save();raw=pdf.read_bytes();self.checkpoint['assets']['book']={'sha256':digest(raw),'bytes':len(raw)}
        self.write_zip(self.files|{'book.pdf':raw});before=copy.deepcopy(TEMPLATE)
        reference,binding=reference_from_pdf(self.zip,self.checkpoint,TEMPLATE)
        self.assertEqual([p['text'] for p in reference['plan']['pages']],texts[1:])
        self.assertFalse(binding['original_order_plan_loaded']);self.assertTrue(reference['reference_only'])
        self.assertEqual(TEMPLATE,before);self.assertEqual(pdf.read_bytes(),raw)
        scene_contract.validate(reference['contract'],plan_sha256=qa.canonical_sha(reference['plan']),revision=0,page_count=12)


class ModelBundle(unittest.TestCase):
    def test_missing_real_archive_records_blocked_without_model_or_live_writes(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);output=root/'run'
            args=SimpleNamespace(output=output,checkpoint=ROOT/'EVIDENCE/master_final_20261204/naran_real_book_review_checkpoint.json',
                contract=ROOT/'samples/scene_contract_paper_bird_v1.json',archive=root/'missing.zip')
            self.assertEqual(runner.run(args),2)
            report=json.loads((output/'checkpoint.json').read_text(encoding='utf-8'))
            self.assertEqual(report['status'],'BLOCKED');self.assertFalse(report['model_executed'])
            self.assertEqual(report['new_image_generations'],0);self.assertFalse(report['live_order_or_ledger_modified'])
            with self.assertRaises(ValueError):runner.run(args)

    def test_executable_source_weights_and_separate_license_gates(self):
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder);sources={name:b'# contract test only' for name in ('hf_moondream.py','moondream.py','config.py','config.json','tokenizer.json','README.md')}
            for name,raw in sources.items():(root/name).write_bytes(raw)
            (root/'model.safetensors').write_bytes(b'test weights; not a model')
            lock={'model_id':'vikhyatk/moondream2','revision':'a'*40,'source_files':{n:digest(b) for n,b in sources.items()},
                  'weights_bytes':len(b'test weights; not a model'),'weights_sha256':digest(b'test weights; not a model'),
                  'licenses':{k:{'id':'Apache-2.0'} for k in ('code','weights','tokenizer')}}
            self.assertEqual(lm.verify_bundle(root,lock)['source_files_verified'],6)
            changed=copy.deepcopy(lock);changed['licenses']['weights']['id']='UNKNOWN'
            with self.assertRaises(ValueError):lm.verify_bundle(root,changed)
            (root/'injected.py').write_text('raise AssertionError',encoding='utf-8')
            with self.assertRaises(ValueError):lm.verify_bundle(root,lock)
            (root/'injected.py').unlink();(root/'config.py').write_bytes(b'changed')
            with self.assertRaises(ValueError):lm.verify_bundle(root,lock)
