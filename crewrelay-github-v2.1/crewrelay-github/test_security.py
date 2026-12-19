"""Test account, browser session, privacy, and launch gates without real payments."""
import os, unittest, base64, json, time, hashlib, hmac, importlib.util, sqlite3
from unittest.mock import patch
import test_app
from test_app import TestClient
from launch import app
from deployment import validate_settings,bind_database_mode
from app import db

PASSWORD='TestingSecurity123!'
PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAIAAAACCAIAAAD91JpzAAAAFklEQVR4nGNkYPjPwMDAxMDAwMDAAAALHwEDmIWXfgAAAABJRU5ErkJggg==')
class SecurityTests(unittest.TestCase):
    def test_company_and_photo_permissions(self):
        c=TestClient(app)
        def post(path,data=None,auth=None,status=200):
            r=c.post('/api'+path,json=data or {},headers=auth or {}); self.assertEqual(r.status_code,status,r.text); return r.json()
        def login(e):return {'Authorization':'Bearer '+post('/login',{'email':e,'password':PASSWORD})['token']}
        post('/register',{'company':'Security Example','name':'Owner','email':'owner@security.test','password':PASSWORD})
        owner=login('owner@security.test')
        self.assertTrue(c.get('/api/me',headers=owner).json()['is_owner'])
        office_id=post('/team',{'name':'Dispatcher','email':'office@security.test','password':PASSWORD,'role':'office'},owner)['id']
        t1=post('/team',{'name':'Lead','email':'lead@security.test','password':PASSWORD},owner)['id']
        t2=post('/team',{'name':'Other','email':'other@security.test','password':PASSWORD},owner)['id']
        office,lead,other=login('office@security.test'),login('lead@security.test'),login('other@security.test')
        post('/team',{'name':'No','email':'no@security.test','password':PASSWORD},office,403)
        post('/billing/checkout',{},office,403)
        cust=post('/customers',{'name':'Fictional Home','address':'Sample Road'},office)['id']
        job=post('/jobs',{'customer':cust,'title':'Demo Service','type':'Service','tech':t1},office)['id']
        path=f'/api/jobs/{job}'
        r=c.post(path+'/attachments',headers=lead,files={'file':('private.png',PNG,'image/png')});self.assertEqual(r.status_code,200,r.text)
        aid=c.get(path,headers=lead).json()['attachments'][0]['id']
        self.assertEqual(c.get('/api/attachments/'+str(aid),headers=other).status_code,403)
        self.assertIsNone(c.get('/api/jobs',headers=other).json()[0]['photo_id'])
        r=c.post(path+'/attachments',headers=lead,data={'share':'true'},files={'file':('shared.png',PNG,'image/png')});self.assertEqual(r.status_code,200,r.text)
        shared=c.get('/api/jobs',headers=other).json()[0]['photo_id']
        self.assertNotEqual(shared,aid);self.assertEqual(c.get('/api/attachments/'+str(shared),headers=other).status_code,200)
        r=c.post(path+'/attachments',headers=lead,data={'share':'true'},files={'file':('private.pdf',b'%PDF-1.4 sample','application/pdf')});self.assertEqual(r.status_code,200,r.text)
        self.assertEqual(len(c.get(path,headers=other).json()['attachments']),1)
        # Office references stay private even when a job has public crew photos.
        def reference(auth,raw=PNG,share='false'):
            return c.post(path+'/attachments',headers=auth,data={'caption':'Check left clearance','reference':'true','share':share},files={'file':('old.png',raw,'image/png')})
        self.assertEqual(reference(lead).status_code,403)
        self.assertEqual(reference(office,share='true').status_code,400)
        self.assertEqual(reference(office,b'%PDF-1.4').status_code,400)
        self.assertEqual(reference(office,PNG[:16]).status_code,400)
        before=c.get(path,headers=lead).json()['revision']
        res=reference(office)
        self.assertEqual(res.status_code,200,res.text)
        detail=c.get(path,headers=lead).json()
        self.assertGreater(detail['revision'],before)
        ref=next(a for a in detail['attachments'] if a['office_note'] is not None)
        self.assertEqual(ref['office_note'],'Check left clearance')
        url='/api/attachments/'+str(ref['id'])+'?preview=1'
        self.assertEqual(c.get(url,headers=lead).content,PNG)
        self.assertEqual(c.get(url,headers=other).status_code,403)
        self.assertEqual(c.get('/api/jobs',headers=other).json()[0]['office_photos'],0)
        self.assertNotIn('Check left clearance',c.get(path,headers=other).text)
        self.assertIn('Check left clearance',c.get(f'/api/customers/{cust}/files',headers=lead).text)
        # Legacy extra assignments cannot read private data or write to jobs.
        with db() as conn:
            conn.execute('CREATE TABLE IF NOT EXISTS helpers(job INTEGER,uid INTEGER,PRIMARY KEY(job,uid))')
            conn.execute('INSERT INTO helpers VALUES(?,?)',(job,t2))
            conn.execute('INSERT INTO labor(job,uid) VALUES(?,?)',(job,t2))
        self.assertEqual(c.get(url,headers=other).status_code,403)
        self.assertFalse(c.get(path,headers=other).json()['editable'])
        self.assertNotIn('records',c.get(f'/api/ops/{job}',headers=other).json())
        self.assertTrue(c.get('/api/jobs',headers=other).json()[0]['my_open_clock'])
        post(f'/ops/{job}/clock/out',{},other)
        post(f'/ops/{job}/clock/in',{},other,403)
        self.assertFalse(c.get('/api/jobs',headers=other).json()[0]['my_open_clock'])
        post(f'/jobs/{job}/dispatch',{'tech':t2},office)
        self.assertEqual(c.get(url,headers=lead).status_code,403)
        self.assertEqual(c.get(url,headers=other).content,PNG)
        self.assertEqual(c.get('/api/jobs',headers=other).json()[0]['office_photos'],1)
        post(f'/jobs/{job}/dispatch',{'tech':t1},office)
        self.assertEqual(c.get(url,headers=other).status_code,403)
        post('/team/'+str(t2)+'/revoke',{},owner)
        self.assertEqual(c.get('/api/me',headers=other).status_code,401)
        post('/login',{'email':'other@security.test','password':PASSWORD},status=401)
        post('/team/'+str(office_id)+'/revoke',{},owner)
        self.assertEqual(c.get('/api/me',headers=office).status_code,401)
    def test_cookie_and_csrf(self):
        with patch.dict(os.environ,{'PUBLIC_URL':'https://crewrelay.example.test'}):
            c=TestClient(app,base_url='https://crewrelay.example.test')
            self.assertEqual(c.post('/api/register',json={'company':'Cookie Example','name':'Owner','email':'cookie@security.test','password':PASSWORD}).status_code,200)
            p={'email':'cookie@security.test','password':PASSWORD}
            h={'X-CrewRelay-Session':'cookie','Origin':'https://crewrelay.example.test'}
            r=c.post('/api/login',json=p,headers=h);self.assertEqual(r.status_code,200,r.text)
            self.assertFalse('token' in r.json());self.assertIn('HttpOnly',r.headers['set-cookie']);self.assertIn('Secure',r.headers['set-cookie'])
            self.assertEqual(c.get('/api/me').status_code,200)
            self.assertEqual(c.post('/api/customers',json={'name':'Fake','address':'Fake Road'},headers={'Origin':'https://evil.example'}).status_code,403)
            self.assertEqual(c.post('/api/customers',json={'name':'Sample','address':'Example Road'},headers=h).status_code,200)
            self.assertEqual(c.post('/api/customers',content=b'x'*(1024*1024+1),headers=h).status_code,413)
            self.assertEqual(c.post('/api/logout',json={},headers=h).status_code,200)
            self.assertEqual(c.get('/api/me').status_code,401)
    def test_live_safety(self):
        env={'BILLING_MODE':'live','PUBLIC_URL':'https://crewrelay.example.test','STRIPE_SECRET_KEY':'sk_test_fixture','STRIPE_PRICE_ID':'price_fixture','STRIPE_WEBHOOK_SECRET':'whsec_fixture'}
        with patch.dict(os.environ,env,clear=True):
            with self.assertRaises(RuntimeError): validate_settings()
        with patch.dict(os.environ,{**env,'STRIPE_SECRET_KEY':'sk_live_fixture'},clear=True):
            with self.assertRaises(RuntimeError): validate_settings()
        with patch.dict(os.environ,{**env,'STRIPE_SECRET_KEY':'sk_live_fixture','ENABLE_LIVE_PAYMENTS':'1','PERSISTENT_STORAGE_CONFIRMED':'1','DATA_DIR':'/var/data','ALLOW_REGISTRATION':'0'},clear=True):
            self.assertEqual(validate_settings(),'live')
        con=sqlite3.connect(':memory:');con.execute('CREATE TABLE companies(id INTEGER PRIMARY KEY)')
        bind_database_mode(con,'demo');bind_database_mode(con,'sandbox')
        with self.assertRaises(RuntimeError):bind_database_mode(con,'live')
    @unittest.skipUnless(importlib.util.find_spec('stripe'),'Stripe SDK is installed by GitHub CI / deployment, not in this environment')
    def test_actual_stripe_signature(self):
        import stripe
        body=json.dumps({'id':'evt_security_fixture','object':'event','type':'ping','created':int(time.time()),'livemode':False,'data':{'object':{}}})
        ts=int(time.time()); secret='whsec_fixture_signature'
        sig=hmac.new(secret.encode(),f'{ts}.{body}'.encode(),hashlib.sha256).hexdigest()
        with patch.dict(os.environ,{'BILLING_MODE':'sandbox','STRIPE_WEBHOOK_SECRET':secret}),patch('launch.stripe_api',return_value=stripe):
            c=TestClient(app)
            self.assertEqual(c.post('/api/billing/webhook',content=body,headers={'Stripe-Signature':f't={ts},v1={sig}'}).status_code,200)
            self.assertEqual(c.post('/api/billing/webhook',content=body,headers={'Stripe-Signature':f't={ts},v1={"0"*64}'}).status_code,400)
