"""CrewRelay SaaS entrypoint. Start with uvicorn launch:app."""
import os, time, secrets, logging, json, re
from fastapi import Request, HTTPException, BackgroundTasks
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, Field
from app import app, db, user, owner, tokenhash, password, fail, rows, require_origin
from deployment import public_url as configured_url
from urllib.parse import urlsplit
import billing_state as billing
from email_delivery import email_ready, send
from starlette.routing import Mount

log=logging.getLogger('crewrelay')
def public_url():
    try: return configured_url()
    except ValueError: fail(503,'Set PUBLIC_URL to your HTTPS site or local test origin.')

def stripe_redirect(value,host):
    p=urlsplit(str(value))
    if p.scheme!='https' or p.hostname!=host or p.username or p.password:
        fail(502,'Unexpected Stripe redirect')
    return value

def stripe_api():
    mode=billing.mode()
    if mode not in ('sandbox','live'): fail(503,'Billing is disabled in demo mode.')
    if mode=='live' and (os.getenv('ENABLE_LIVE_PAYMENTS')!='1' or os.getenv('PERSISTENT_STORAGE_CONFIRMED')!='1' or not public_url().startswith('https://')):
        fail(503,'Live payments require explicit operator approval, HTTPS and persistent storage.')
    key=os.getenv('STRIPE_SECRET_KEY','')
    if not key.startswith(('sk_test_','rk_test_') if mode=='sandbox' else ('sk_live_','rk_live_')) or 'replace' in key:
        fail(503,'Configure the matching Stripe secret key on the server.')
    if not os.getenv('STRIPE_PRICE_ID','').startswith('price_') or not os.getenv('STRIPE_WEBHOOK_SECRET','').startswith('whsec_'):
        fail(503,'Configure Stripe Price ID and webhook signing secret.')
    import stripe
    stripe.api_key=key
    stripe.max_network_retries=1
    return stripe

def stripe_call(fn,*a,**kw):
    try: return fn(*a,**kw)
    except HTTPException: raise
    except Exception as exc:
        log.warning('Stripe request failed: %s',type(exc).__name__)
        fail(503,'Stripe is unavailable or incorrectly configured. Please retry or contact support.')

def verify_price(s):
    price=stripe_call(s.Price.retrieve,os.environ['STRIPE_PRICE_ID'])
    recurrence=price.get('recurring') or {}
    if not price.get('active') or price.get('currency')!='cad' or price.get('unit_amount')!=5000 or recurrence.get('interval')!='month' or recurrence.get('interval_count')!=1 or bool(price.get('livemode'))!=(billing.mode()=='live'):
        fail(503,'Configure an active recurring $50 CAD monthly Stripe price.')
    return price['id']

def subscriptions(s,customer):
    if not customer: return []
    return list(stripe_call(s.Subscription.list,customer=customer,status='all',limit=100).auto_paging_iter())

def reconcile(c,co,s):
    """Read current Stripe truth; delayed/duplicate webhooks cannot roll back status."""
    b=billing.ensure(c,co)
    if not b['customer']: return []
    subs=subscriptions(s,b['customer'])
    price=os.environ['STRIPE_PRICE_ID']
    def valid(sub):
        items=sub.get('items',{}).get('data',[])
        return sub.get('customer')==b['customer'] and (sub.get('metadata') or {}).get('crewrelay_account')==b['account_key'] and bool(sub.get('livemode'))==(billing.mode()=='live') and len(items)==1 and items[0].get('price',{}).get('id')==price and items[0].get('quantity')==1
    matching=[sub for sub in subs if valid(sub)]
    candidates=[sub for sub in matching if sub.get('status') not in ('canceled','incomplete_expired')]
    chosen=max(candidates or matching,key=lambda sub:(sub.get('status') in ('active','trialing'),sub.get('created',0)),default=None)
    now=int(time.time())
    if chosen:
        status=chosen['status']; item=chosen['items']['data'][0]
        period=int(item.get('current_period_end') or chosen.get('current_period_end') or chosen.get('trial_end') or 0)
        past_due=(b['past_due_since'] or now) if status=='past_due' else 0
        c.execute('UPDATE billing SET subscription=?,status=?,period_end=?,past_due_since=? WHERE company=?',(chosen['id'],status,period,past_due,co))
    elif b['subscription']:
        c.execute("UPDATE billing SET status='inactive',period_end=0,past_due_since=0 WHERE company=?",(co,))
    return subs

