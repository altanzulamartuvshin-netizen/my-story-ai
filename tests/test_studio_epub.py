import base64, hashlib, io, json, unittest, zipfile
from xml.etree import ElementTree as ET
from PIL import Image
from studio_epub import available, export


def source(count=13, mutate=None):
    b=io.BytesIO();Image.new('RGB',(128,96),(40,90,100)).save(b,'JPEG')
    payload={'title':'Наран & найз','label':'MY STORY AI','ratio':4/3,'pages':[
        {'alt':f'Хуудас {i+1} <зураг>','src':'data:image/jpeg;base64,'+base64.b64encode(b.getvalue()).decode()} for i in range(count)]}
    if mutate:mutate(payload)
    raw=('<html><script id="bookData" type="application/json">'+json.dumps(payload,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')+'</script></html>').encode()
    order={'state':'READY','plan':{'title':'Наран & найз','pages':[{}]*(count-1)},'assets':{'flipbook':{'file':'flipbook.html','sha256':hashlib.sha256(raw).hexdigest()}}}
    return raw,order,{'payment_state':'PAID'},b.getvalue()


class Export(unittest.TestCase):
    def test_archive_and_all_links(self):
        for count in (10,13):
            raw,o,row,jpeg=source(count); result=export(raw,o,row)
            with zipfile.ZipFile(io.BytesIO(result)) as z:
                self.assertIsNone(z.testzip());self.assertEqual(z.namelist()[0],'mimetype')
                self.assertEqual(z.getinfo('mimetype').compress_type,zipfile.ZIP_STORED)
                self.assertEqual(z.read('mimetype'),b'application/epub+zip')
                root=ET.fromstring(z.read('EPUB/package.opf'));ns={'o':'http://www.idpf.org/2007/opf','dc':'http://purl.org/dc/elements/1.1/'}
                self.assertEqual(root.find('o:metadata/dc:title',ns).text,o['plan']['title']);self.assertEqual(root.find('o:metadata/dc:language',ns).text,'mn')
                self.assertEqual(len(root.findall('o:spine/o:itemref',ns)),count)
                for item in root.findall('o:manifest/o:item',ns):self.assertIn('EPUB/'+item.attrib['href'],z.namelist())
                nav=ET.fromstring(z.read('EPUB/nav.xhtml'));self.assertEqual(len(nav.findall('.//{http://www.w3.org/1999/xhtml}a')),count)
                for i in range(count):
                    self.assertEqual(z.read(f'EPUB/image-{i:02d}.jpg'),jpeg)
                    page=ET.fromstring(z.read(f'EPUB/page-{i:02d}.xhtml'));im=page.find('.//{http://www.w3.org/1999/xhtml}img');self.assertEqual(im.get('src'),f'image-{i:02d}.jpg');self.assertIn('<зураг>',im.get('alt'))
                self.assertEqual(len(z.namelist()),4+2*count)
    def test_release_and_payment_gate(self):
        raw,o,row,_=source()
        for payment in ('UNPAID','OPEN','REFUNDED',None):
            self.assertFalse(available(o,{'payment_state':payment}));self.assertRaises(PermissionError,export,raw,o,{'payment_state':payment})
        for state in ('BOOK_REVIEW','BUILD_FAILED','BOOK_PREVIEW_READY'):
            self.assertFalse(available({**o,'state':state},row));self.assertRaises(PermissionError,export,raw,{**o,'state':state},row)
        self.assertTrue(available(o,row));self.assertFalse(available({**o,'assets':{}},row))
    def test_hash_and_page_count_bound(self):
        raw,o,row,_=source();self.assertRaises(ValueError,export,raw+b' ',o,row)
        raw,o,row,_=source(mutate=lambda p:p['pages'].pop());self.assertRaises(ValueError,export,raw,o,row)
        raw,o,row,_=source(mutate=lambda p:p.update(title='Other'));self.assertRaises(ValueError,export,raw,o,row)
    def test_external_url_and_invalid_image_rejected(self):
        for src in ('https://example.invalid/a.jpg','data:image/jpeg;base64,%%%%','data:image/jpeg;base64,AAAA'):
            raw,o,row,_=source(mutate=lambda p:p['pages'][0].update(src=src));self.assertRaises(ValueError,export,raw,o,row)
    def test_does_not_embed_reader_script_or_order_metadata(self):
        raw,o,row,_=source();o['source_photos']=['PRIVATE_ORIGINAL'];o['engine_token']='PRIVATE_TOKEN';book=export(raw,o,row)
        with zipfile.ZipFile(io.BytesIO(book)) as z:
            for name in z.namelist():
                data=z.read(name);self.assertNotIn(b'PRIVATE_ORIGINAL',data);self.assertNotIn(b'PRIVATE_TOKEN',data);self.assertNotIn(b'<script',data)
    def test_duplicate_payload_and_invalid_xml_text(self):
        raw,o,row,_=source();raw+=raw;o['assets']['flipbook']['sha256']=hashlib.sha256(raw).hexdigest();self.assertRaises(ValueError,export,raw,o,row)
        raw,o,row,_=source(mutate=lambda p:p['pages'][0].update(alt='bad\x00'));self.assertRaises(ValueError,export,raw,o,row)
    def test_incomplete_jpeg_and_unclosed_payload(self):
        raw,o,row,_=source(mutate=lambda p:p['pages'][0].update(src=p['pages'][0]['src'][:-80]));self.assertRaises(ValueError,export,raw,o,row)
        raw,o,row,_=source();raw=raw.replace(b'</script></html>',b'');o['assets']['flipbook']['sha256']=hashlib.sha256(raw).hexdigest();self.assertRaises(ValueError,export,raw,o,row)
