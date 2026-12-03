"""Orders, invoices, settlement and refunds. No real money moves in this code.

Trust rules:
 * Only an admin can settle a real payment, against a bank transaction id that is unique and an
   amount that equals the invoice exactly. A customer message, screenshot or provider callback is never evidence.
 * SANDBOX settlement is a separate state (SANDBOX_PAID), enabled only by STORY_PAYMENT_SANDBOX=1.
 * QPAY is LIVE_PAYMENT_BLOCKED: no merchant contract, credentials or verified API documentation are
   available here, so no adapter is shipped. When one is added, a callback may only trigger a
   server-side payment check; it must never mark an invoice paid by itself.
 * A refund here is a RECORD of an admin decision; the admin moves any money outside this system.
"""
import secrets, sqlite3, time
import config

PROVIDERS=('BANK_TRANSFER','SANDBOX','QPAY')
DEFAULT_PRICE=5000
MAX_PRICE=1_000_000
LIVE_STATES=('OPEN','PAID','SANDBOX_PAID','REFUND_REQUESTED')
BUILD_OK=('PILOT_AUTHORIZED','SANDBOX_PAID','PAID')   # order.payment_state values that allow a build

def now():return int(time.time())

def get_price(c):
    r=c.execute("SELECT value FROM settings WHERE key='price_mnt'").fetchone()
    return int(r['value']) if r else DEFAULT_PRICE

def set_price(c,admin,amount):
    if admin['role']!='admin':raise PermissionError('Admin only')
    if type(amount) is not int or not 0<=amount<=MAX_PRICE:raise ValueError(f'Price must be an integer 0–{MAX_PRICE} MNT')
    c.execute("INSERT INTO settings(key,value,updated,actor) VALUES('price_mnt',?,?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value,updated=excluded.updated,actor=excluded.actor",(str(amount),now(),admin['id']))
    return amount

def provider_status():
    bank=bool(config.BANK_INSTRUCTIONS)
    return {'BANK_TRANSFER':{'available':bank,'status':'READY' if bank else 'LIVE_PAYMENT_BLOCKED','reason':'' if bank else 'Operator has not configured STORY_BANK_INSTRUCTIONS'},
            'SANDBOX':{'available':config.PAYMENT_SANDBOX,'status':'SANDBOX_ONLY' if config.PAYMENT_SANDBOX else 'DISABLED','reason':'' if config.PAYMENT_SANDBOX else 'Set STORY_PAYMENT_SANDBOX=1 for a test deployment'},
            'QPAY':{'available':False,'status':'LIVE_PAYMENT_BLOCKED','reason':'No QPay merchant contract, credentials or verified API documentation available'}}

def view(r,for_admin=False):
    d={k:r[k] for k in ('id','order_id','provider','amount_mnt','reference','state','created','settled','refund_reason','refund_note')}
    if d['provider']=='BANK_TRANSFER' and d['state']=='OPEN':d['instructions']=config.BANK_INSTRUCTIONS
    if for_admin:d.update(user_id=r['user_id'],bank_txn=r['bank_txn'],settled_by=r['settled_by'],paid_kind=r['paid_kind'])
    return d

def _set_order(c,order_id,state):c.execute('UPDATE orders SET payment_state=? WHERE id=?',(state,order_id))
def _audit(c,actor,order_id,action):c.execute('INSERT INTO audit(actor,order_id,action,created) VALUES (?,?,?,?)',(actor,order_id,action,now()))

def create_invoice(c,user,order,provider):
    if user['id']!=order['user_id']:raise PermissionError('Owner only')
    if provider not in PROVIDERS:raise ValueError('Unknown payment provider')
    st=provider_status()[provider]
    if not st['available']:raise ValueError(f"{st['status']}: {st['reason']}")
    if order['payment_state'] in ('PAID','SANDBOX_PAID','PILOT_AUTHORIZED'):raise ValueError('Order already authorized')
    if order['payment_state']=='REFUNDED':raise ValueError('Order was refunded')
    live=c.execute('SELECT * FROM invoices WHERE order_id=? AND state IN (?,?,?,?)',(order['id'],*LIVE_STATES)).fetchone()
    if live:
        if live['provider']!=provider:raise ValueError('An invoice with another provider is already open; cancel it first')
        return view(live)                                   # idempotent: same invoice, never a second charge
    i=secrets.token_hex(16);ref='MSA-'+secrets.token_hex(5).upper()
    c.execute('INSERT INTO invoices(id,order_id,user_id,provider,amount_mnt,reference,state,created) VALUES (?,?,?,?,?,?,?,?)',(i,order['id'],user['id'],provider,order['price_mnt'],ref,'OPEN',now()))
    _audit(c,user['id'],order['id'],'INVOICE_CREATED:'+provider)
    return view(c.execute('SELECT * FROM invoices WHERE id=?',(i,)).fetchone())

def _get(c,invoice_id):
    r=c.execute('SELECT * FROM invoices WHERE id=?',(invoice_id,)).fetchone()
    if not r:raise PermissionError('Access denied')
    return r