@app.get('/api/billing/status')
def status(r:Request):
    with db() as c:
        u=user(r,c); return billing.state(c,u['company'])

@app.post('/api/billing/refresh')
def refresh(r:Request):
    with db() as c:
        u=owner(r,c); reconcile(c,u['company'],stripe_api()); return billing.state(c,u['company'])

@app.post('/api/billing/checkout')
def checkout(r:Request):
    with db() as c: owner(r,c)
    s=stripe_api(); price=verify_price(s); url=public_url()
    # Reserve a customer and durable idempotency key before creating a session.
    with db() as c:
        u=owner(r,c); co=u['company']; b=billing.ensure(c,co)
        if not b['customer']:
            customer=stripe_call(s.Customer.create,email=u['email'],metadata={'crewrelay_account':b['account_key']},idempotency_key='crewrelay-customer-'+b['account_key'])
            c.execute('UPDATE billing SET customer=? WHERE company=?',(customer['id'],co))
    with db() as c:
        u=owner(r,c); co=u['company']; b=billing.ensure(c,co)
        subs=reconcile(c,co,s)
        if any(x['status'] not in ('canceled','incomplete_expired') for x in subs):
            fail(409,'A subscription already exists. Use Manage billing.')
        if b['checkout_id']:
            session=stripe_call(s.checkout.Session.retrieve,b['checkout_id'])
            if session['status']=='open': return {'url':stripe_redirect(session['url'],'checkout.stripe.com')}
            if session['status']=='complete' and not subs: fail(409,'Payment is being synchronized. Refresh billing or contact support.')
            c.execute("UPDATE billing SET checkout_id='',checkout_key='' WHERE company=?",(co,))
        b=billing.ensure(c,co)
        if not b['checkout_key']:
            c.execute('UPDATE billing SET checkout_key=? WHERE company=?',(secrets.token_hex(20),co))
    with db() as c:
        u=owner(r,c); co=u['company']; b=billing.ensure(c,co)
        if b['checkout_id']:
            existing=stripe_call(s.checkout.Session.retrieve,b['checkout_id'])
            if existing['status']=='open': return {'url':stripe_redirect(existing['url'],'checkout.stripe.com')}
            fail(409,'Refresh billing and try again.')
        session=stripe_call(s.checkout.Session.create,mode='subscription',customer=b['customer'],
          line_items=[{'price':price,'quantity':1}],payment_method_types=['card'],
          success_url=url+'/app.html#billing',cancel_url=url+'/app.html#billing',
          client_reference_id=b['account_key'],subscription_data={'metadata':{'crewrelay_account':b['account_key']}},
          billing_address_collection='required',adaptive_pricing={'enabled':False},
          **({'automatic_tax':{'enabled':True}} if os.getenv('STRIPE_AUTOMATIC_TAX')=='1' else {}),
          idempotency_key='crewrelay-checkout-'+b['checkout_key'])
        c.execute('UPDATE billing SET checkout_id=? WHERE company=?',(session['id'],co))
        return {'url':stripe_redirect(session['url'],'checkout.stripe.com')}

@app.post('/api/billing/portal')
def portal(r:Request):
    with db() as c:
        u=owner(r,c); b=billing.ensure(c,u['company'])
        if not b['customer']: fail(404,'Start a subscription first.')
        session=stripe_call(stripe_api().billing_portal.Session.create,customer=b['customer'],return_url=public_url()+'/app.html#billing')
        return {'url':stripe_redirect(session['url'],'billing.stripe.com')}

