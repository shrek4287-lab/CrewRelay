"""v2.2 recovery, photo archive, migration and map auth checks; no external emails."""
import os, time, base64, unittest
from unittest.mock import patch
import test_app
from test_app import TestClient
from launch import app
from app import db, tokenhash

PASSWORD='TestingUpdate1234!'
NEW='ResetTesting1234!'
PNG=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR1sAAAAASUVORK5CYII=')
class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.c=TestClient(app)
    def post(self,path,data=None,h=None,code=200):
        r=self.c.post('/api'+path,json=data or {},headers=h or {})
        self.assertEqual(r.status_code,code,r.text)
        return r.json()
    def register(self,email):
        self.post('/register',{'company':'v2.2 fixture','name':'Owner','email':email,'password':PASSWORD})
        return self.login(email)
    def login(self,email,password=PASSWORD):
        return {'Authorization':'Bearer '+self.post('/login',{'email':email,'password':password})['token']}
    def test_reset_state_and_reuse(self):
        email='recovery@v22.test'
        auth=self.register(email)
        second=self.login(email)
        with patch('launch.email_ready',return_value=True),patch('launch.send') as send:
            self.assertEqual(self.post('/account-link/reset',{'email':'unknown@v22.test'}),{'ok':True})
            self.assertEqual(send.call_count,0)
            self.post('/account-link/reset',{'email':email.upper()})
            self.assertEqual(send.call_count,1)
            receiver,subject,body=send.call_args.args
            self.assertEqual(receiver,email);self.assertIn('Reset your CrewRelay password',subject)
            token=body.split('#reset=')[1].split()[0]
            self.assertIn('30 minutes',body)
            with db() as con:
                row=con.execute('SELECT * FROM account_links WHERE token=?',(tokenhash(token),)).fetchone()
                self.assertIsNotNone(row)
                self.assertNotEqual(row['token'],token)
                self.assertTrue(1700<row['expires']-time.time()<=1800)
            self.post('/account-link/reset',{'email':email}); self.assertEqual(send.call_count,1)
            self.post('/redeem/reset',{'token':token,'new':'short'},code=400)
            self.post('/redeem/reset',{'token':token,'new':NEW})
            self.post('/redeem/reset',{'token':token,'new':PASSWORD},code=400)
            for h in (auth,second):
                self.assertEqual(self.c.get('/api/me',headers=h).status_code,401)
            self.post('/login',{'email':email,'password':PASSWORD},code=401)
            self.assertEqual(self.c.get('/api/me',headers=self.login(email,NEW)).status_code,200)
    def test_reset_expiry_revocation_provider_failure(self):
        auth=self.register('expire@v22.test')
        uid=self.c.get('/api/me',headers=auth).json()['id']
        with db() as con:
            con.execute("INSERT INTO account_links VALUES(?,?,?,?)",(tokenhash('expired-fixture'),uid,'reset',int(time.time())-1))
        self.post('/redeem/reset',{'token':'expired-fixture','new':NEW},code=400)
        with patch('launch.email_ready',return_value=True),patch('launch.send',side_effect=RuntimeError('fixture failure')) as send:
            self.assertEqual(self.post('/account-link/reset',{'email':'expire@v22.test'}),{'ok':True})
            self.assertEqual(send.call_count,1)
            with db() as con: self.assertIsNone(con.execute("SELECT 1 FROM account_links WHERE uid=? AND kind='reset'",(uid,)).fetchone())
            # Disable this employee; existing reset link must not allow reactivation.
            t=self.post('/team',{'name':'Employee','email':'disabled@v22.test','password':PASSWORD},auth)['id']
            with db() as con:con.execute("INSERT INTO account_links VALUES(?,?,?,?)",(tokenhash('valid-fixture'),t,'reset',int(time.time())+1800))
            self.post('/team/'+str(t)+'/revoke',{},auth)
            self.post('/redeem/reset',{'token':'valid-fixture','new':NEW},code=400)
            self.post('/account-link/reset',{'email':'disabled@v22.test'})
            self.assertEqual(send.call_count,1)
        with patch('launch.email_ready',return_value=False):
            self.post('/account-link/reset',{'email':'expire@v22.test'},code=503)
        # Reject cross-origin requests even to public recovery endpoints.
        with patch('launch.email_ready',return_value=True):
            self.post('/account-link/reset',{'email':'expire@v22.test'},{'Origin':'https://evil.test'},403)
    def test_email_provider_resend(self):
        from email_delivery import send,email_ready
        with patch.dict(os.environ,{'EMAIL_PROVIDER':'resend','EMAIL_FROM':'CrewRelay <accounts@example.test>','RESEND_API_KEY':'fixture'},clear=False),patch('email_delivery.httpx.Client') as client:
            self.assertTrue(email_ready())
            response=client.return_value.__enter__.return_value.post.return_value
            response.json.return_value={'id':'message-fixture'}
            send('user@example.test','Reset','Fixture')
            args,kw=client.return_value.__enter__.return_value.post.call_args
            self.assertEqual(args[0],'https://api.resend.com/emails')
            self.assertEqual(kw['json']['to'],['user@example.test'])
            self.assertEqual(kw['json']['text'],'Fixture')
    def test_customer_history_and_map_access(self):
        owner=self.register('archive@v22.test');other=self.register('outside@v22.test')
        lead=self.post('/team',{'name':'Lead','email':'lead@v22.test','password':PASSWORD},owner)['id']
        oldlead=self.post('/team',{'name':'Previous worker','email':'previous@v22.test','password':PASSWORD},owner)['id']
        unassigned=self.post('/team',{'name':'Other employee','email':'unassigned@v22.test','password':PASSWORD},owner)['id']
        lh=self.login('lead@v22.test');ph=self.login('previous@v22.test');uh=self.login('unassigned@v22.test')
        cust=self.post('/customers',{'name':'Sample','address':'100 Example Road, London, ON'},owner)['id']
        j1=self.post('/jobs',{'customer':cust,'title':'Past installation','type':'Installation','tech':oldlead,'scheduled':'2026-01-01T08:00'},owner)['id']
        j2=self.post('/jobs',{'customer':cust,'title':'Current service','type':'Service','tech':lead,'scheduled':'2026-12-01T08:00'},owner)['id']
        for job,h,name,share in [(j1,ph,'historical-private.png',False),(j1,ph,'historical-shared.png',True),(j2,lh,'current.png',False)]:
            r=self.c.post('/api/jobs/'+str(job)+'/attachments',headers=h,data={'share':str(share).lower()},files={'file':(name,PNG,'image/png')})
            self.assertEqual(r.status_code,200,r.text)
        old=self.c.get('/api/jobs/'+str(j1),headers=owner).json()['attachments'][0]['id']
        # Simulate legacy timestamp after additive migration; all bytes remain accessible.
        with db() as con: con.execute("UPDATE attachments SET created_at='' WHERE id=?",(old,))
        path='/api/customers/'+str(cust)+'/files'
        response=self.c.get(path,headers=owner); self.assertEqual(response.status_code,200,response.text)
        records=response.json(); self.assertEqual([j['id'] for j in records['jobs']],[j2,j1])
        self.assertEqual(sum(j['photo_count'] for j in records['jobs']),3)
        self.assertTrue(any(f['created_at']=='' for g in records['jobs'] for f in g['files']))
        self.assertTrue(any(f['created_at'] for g in records['jobs'] for f in g['files']))
        tech=self.c.get(path,headers=lh).json()
        self.assertEqual({f['name'] for j in tech['jobs'] for f in j['files']},{'current.png','historical-shared.png'})
        self.assertEqual(self.c.get(path,headers=uh).status_code,404)
        self.assertEqual(self.c.get(path,headers=other).status_code,404)
        self.assertEqual(self.c.get(path).status_code,401)
        self.assertEqual(self.c.get('/api/attachments/'+str(old)+'?preview=1',headers=lh).status_code,403)
        img=self.c.get('/api/attachments/'+str(old)+'?preview=1',headers=owner)
        self.assertEqual(img.content,PNG);self.assertIn('inline',img.headers['content-disposition'])
        self.assertIn('attachment',self.c.get('/api/attachments/'+str(old),headers=owner).headers['content-disposition'])
        self.assertEqual(self.c.get('/api/maps/config').status_code,401)
        with patch.dict(os.environ,{'MAPS_EMBED_API_KEY':'browser-fixture'}):
            self.assertEqual(self.c.get('/api/maps/config',headers=lh).json(),{'embed_key':'browser-fixture'})
        self.assertIn('frame-src https://www.google.com',self.c.get('/app.html').headers['content-security-policy'])
        self.assertEqual(next(j for j in self.c.get('/api/jobs',headers=lh).json() if j['id']==j2)['customer_id'],cust)
        self.assertTrue(all(j['customer_id'] is None for j in self.c.get('/api/jobs',headers=uh).json()))
        with db() as con:
            con.execute("UPDATE jobs SET status='Closed',notes='private' WHERE id=?",(j1,))
            con.execute("INSERT INTO equipment(job,manufacturer,model,serial) VALUES(?,?,?,?)",(j1,'Fixture','Model1','S123'))
        permit=f'/api/attachments/{old}/history'
        image=f'/api/attachments/{old}?preview=1'
        def allow(h,visible=True):
            return self.c.post(permit,json={'visible':visible},headers=h).status_code
        self.assertEqual(allow(lh),403)
        self.assertEqual(allow(other),404)
        self.assertEqual(allow(owner),200)
        earlier=self.c.get(path,headers=lh).json()['jobs'][1]
        self.assertEqual(earlier['equipment'][0]['serial'],'S123')
        self.assertNotIn('notes',earlier)
        self.assertEqual(earlier['photo_count'],2)
        self.assertEqual(self.c.get(image,headers=lh).content,PNG)
        self.assertEqual(self.c.get(image,headers=uh).status_code,403)
        self.assertEqual(allow(owner,False),200)
        self.assertEqual(self.c.get(image,headers=lh).status_code,403)
        self.assertEqual(allow(owner),200)
        with db() as con:con.execute("UPDATE jobs SET tech=NULL WHERE id=?",(j2,))
        self.assertEqual(self.c.get(image,headers=lh).status_code,403)
        self.assertEqual(self.c.get(path,headers=lh).status_code,404)
        # Pagination preserves newer and older work without duplicate records.
        for n in range(20): self.post('/jobs',{'customer':cust,'title':'Additional job '+str(n),'type':'Service'},owner)
        first=self.c.get(path,headers=owner).json()
        self.assertEqual(len(first['jobs']),20);self.assertIsNotNone(first['next_before_id'])
        second=self.c.get(path+'?before_id='+str(first['next_before_id']),headers=owner).json()
        self.assertEqual([j['id'] for j in second['jobs']],[j2,j1])
