"""Print-mode PDF (210 x 210 mm trim, 3 mm bleed) plus an honest preflight.

The preflight measures the finished PDF. It does not assume the output is print-ready:
`preflight_pass` is True only if every automated check passes (it is not a printer's approval); blockers say why not.
Known limits (stated, not hidden): RGB output (no CMYK/ICC conversion), artwork is not
extended into the bleed (only the page background is), and no printer has validated the file.
"""
from math import hypot, isfinite
from pathlib import Path
from PIL import Image
from pypdf import PdfReader, Transformation
from reportlab.lib.colors import HexColor
from reportlab.lib.units import mm
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
import renderer, font_licenses

TRIM=210*mm; BLEED=3*mm; SAFE=10*mm; PAGE=TRIM+2*BLEED
IMG=396.0            # placed picture side, points (5.5 in)
TARGET_DPI=300
TOL=0.05             # points

def _square_native(im):
    """Centre-crop to a square WITHOUT resampling, so effective DPI is the real one."""
    im=im.convert('RGB');s=min(im.size);l=(im.width-s)//2;t=(im.height-s)//2
    return im.crop((l,t,l+s,t+s))

def _lines(text,font,size,width,limit):
    lines=renderer.wrap(text,font,size,width)
    while len(lines)>limit and size>15:
        size-=1;lines=renderer.wrap(text,font,size,width)
    if len(lines)>limit:raise ValueError('PDF text does not fit')
    return size,lines

def render_print(plan,cover,scenes,out,mode):
    """Write the print PDF and return the layout report used by `preflight`."""
    if len(scenes) not in (9, 12) or len(scenes) != len(plan['pages']):raise ValueError('Scene image and caption counts do not match')
    page_count = len(scenes) + 1
    safe_mm = 15 if page_count == 13 else 10
    footer = 18 if page_count == 13 else 12
    renderer.fonts();F,B=renderer.FONT,renderer.BOLD;W=TRIM-(2*(safe_mm+1)*mm if page_count==13 else 75)
    c=canvas.Canvas(str(out),pagesize=(PAGE,PAGE),pageCompression=1);c.setTitle(plan['title']);c.setAuthor('MY STORY AI')
    trim=(BLEED,BLEED,BLEED+TRIM,BLEED+TRIM)
    pages=[]
    for i,(img,caption) in enumerate([(cover,plan['title'])]+[(p,s['text']) for p,s in zip(scenes,plan['pages'])]):
        c.setTrimBox(trim);c.setBleedBox((0,0,PAGE,PAGE));c.setCropBox((0,0,PAGE,PAGE))
        c.setFillColor(HexColor('#fff9ef'));c.rect(0,0,PAGE,PAGE,fill=1,stroke=0)   # background runs into the bleed
        items=[]
        def text_item(s,x,y,font,size,align):
            w=renderer.pdfmetrics.stringWidth(s,font,size)
            x0=x-w/2 if align=='c' else x if align=='l' else x-w
            items.append({'kind':'text','bbox':(x0,y-0.25*size,x0+w,y+0.95*size)})
        c.setFillColor(HexColor('#547b74'));c.setFont(F,10)
        hdr='МИНИЙ ХҮҮХЭД — МИНИЙ ҮЛГЭР';hy=BLEED+TRIM-(20 if page_count == 13 else 14)*mm;c.drawCentredString(PAGE/2,hy,hdr);text_item(hdr,PAGE/2,hy,F,10,'c')
        with Image.open(img) as im:
            pic=_square_native(im);px=pic.size[0]
        # Native pixels only: retain the original 5.5-inch maximum, shrink
        # lower-resolution artwork enough to achieve at least 300 DPI.
        side=min(IMG, px * 72.0 / TARGET_DPI * 0.9999)
        x=BLEED+(TRIM-side)/2;y=BLEED+150+(IMG-side)/2
        c.drawImage(ImageReader(pic),x,y,side,side,mask='auto');items.append({'kind':'image','bbox':(x,y,x+side,y+side),'pixels':px})
        size,lines=_lines(caption,B if i==0 else F,25 if i==0 else 19,W,3)
        c.setFillColor(HexColor('#254b4b'));font=B if i==0 else F;c.setFont(font,size)
        for k,line in enumerate(lines):
            ly=BLEED+118-k*size*1.28;c.drawCentredString(PAGE/2,ly,line);text_item(line,PAGE/2,ly,font,size,'c')
        c.setFont(F,9);c.setFillColor(HexColor('#65827c'))
        foot='DEMO FIXTURE — AI зураг биш' if mode=='DEMO_FIXTURE' else 'MY STORY AI — '+mode
        c.drawString(BLEED+footer*mm,BLEED+footer*mm,foot);text_item(foot,BLEED+footer*mm,BLEED+footer*mm,F,9,'l')
        num=f'{i+1} / {page_count}';c.drawRightString(BLEED+TRIM-footer*mm,BLEED+footer*mm,num);text_item(num,BLEED+TRIM-footer*mm,BLEED+footer*mm,F,9,'r')
        pages.append(items);c.showPage()
    c.save()
    return {'pages':pages,'font_path':renderer.FONT_PATH,'font_sources':renderer.font_paths(),'page_count':page_count,'safe_mm':safe_mm}