EVENTS={'checkout.session.completed','customer.subscription.created','customer.subscription.updated','customer.subscription.deleted','customer.subscription.paused','customer.subscription.resumed','checkout.session.async_payment_succeeded','invoice.paid','invoice.payment_failed'}
@app.post('/api/billing/webhook')
async def webhook(r:Request):
    s=stripe_api()
    try:
        body=await r.body()
        if len(body)>1024*1024: fail(413,'Webhook too large')
        event=s.Webhook.construct_event(body,r.headers.get('stripe-signature',''),os.environ['STRIPE_WEBHOOK_SECRET'])
    except HTTPException: raise
    except Exception: fail(400,'Invalid webhook signature')
    if bool(event.get('livemode'))!=(billing.mode()=='live'): fail(400,'Unexpected Stripe mode')
    if event['type'] in EVENTS:
        customer=event['data']['object'].get('customer')
        if customer and isinstance(customer,str):
            with db() as c:
                event_id=event.get('id')
                if event_id and c.execute('SELECT 1 FROM stripe_events WHERE id=?',(event_id,)).fetchone(): return {'ok':True,'duplicate':True}
                b=c.execute('SELECT * FROM billing WHERE customer=?',(customer,)).fetchone()
                if b: reconcile(c,b['company'],s)
                if event_id: c.execute('INSERT OR IGNORE INTO stripe_events VALUES(?,?)',(event_id,int(time.time())))
    return {'ok':True}

# Account recovery: single-use, hashed tokens; no raw tokens in the database or logs.
with db() as c:
    c.execute('CREATE TABLE IF NOT EXISTS account_links(token TEXT PRIMARY KEY,uid INTEGER,kind TEXT,expires INTEGER)')
    c.execute('CREATE INDEX IF NOT EXISTS account_links_user_kind ON account_links(uid,kind)')
    c.execute('CREATE TABLE IF NOT EXISTS verified(uid INTEGER PRIMARY KEY)')
    c.execute('CREATE TABLE IF NOT EXISTS stripe_events(id TEXT PRIMARY KEY,created INTEGER NOT NULL)')
class Email(BaseModel):
    email:str=Field(max_length=254)
class Redeem(BaseModel):
    token:str=Field(min_length=1,max_length=128)
    new:str=Field(default='',max_length=128)


def account_origin(r):
    # Direct API clients may omit Origin; browser requests must use our canonical site.
    if r.headers.get('origin') or r.headers.get('X-CrewRelay-Session')=='cookie':
        require_origin(r)


def allow_attempt(c,key,limit,window,now):
    a=c.execute('SELECT count,until FROM attempts WHERE key=?',(key,)).fetchone()
    if a and a['until']>now and a['count']>=limit:
        return False
    c.execute('INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=CASE WHEN until>? THEN count+1 ELSE 1 END,until=CASE WHEN until>? THEN until ELSE excluded.until END',(key,now+window,now,now))
    return True


def deliver_link(email,kind,t,url):
    purpose='Reset your CrewRelay password' if kind=='reset' else 'Verify your CrewRelay email'
    body=purpose+'\n\n'+url+'/app.html#'+kind+'='+t+'\n\nThis link expires in 30 minutes and can be used once. If you did not request it, you can ignore this email.'
    try:
        send(email,purpose,body)
    except Exception as exc:
        # Never log recipient, body, token, provider response or secret.
        log.warning('Account email delivery failed (%s)',type(exc).__name__)
        # A subsequent request can retry after the short rate limit.
        with db() as c:
            c.execute('DELETE FROM account_links WHERE token=?',(tokenhash(t),))


