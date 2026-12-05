"""Convert a book PDF to a self-contained offline HTML reader."""
import argparse, base64, io, json, pathlib
import pypdfium2 as pdfium

def build(source, output, title=None, label='MY STORY AI — Цахим ном', dpi=180):
    source=pathlib.Path(source); output=pathlib.Path(output)
    if not 100<=dpi<=300: raise ValueError('DPI must be 100–300')
    doc=pdfium.PdfDocument(source)
    try:
        if not 1<=len(doc)<=100: raise ValueError('Expected 1–100 pages')
        first=doc[0]
        try:w,h=first.get_size()
        finally:first.close()
        ratio=w/h
        pages=[]
        for i in range(len(doc)):
            page=doc[i]
            try:
                w,h=page.get_size()
                if abs(w/h-ratio)>0.02: raise ValueError('All pages must have the same aspect ratio')
                bitmap=page.render(scale=dpi/72)
                try:
                    im=bitmap.to_pil().convert('RGB'); buf=io.BytesIO()
                    im.save(buf,'JPEG',quality=92,optimize=True,subsampling=0)
                finally: bitmap.close()
                tp=page.get_textpage()
                try: alt=' '.join(tp.get_text_bounded().split())[:600] or f'Хуудас {i+1}'
                finally: tp.close()
                pages.append({'src':'data:image/jpeg;base64,'+base64.b64encode(buf.getvalue()).decode('ascii'),'alt':alt})
            finally: page.close()
        data={'title':title or doc.get_metadata_dict().get('Title') or source.stem,'label':label,'ratio':ratio,'pages':pages}
    finally: doc.close()
    template=pathlib.Path(__file__).with_name('template.html').read_text(encoding='utf-8')
    payload=json.dumps(data,ensure_ascii=False).replace('<','\\u003c').replace('>','\\u003e').replace('&','\\u0026')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(template.replace('__BOOK_DATA__',payload),encoding='utf-8')
    return len(pages)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('pdf');p.add_argument('html');p.add_argument('--title');p.add_argument('--label',default='MY STORY AI — Цахим ном');p.add_argument('--dpi',type=int,default=180);a=p.parse_args()
    print(f'{build(a.pdf,a.html,a.title,a.label,a.dpi)} pages written to {a.html}')