def _walk_fonts(obj,found,names,depth=0):
    obj=obj.get_object() if hasattr(obj,'get_object') else obj
    if depth>6 or not hasattr(obj,'get'):return
    fd=obj.get('/FontDescriptor')
    if fd is not None:
        fd=fd.get_object();found.append(any(k in fd for k in ('/FontFile','/FontFile2','/FontFile3')))
        names.add(str(fd.get('/FontName','')).lstrip('/'))
    for d in obj.get('/DescendantFonts',[]) or []:_walk_fonts(d,found,names,depth+1)

def _placed_images(page, resources):
    """Measure the image draw operations emitted by render_print."""
    objects = resources.get('/XObject')
    objects = objects.get_object() if objects is not None else {}
    content = page.get_contents()
    if content is None:
        return
    matrix = Transformation()
    stack = []
    points_per_unit = float(page.user_unit)
    for operands, operator in content.operations:
        if operator == b'q':
            stack.append(matrix)
        elif operator == b'Q':
            matrix = stack.pop() if stack else Transformation()
        elif operator == b'cm':
            matrix = Transformation(tuple(map(float, operands))).transform(matrix)
        elif operator == b'Do' and operands[0] in objects:
            image = objects[operands[0]].get_object()
            if image.get('/Subtype') != '/Image':
                continue
            a, b, c, d, _, _ = matrix.ctm
            width = hypot(a, b) * points_per_unit
            height = hypot(c, d) * points_per_unit
            pixels = int(image['/Width']), int(image['/Height'])
            if min(pixels) <= 0 or not all(isfinite(v) and v > 0 for v in (width, height)) or a*d == b*c:
                continue
            corners = [matrix.apply_on(point) for point in ((0, 0), (1, 0), (0, 1), (1, 1))]
            xs, ys = zip(*corners)
            yield min(pixels), width / 72, min(pixels[0]*72/width, pixels[1]*72/height), (min(xs), min(ys), max(xs), max(ys))