@app.post('/api/account-link/{kind}')
def link(kind:str,v:Email,r:Request,background:BackgroundTasks):
    if kind not in ('reset','verify'): fail(404,'Unknown action')
    account_origin(r)
    if not email_ready(): fail(503,'Email recovery is not configured. Contact your company administrator.')
    email=v.email.strip().lower()
    if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email):
        fail(400,'Enter a valid email address')
    url=public_url(); now=int(time.time())
    ip=r.client.host if r.client else 'unknown'
    with db() as c:
        c.execute("DELETE FROM attempts WHERE until<=? AND key LIKE 'account-%'",(now,))
        c.execute('DELETE FROM account_links WHERE expires<=?',(now,))
        if not allow_attempt(c,'account-send-ip:'+kind+':'+ip,12,900,now):
            return {'ok':True}
        if not allow_attempt(c,'account-send-email:'+kind+':'+tokenhash(email),1,120,now):
            return {'ok':True}
        if not allow_attempt(c,'account-hour-email:'+kind+':'+tokenhash(email),5,3600,now):
            return {'ok':True}
        u=c.execute('SELECT id,email FROM users WHERE email=? AND disabled=0',(email,)).fetchone()
        if u:
            t=secrets.token_urlsafe(32)
            c.execute('DELETE FROM account_links WHERE uid=? AND kind=?',(u['id'],kind))
            c.execute('INSERT INTO account_links VALUES(?,?,?,?)',(tokenhash(t),u['id'],kind,now+1800))
            background.add_task(deliver_link,u['email'],kind,t,url)
    # Always identical for matched, unknown, disabled, and throttled accounts.
    return {'ok':True}


@app.post('/api/redeem/{kind}')
def redeem(kind:str,v:Redeem,r:Request):
    if kind not in ('reset','verify'): fail(404,'Unknown action')
    account_origin(r)
    if kind=='reset' and len(v.new)<12: fail(400,'Use at least 12 characters')
    now=int(time.time())
    with db() as c:
        a=c.execute('SELECT a.* FROM account_links a JOIN users u ON u.id=a.uid WHERE a.token=? AND a.kind=? AND a.expires>? AND u.disabled=0',(tokenhash(v.token),kind,now)).fetchone()
        if not a: fail(400,'Invalid or expired link. Request a new link.')
        if kind=='reset':
            c.execute('UPDATE users SET password=? WHERE id=?',(password(v.new),a['uid']))
            c.execute('DELETE FROM sessions WHERE uid=?',(a['uid'],))
            c.execute("DELETE FROM account_links WHERE uid=? AND kind='reset'",(a['uid'],))
        else:
            c.execute('INSERT INTO verified VALUES(?) ON CONFLICT(uid) DO NOTHING',(a['uid'],))
            c.execute('DELETE FROM account_links WHERE token=?',(tokenhash(v.token),))
    return {'ok':True}

@app.get('/api/export')
def export(r:Request):
    with db() as c:
        u=user(r,c,True); co=u['company']; result={}
        for table in ('customers','jobs','activity','announcements','invoices'):
            result[table]=rows(c,f'SELECT * FROM {table} WHERE company=?',(co,))
        for table in ('tasks','equipment','job_reviews','field_records','labor','parts','asset_history'):
            result[table]=rows(c,f'SELECT * FROM {table} WHERE job IN (SELECT id FROM jobs WHERE company=?)',(co,))
        result['attachments']=rows(c,'SELECT id,job,name,mime,shared,created_at,office_note,section_key,history_visible FROM attachments WHERE job IN (SELECT id FROM jobs WHERE company=?)',(co,))
        result['team']=rows(c,'SELECT id,name,email,role,is_owner,disabled FROM users WHERE company=?',(co,))
    return Response(json.dumps(result,ensure_ascii=False,indent=2),media_type='application/json',headers={'Content-Disposition':'attachment; filename=crewrelay-export.json'})

@app.get('/api/public-config')
def config():
    return {'billing_mode':billing.mode(),'registration':os.getenv('ALLOW_REGISTRATION','0' if billing.mode()=='live' else '1')=='1',
      'support_email':os.getenv('SUPPORT_EMAIL','').strip() or 'shrek4287@gmail.com',
      'business_name':os.getenv('BUSINESS_NAME','').strip() or 'CrewRelay', 'email_recovery':email_ready()}

app.router.routes[:]=[r for r in app.router.routes if not isinstance(r,Mount)]+[r for r in app.router.routes if isinstance(r,Mount)]