def get_for_user(c,user,invoice_id):
    r=_get(c,invoice_id)
    if user['role']!='admin' and r['user_id']!=user['id']:raise PermissionError('Access denied')
    return view(r,user['role']=='admin')

def for_order(c,user,order):
    if user['role']!='admin' and order['user_id']!=user['id']:raise PermissionError('Access denied')
    rows=c.execute('SELECT * FROM invoices WHERE order_id=? ORDER BY created',(order['id'],)).fetchall()
    return [view(r,user['role']=='admin') for r in rows]

def cancel_invoice(c,user,invoice_id):
    r=_get(c,invoice_id)
    if r['user_id']!=user['id'] and user['role']!='admin':raise PermissionError('Access denied')
    if r['state']!='OPEN':raise ValueError('Only an unpaid invoice can be cancelled')
    c.execute("UPDATE invoices SET state='CANCELLED' WHERE id=?",(invoice_id,));_audit(c,user['id'],r['order_id'],'INVOICE_CANCELLED')
    return view(_get(c,invoice_id))

def confirm_bank(c,admin,invoice_id,bank_txn,amount):
    if admin['role']!='admin':raise PermissionError('Admin only')
    r=_get(c,invoice_id)
    if r['provider']!='BANK_TRANSFER' or r['state']!='OPEN':raise ValueError('Open bank-transfer invoice required')
    if not isinstance(bank_txn,str) or not 6<=len(bank_txn)<=64 or not bank_txn.isascii() or not bank_txn.replace('-','').replace('_','').isalnum():raise ValueError('Bank transaction id required (6–64 letters/digits)')
    if type(amount) is not int or amount!=r['amount_mnt']:raise ValueError('Received amount must equal the invoice amount exactly')
    try:c.execute("UPDATE invoices SET state='PAID',paid_kind='PAID',bank_txn=?,settled=?,settled_by=? WHERE id=?",(bank_txn,now(),admin['id'],invoice_id))
    except sqlite3.IntegrityError:raise ValueError('This bank transaction id was already used') from None
    _set_order(c,r['order_id'],'PAID');_audit(c,admin['id'],r['order_id'],'BANK_PAYMENT_CONFIRMED_BY_ADMIN')
    return view(_get(c,invoice_id),True)

def confirm_sandbox(c,admin,invoice_id):
    if admin['role']!='admin':raise PermissionError('Admin only')
    if not config.PAYMENT_SANDBOX:raise ValueError('Sandbox payments disabled')
    r=_get(c,invoice_id)
    if r['provider']!='SANDBOX' or r['state']!='OPEN':raise ValueError('Open sandbox invoice required')
    c.execute("UPDATE invoices SET state='SANDBOX_PAID',paid_kind='SANDBOX_PAID',settled=?,settled_by=? WHERE id=?",(now(),admin['id'],invoice_id))
    _set_order(c,r['order_id'],'SANDBOX_PAID');_audit(c,admin['id'],r['order_id'],'SANDBOX_PAYMENT_CONFIRMED')
    return view(_get(c,invoice_id),True)

def request_refund(c,user,invoice_id,reason):
    r=_get(c,invoice_id)
    if r['user_id']!=user['id']:raise PermissionError('Owner only')
    if r['state'] not in ('PAID','SANDBOX_PAID'):raise ValueError('Only a settled invoice can be refunded')
    if not isinstance(reason,str) or not 3<=len(reason.strip())<=300:raise ValueError('Refund reason required (3–300 characters)')
    c.execute("UPDATE invoices SET state='REFUND_REQUESTED',refund_reason=? WHERE id=?",(reason.strip(),invoice_id));_audit(c,user['id'],r['order_id'],'REFUND_REQUESTED')
    return view(_get(c,invoice_id))

def decide_refund(c,admin,invoice_id,approve,note=''):
    if admin['role']!='admin':raise PermissionError('Admin only')
    r=_get(c,invoice_id)
    if r['state']!='REFUND_REQUESTED':raise ValueError('No refund request pending')
    if type(approve) is not bool:raise ValueError('approve must be true or false')
    note=(note or '')[:300] if isinstance(note,str) else ''
    if approve:
        c.execute("UPDATE invoices SET state='REFUNDED',refund_note=?,refund_decided_by=?,refund_decided=? WHERE id=?",(note,admin['id'],now(),invoice_id))
        _set_order(c,r['order_id'],'REFUNDED');_audit(c,admin['id'],r['order_id'],'REFUND_APPROVED_RECORD_ONLY')
    else:
        c.execute("UPDATE invoices SET state=?,refund_note=?,refund_decided_by=?,refund_decided=? WHERE id=?",(r['paid_kind'],note,admin['id'],now(),invoice_id))
        _audit(c,admin['id'],r['order_id'],'REFUND_REJECTED')
    return view(_get(c,invoice_id),True)

def list_all(c):
    return [view(r,True) for r in c.execute('SELECT * FROM invoices ORDER BY created DESC').fetchall()]

def cancel_open_for_order(c,order_id):
    """Used when an order's content is erased: an unpaid invoice is cancelled, settled ones are kept as financial records."""
    c.execute("UPDATE invoices SET state='CANCELLED' WHERE order_id=? AND state='OPEN'",(order_id,))
