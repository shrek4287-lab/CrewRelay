"""Deployment configuration and safety gates. No credentials are embedded."""
import os
from urllib.parse import urlsplit

def public_url():
    value=(os.getenv('PUBLIC_URL') or os.getenv('RENDER_EXTERNAL_URL') or 'http://127.0.0.1:8000').rstrip('/')
    p=urlsplit(value)
    if not p.hostname or p.username or p.password or p.path or p.query or p.fragment or (p.scheme!='https' and not (p.scheme=='http' and p.hostname in ('127.0.0.1','localhost'))):
        raise ValueError('PUBLIC_URL must be an HTTPS origin (or localhost HTTP for development).')
    return value

def validate_settings():
    mode=os.getenv('BILLING_MODE','demo').lower()
    if mode not in ('demo','sandbox','live'):
        raise RuntimeError('BILLING_MODE must be demo, sandbox, or live.')
    url=public_url()
    if mode!='demo':
        key=os.getenv('STRIPE_SECRET_KEY','')
        prefix='test' if mode=='sandbox' else 'live'
        if not key.startswith((f'sk_{prefix}_',f'rk_{prefix}_')):
            raise RuntimeError('Configure a matching Stripe secret/restricted key.')
        if not os.getenv('STRIPE_PRICE_ID','').startswith('price_') or not os.getenv('STRIPE_WEBHOOK_SECRET','').startswith('whsec_'):
            raise RuntimeError('Configure Stripe Price ID and endpoint signing secret.')
    if mode=='live':
        if os.getenv('ENABLE_LIVE_PAYMENTS')!='1' or os.getenv('PERSISTENT_STORAGE_CONFIRMED')!='1' or not os.getenv('DATA_DIR') or not url.startswith('https://'):
            raise RuntimeError('Live mode requires explicitly confirmed persistent storage, DATA_DIR, HTTPS and ENABLE_LIVE_PAYMENTS=1.')
        if os.getenv('ALLOW_REGISTRATION','0') not in ('0','1'):
            raise RuntimeError('Set ALLOW_REGISTRATION explicitly to 0 or 1.')
    return mode

def bind_database_mode(c,mode):
    """Prevent sandbox/live Stripe customer mappings from being mixed."""
    c.execute('CREATE TABLE IF NOT EXISTS deployment_settings (key TEXT PRIMARY KEY,value TEXT NOT NULL)')
    existing=c.execute("SELECT value FROM deployment_settings WHERE key='billing_mode'").fetchone()
    if existing:
        prev=existing[0]
        if prev!=mode and not (prev=='demo' and mode=='sandbox'):
            raise RuntimeError('Billing mode mismatch. Use a fresh persistent DATA_DIR for live or another Stripe environment.')
    elif mode=='live' and c.execute('SELECT COUNT(*) FROM companies').fetchone()[0]:
        raise RuntimeError('Live mode cannot reuse an unclassified legacy database. Use a fresh production DATA_DIR.')
    c.execute("INSERT INTO deployment_settings VALUES('billing_mode',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",(mode,))

def secure_cookie(request):
    return public_url().startswith('https://') or request.url.scheme=='https'
