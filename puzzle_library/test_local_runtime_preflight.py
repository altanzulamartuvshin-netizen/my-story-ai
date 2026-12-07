"""Schema/installation regression tests; synthetic responses, never inference."""
import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch
from puzzle_library import local_runtime_preflight as pf
from puzzle_library import local_studio_runtime as rt


def fixture(count):
    def node(kind, **inputs):
        return {'class_type':kind, 'inputs':inputs}
    graph = {str(i):node(kind, **{field:model}) for i,(kind,(field,model)) in enumerate(rt.MODEL_FIELDS.items(),1)}
    graph['2']['inputs']['type'] = 'flux2'
    graph.update({'4':node('CLIPTextEncode', text='sample', clip=['2',0]),
                  '5':node('RandomNoise', noise_seed=1),
                  '6':node('LoadImage', image='sample.png'),
                  '7':node('SamplerCustomAdvanced', model=['1',0], text=['4',0], noise=['5',0], ref=['6',0]),
                  '8':node('VAEDecode', samples=['7',0], vae=['3',0]),
                  '9':node('SaveImage', images=['8',0], filename_prefix='sample')})
    refs=['6']
    if count==2:
        graph['10']=node('LoadImage',image='sample2.png')
        graph['7']['inputs']['ref2']=['10',0]
        refs.append('10')
    return {'graph':graph,'reference_order':refs}


def object_info():
    result={}
    for node in fixture(2)['graph'].values():
        kind=node['class_type']
        fields={k:['ANY'] if isinstance(v,list) else ['INT'] if type(v) is int else ['STRING'] for k,v in node['inputs'].items() if k!='ref2'}
        if kind in rt.MODEL_FIELDS:
            field,model=rt.MODEL_FIELDS[kind]
            fields[field]=[[model]]
        result[kind]={'input':{'required':fields,'optional':{'ref2':['ANY']} if kind=='SamplerCustomAdvanced' else {}},'output':['ANY'],'output_node':kind=='SaveImage'}
    return result


class PreflightTests(unittest.TestCase):
    def setUp(self):
        self.entry=fixture(1)
        self.info=object_info()
    def reject(self):
        with self.assertRaises(rt.LocalBlocked):pf.validate_graph(self.entry,1,self.info)
    def test_both_reference_counts(self):
        pf.validate_graph(self.entry,1,self.info)
        pf.validate_graph(fixture(2),2,self.info)
    def test_missing_node(self):
        self.info.pop('RandomNoise');self.reject()
    def test_missing_weight(self):
        self.info['UNETLoader']['input']['required']['unet_name']=[[]];self.reject()
    def test_unverified_weight_choices(self):
        self.info['UNETLoader']['input']['required']['unet_name']=['STRING'];self.reject()
    def test_unknown_field(self):
        self.entry['graph']['8']['inputs']['typo']=1;self.reject()
    def test_missing_field(self):
        del self.entry['graph']['8']['inputs']['vae']
        # Keep the VAE node connected to isolate the missing-field defect.
        self.entry['graph']['7']['inputs']['extra']=['3',0]
        self.info['SamplerCustomAdvanced']['input']['optional']['extra']=['ANY']
        self.reject()
    def test_bad_output_index(self):
        self.entry['graph']['8']['inputs']['samples']=['7',99];self.reject()
    def test_unavailable_ollama(self):
        with patch.object(rt,'request',return_value=Mock(json=lambda:{'models':[]})) as req:
            with self.assertRaises(rt.LocalBlocked):pf.check_text()
            self.assertEqual(req.call_args.args[1:4],('GET',rt.OLLAMA,'/api/tags'))
    def test_readonly_inspection(self):
        def reply(s,method,base,path,**kwargs):
            self.assertEqual(method,'GET')
            return Mock(json=lambda: self.info if path=='/object_info' else {'models':[{'name':rt.TEXT_MODEL,'digest':'a'*64}]})
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'manifest.json'
            path.write_text(json.dumps({'version':1,'source_blob':rt.SOURCE_BLOB,'graphs':{'1':fixture(1),'2':fixture(2)}}))
            with patch.object(rt,'request',side_effect=reply) as req:
                result=pf.inspect(path)
            self.assertEqual(req.call_count,2)
            self.assertEqual(result['generation_calls'],0)
            self.assertEqual(result['inference'],'NOT_RUN')
            self.assertEqual(result['ollama_installed_digest'],'a'*64)


if __name__=='__main__':
    unittest.main()