def preflight(pdf,layout):
    """Inspect the written PDF; every figure below is measured from the file or the layout it was drawn from."""
    r=PdfReader(str(pdf));blockers=[];n=len(r.pages)
    exp_page=PAGE;exp_trim=(BLEED,BLEED,BLEED+TRIM,BLEED+TRIM)
    boxes_ok=True;fonts_embedded=True
    placements=[];missing_images=[];outside=[];page_dpi=[];font_names=set()
    expected = layout.get('page_count', 10)
    safe_mm = 15 if expected == 13 else 10
    lo,hi = BLEED+safe_mm*mm,BLEED+TRIM-safe_mm*mm
    image_lo,image_hi = (lo,hi) if expected == 13 else (BLEED,BLEED+TRIM)
    for page_number,p in enumerate(r.pages,1):
        mb=[float(v) for v in p.mediabox]
        tb=[float(v) for v in p.trimbox];bb=[float(v) for v in p.bleedbox]
        if p.user_unit != 1 or any(abs(a-b)>TOL for a,b in zip(mb,(0,0,exp_page,exp_page))):boxes_ok=False
        if any(abs(a-b)>TOL for a,b in zip(tb,exp_trim)) or any(abs(a-b)>TOL for a,b in zip(bb,(0,0,exp_page,exp_page))):boxes_ok=False
        res=p.get('/Resources');res=res.get_object() if res is not None else {}
        found=[]
        for f in (res.get('/Font') or {}).values():_walk_fonts(f,found,font_names)
        fonts_embedded=fonts_embedded and bool(found) and all(found)
        images=list(_placed_images(p,res))
        page_dpi.append({'page':page_number,'effective_dpi':[round(image[2],2) for image in images]})
        if not images:
            missing_images.append(page_number)
        placements.extend(images)
        for _, _, _, (x0,y0,x1,y1) in images:
            if not (x0>=image_lo-TOL and y0>=image_lo-TOL and x1<=image_hi+TOL and y1<=image_hi+TOL):
                outside.append(page_number)
    for pi,items in enumerate(layout['pages'],1):
        for it in items:
            x0,y0,x1,y1=it['bbox']
            if it['kind']=='text' and not (x0>=lo-TOL and y0>=lo-TOL and x1<=hi+TOL and y1<=hi+TOL):outside.append(pi)
            if it['kind']=='image' and not (x0>=image_lo-TOL and y0>=image_lo-TOL and x1<=image_hi+TOL and y1<=image_hi+TOL):outside.append(pi)
    safe_ok=not outside and len(layout['pages'])==n
    min_px=min((image[0] for image in placements),default=None)
    widest=max((image[1] for image in placements),default=None)
    raw_dpi=min((image[2] for image in placements),default=None)
    dpi=None if raw_dpi is None else round(raw_dpi,2)
    dpi_ok=not missing_images and raw_dpi is not None and raw_dpi>=TARGET_DPI
    font_evidence=font_licenses.verify_pair(layout.get('font_sources'),font_names)
    primary_font=font_licenses.inspect(layout.get('font_path'))
    if not primary_font or (font_evidence and primary_font['sha256']!=font_evidence[0]['sha256']):font_evidence=[]
    lic=font_licenses.LICENSE if font_evidence else 'UNVERIFIED'
    lic_ok=bool(font_evidence)
    if n!=expected:blockers.append(f'page count {n}, expected {expected}')
    if not boxes_ok:blockers.append('MediaBox/TrimBox/BleedBox do not match 210 mm trim + 3 mm bleed')
    if outside:blockers.append(f'content outside {safe_mm} mm safe area on pages {sorted(set(outside))}')
    if len(layout['pages'])!=n:blockers.append('layout report page count does not match the PDF')
    if not fonts_embedded:blockers.append('font not embedded')
    if missing_images:blockers.append(f'no placed illustration on pages {missing_images}')
    if raw_dpi is not None and raw_dpi<TARGET_DPI:blockers.append(f'effective image resolution {dpi} DPI below {TARGET_DPI} DPI target')
    if not lic_ok:blockers.append('font license not verified for commercial print')
    return {'pages':n,'trim_mm':210,'bleed_mm':3,'safe_mm':safe_mm,'boxes_ok':boxes_ok,'safe_area_ok':safe_ok,'fonts_embedded':fonts_embedded,'font_license':lic,'font_license_evidence':font_evidence,
            'min_image_pixels':min_px,'placed_image_inches':None if widest is None else round(widest,3),'min_effective_dpi':dpi,'dpi_target':TARGET_DPI,'dpi_ok':dpi_ok,
            'page_dpi':page_dpi,'color_space':'DeviceRGB; no CMYK/ICC conversion','artwork_extends_into_bleed':False,'printer_validated':False,
            'preflight_pass':not blockers,'blockers':blockers}
