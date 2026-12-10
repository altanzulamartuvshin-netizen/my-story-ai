"""Online-only download controls; stored offline books and print approvals remain unchanged."""
import re
from html import escape
import narrator_catalog
import studio_epub

PRINT_NOTICE='Техникийн PDF: хэвлэхээс өмнө хэвлэлийн газартай хэмжээ, RGB/CMYK, ICC, bleed болон өнгөний нөхцөлийг тохируулна. Хэвлэлийн газрын баталгаа биш.'

def print_proof_available(order, row):
    proof=order.get('assets',{}).get('print',{}).get('preflight') or {}
    return (order.get('state')=='READY' and row.get('payment_state') in ('PAID','SANDBOX_PAID','PILOT_AUTHORIZED','REFUND_REQUESTED')
            and proof.get('preflight_pass') is True and proof.get('dpi_ok') is True)

def online_controls(raw, order_id, order, row):
    if not re.fullmatch(r'[a-f0-9]{32}',order_id):raise ValueError('Invalid order id')
    # The only injected URL data is the already authorized hexadecimal order id.
    # Never rewrite or regenerate the approved HTML file; old downloaded readers stay offline.
    if raw.count(b'</main>')!=1:return raw
    base='/api/orders/'+order_id+'/asset/'
    css='display:inline-flex;align-items:center;justify-content:center;min-height:44px;padding:10px 16px;border:1px solid #8da69b;border-radius:12px;color:#fff;text-decoration:none;background:#27433e;font-weight:600'
    screen=f'<a id="screenPdf" style="{css}" href="{base}book">PDF татах</a>'
    epub=f'<a id="bookEpub" style="{css}" href="{base}epub">EPUB татах</a>' if studio_epub.available(order,row) else ''
    if print_proof_available(order,row):
        printed=f'<a id="printPdf" style="{css}" href="{base}printproof">Хэвлэх PDF татах</a>'
        note=PRINT_NOTICE
    else:
        printed=f'<button id="printPdf" disabled>Хэвлэх PDF татах</button>'
        note='Хэвлэлийн PDF автомат шалгалт даваагүй эсвэл татах эрхгүй байна.'
    if order.get('mode')=='DEMO_FIXTURE':note='AI биш зохиомол туршилтын ном. '+note
    section='<section aria-label="Ном татах" style="margin:18px auto 0;text-align:center;max-width:650px"><div style="display:flex;flex-wrap:wrap;justify-content:center;gap:10px">'+screen+printed+epub+'</div><p style="font-size:.82rem;line-height:1.5;color:#b8ceca">'+escape(note)+'</p></section>'
    section += narrator_catalog.controls(order,row)
    return raw.replace(b'</main>',section.encode('utf-8')+b'</main>',1)
