"""Shared database state for billing. Never infer entitlement from a redirect."""
import os, time, uuid
TRIAL_SECONDS=30*86400
GRACE_SECONDS=7*86400

def mode():
    return os.getenv('BILLING_MODE','demo').lower()

def init(c):
    c.execute("""CREATE TABLE IF NOT EXISTS billing(company INTEGER PRIMARY KEY,
      customer TEXT, subscription TEXT,status TEXT)""")
    cols={r['name'] for r in c.execute('PRAGMA table_info(billing)')}
    for name,decl in [('account_key',"TEXT NOT NULL DEFAULT ''"),('trial_end','INTEGER NOT NULL DEFAULT 0'),
                      ('period_end','INTEGER NOT NULL DEFAULT 0'),('past_due_since','INTEGER NOT NULL DEFAULT 0'),
                      ('checkout_id',"TEXT NOT NULL DEFAULT ''"),('checkout_key',"TEXT NOT NULL DEFAULT ''")]:
        if name not in cols: c.execute(f'ALTER TABLE billing ADD COLUMN {name} {decl}')
    # Existing accounts get a single trial on migration. Legacy Stripe status is not trusted.
    for row in c.execute('SELECT id FROM companies').fetchall():
        ensure(c,row['id'])
    c.execute('CREATE UNIQUE INDEX IF NOT EXISTS billing_customer_unique ON billing(customer) WHERE customer IS NOT NULL AND customer<>\'\'')

def ensure(c,company):
    b=c.execute('SELECT * FROM billing WHERE company=?',(company,)).fetchone()
    if b is None:
        c.execute("INSERT INTO billing(company,customer,subscription,status,account_key,trial_end) VALUES(?,'','','trial',?,?)",
                  (company,uuid.uuid4().hex,int(time.time())+TRIAL_SECONDS))
    elif not b['account_key']:
        c.execute('UPDATE billing SET account_key=?,trial_end=? WHERE company=?',
                  (uuid.uuid4().hex,int(time.time())+TRIAL_SECONDS,company))
    return c.execute('SELECT * FROM billing WHERE company=?',(company,)).fetchone()

def state(c,company):
    b=ensure(c,company); now=int(time.time()); status=b['status'] or 'trial'
    if mode()=='demo': access='demo'; writable=True
    elif status in ('active','trialing') and b['period_end']>now:
        access=status; writable=True
    elif status=='past_due' and b['past_due_since'] and now<b['past_due_since']+GRACE_SECONDS:
        access='grace'; writable=True
    elif not b['subscription'] and b['trial_end']>now:
        access='trial'; writable=True
    else: access='read_only'; writable=False
    return {'mode':mode(),'access':access,'writable':writable,'stripe_status':status,
            'trial_end':b['trial_end'],'period_end':b['period_end'],'has_customer':bool(b['customer']),
            'has_subscription':bool(b['subscription']),'price_cents':5000,'currency':'CAD'}
