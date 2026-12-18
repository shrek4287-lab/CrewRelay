"""Billing behavior test using synthetic Stripe objects, no network or card data."""
import test_app
from test_app import TestClient
from unittest import TestCase
from unittest.mock import patch
from types import SimpleNamespace
import time, os
from launch import app
from app import db
import billing_state

class StripeFake:
    def __init__(self):
        self.sessions={}; self.subs=[]; self.customers=0; self.sessions_created=0; self.event=None
        self.Price=SimpleNamespace(retrieve=lambda *_: {'id':'price_demo','active':True,'currency':'cad','unit_amount':5000,'recurring':{'interval':'month','interval_count':1}})
        self.Customer=SimpleNamespace(create=self.customer)
        self.Subscription=SimpleNamespace(list=lambda **kw: SimpleNamespace(auto_paging_iter=lambda: iter([s for s in self.subs if s['customer']==kw['customer']])))
        self.checkout=SimpleNamespace(Session=SimpleNamespace(create=self.session,retrieve=lambda i:self.sessions[i]))
        self.billing_portal=SimpleNamespace(Session=SimpleNamespace(create=lambda **kw:{'url':'https://billing.stripe.com/test'}))
        self.Webhook=SimpleNamespace(construct_event=self.webhook)
    def customer(self,**kwargs):
        self.customers+=1; self.account=kwargs['metadata']['crewrelay_account']; return {'id':'cus_demo_'+str(self.customers)}
    def session(self,**kwargs):
        self.sessions_created+=1; i='cs_demo_'+str(self.sessions_created); self.sessions[i]={'id':i,'url':'https://checkout.stripe.com/test/'+i,'status':'open'}; return self.sessions[i]
    def webhook(self,body,signature,secret):
        if signature!='test-signature': raise ValueError('bad signature')
        return self.event
    def set_sub(self,customer,status='active'):
        self.subs=[{'id':'sub_demo','customer':customer,'metadata':{'crewrelay_account':self.account},'livemode':False,'status':status,'created':int(time.time()),'items':{'data':[{'price':{'id':'price_demo'},'quantity':1,'current_period_end':int(time.time())+86400}]}}]
        self.event={'type':'customer.subscription.updated','livemode':False,'data':{'object':{'customer':customer}}}

class BillingTests(TestCase):
    def test_subscription_and_readonly(self):
        c=TestClient(app); fake=StripeFake()
        def post(p,d=None,h=None,code=200):
            r=c.post('/api'+p,json=d or {},headers=h or {}); self.assertEqual(r.status_code,code,r.text); return r.json()
        with patch.dict(os.environ,{'BILLING_MODE':'sandbox','STRIPE_PRICE_ID':'price_demo','STRIPE_WEBHOOK_SECRET':'whsec_test'}),patch('launch.stripe_api',return_value=fake):
            post('/register',{'name':'Billing Office','company':'Billing Example','email':'billing@example.test','password':'BillingTest123!'})
            office={'Authorization':'Bearer '+post('/login',{'email':'billing@example.test','password':'BillingTest123!'})['token']}
            co=c.get('/api/me',headers=office).json()['company']
            self.assertEqual(c.get('/api/billing/status',headers=office).json()['access'],'trial')
            post('/team',{'name':'Worker','email':'billing-tech@example.test','password':'BillingTest123!'},office)
            tech={'Authorization':'Bearer '+post('/login',{'email':'billing-tech@example.test','password':'BillingTest123!'})['token']}
            post('/billing/checkout',{},tech,403)
            x=post('/billing/checkout',{},office); y=post('/billing/checkout',{},office); self.assertEqual(x,y); self.assertEqual(fake.sessions_created,1)
            # Expire trial; checkout redirects do not enable access.
            with db() as d:d.execute('UPDATE billing SET trial_end=0 WHERE company=?',(co,))
            post('/customers',{'name':'A','address':'B'},office,402)
            self.assertEqual(c.get('/api/jobs',headers=tech).status_code,200)
            self.assertEqual(c.get('/api/export',headers=office).status_code,200)
            self.assertEqual(c.get('/api/export',headers=tech).status_code,403)
            self.assertEqual(c.post('/api/billing/webhook',content=b'{}').status_code,400)
            fake.set_sub('cus_demo_1')
            def event():
                r=c.post('/api/billing/webhook',content=b'{}',headers={'stripe-signature':'test-signature'}); self.assertEqual(r.status_code,200,r.text)
            event();event()
            self.assertEqual(c.get('/api/billing/status',headers=office).json()['access'],'active')
            post('/customers',{'name':'Example','address':'Road'},office)
            post('/billing/checkout',{},office,409)
            self.assertIn('url',post('/billing/portal',{},office))
            fake.set_sub('cus_demo_1','past_due');event()
            self.assertEqual(c.get('/api/billing/status',headers=office).json()['access'],'grace')
            with db() as d:d.execute('UPDATE billing SET past_due_since=? WHERE company=?',(int(time.time())-8*86400,co))
            event();self.assertEqual(c.get('/api/billing/status',headers=office).json()['access'],'read_only')
            fake.set_sub('cus_demo_1','active');event()
            self.assertEqual(c.get('/api/billing/status',headers=office).json()['access'],'active')
            fake.set_sub('cus_demo_1','canceled');event()
            self.assertEqual(c.get('/api/billing/status',headers=office).json()['access'],'read_only')
            post('/customers',{'name':'A','address':'B'},office,402)
