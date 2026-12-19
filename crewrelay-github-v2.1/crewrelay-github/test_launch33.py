import base64, unittest
import test_app
from test_app import TestClient
from launch import app
from app import db

class Pilot(unittest.TestCase):
 def setUp(self):
  self.c=TestClient(app,client=('192.0.2.33',4000))
  def identity(name,office=None):
   credentials=dict(email=name+self._testMethodName+'@fixture.local',password='Validation12345!')
   if office:
    self.t=self.post('team',dict(credentials,name=name),office)['id']
   else:self.post('register',dict(credentials,name=name,company='Example'))
   return {'Authorization':'Bearer '+self.post('login',credentials)['token']}
  self.a=identity('Office')
  self.b=identity('Tech',self.a)
  self.customer=self.post('customers',dict(name='Demo',address='Example St'),self.a)['id']
  self.new=dict(type='Maintenance',checklist='furnace_maintenance',tech=self.t,customer=self.customer,title='Furnace',scheduled='2026-12-21T09:00')
  self.i=self.post('jobs',self.new,self.a)['id']
  self.p=f'jobs/{self.i}'
  self.img='iVBORw0KGgoAAAANSUhEUgAAAAoAAAAKCAIAAAACUFjqAAAAFElEQVR4nGNkYGhgwA2Y8MiNYGkAptIAlCPip6wAAAAASUVORK5CYII='
 def post(self,path,d,h=None,status=200):
  r=self.c.post('/api/'+path,json=d,headers=h or {})
  self.assertEqual(r.status_code,status,r.text[:180]);return r.json()
 def get(self,path=None,h=None):
  r=self.c.get('/api/'+(path or self.p),headers=h or self.a)
  self.assertEqual(r.status_code,200,r.text[:180]);return r.json()
 def work(self,state,code=200,h=None,**kw):
  j=self.get()
  return self.post(self.p+'/work',dict(status=state,version=j['version'],notes='Example',done=[x['id'] for x in j['tasks']],**kw),h or self.b,code)
 def sign(self):
  self.post(self.p+'/signature',dict(signer='Example',image='data:image/png;base64,'+self.img),self.b)
 def test_calendar(self):
  self.post('jobs',dict(self.new,scheduled='2026-12-21T09:59'),self.a,409)
  self.post('jobs',dict(self.new,scheduled_end='2026-12-21T08:00'),self.a,400)
  other=self.post('jobs',dict(self.new,scheduled='2026-12-21T10:00'),self.a)['id']
  self.post(f'jobs/{other}/dispatch',dict(tech=self.t,scheduled='2026-12-21T08:30'),self.a,409)
  self.post(f'jobs/{other}/dispatch',dict(tech=self.t,scheduled='2026-12-21T12:30',version=999),self.a,409)
  self.assertEqual(len(self.get('jobs')),2)
 def test_retry(self):
  self.assertNotEqual(self.get('device-key')['key'],self.get('device-key',self.b)['key'])
  self.work('Assigned',403,actor=self.t+1)
  self.work('Assigned',400,exceptions={'0':' '})
  version=self.get()['version']
  self.work('In progress',sync_id='retry1',actor=self.t,exceptions={'2':'Not in scope'})
  self.post(self.p+'/work',dict(status='In progress',version=version,done=[],notes='Example',sync_id='retry1'),self.b)
  self.post(self.p+'/work',dict(status='Assigned',version=version,done=[],notes='stale'),self.b,409)
  self.assertEqual(self.get()['version'],version+1)
  self.assertEqual(self.get()['exceptions']['2'],'Not in scope')
  for _ in range(2):
   r=self.c.post('/api/'+self.p+'/attachments',data={'actor':self.t,'section_key':'1','sync_id':'retry2'},headers=self.b,files={'file':('co.png',base64.b64decode(self.img),'image/png')})
   self.assertEqual(r.status_code,200,r.text)
  self.assertEqual(len(self.get()['attachments']),1)
 def test_return(self):
  self.work('In progress',exceptions={'2':'Not applicable'})
  self.sign()
  self.work('Completed')
  self.work('Closed',409,self.a)
  d=dict(version=self.get()['version'],reason='Missing rating plate')
  self.post(self.p+'/return',d,self.b,403)
  self.post(self.p+'/return',d,self.a)
  self.post(self.p+'/return',d,self.a,409)
  self.assertFalse(self.get()['signature'])
  self.assertEqual(self.get()['status'],'On hold')
  self.assertEqual(self.get(h=self.b)['correction'],d['reason'])
  self.work('In progress')
  self.work('Completed',400)
  self.sign()
  self.work('Completed')
  self.work('Closed',h=self.a,review='Reviewed onsite')
  self.assertEqual(len(self.get()['reviews']),2)
  self.assertNotIn('reviews',self.get(h=self.b))
  self.assertEqual(self.get('invoices')[0]['id'],self.i)
  self.assertTrue(self.c.get(f'/api/ops/{self.i}/report',headers=self.a).content.startswith(b'%PDF'))
  with db() as c:self.assertIn(self.img,c.execute('SELECT signed_copy FROM job_reviews WHERE job=? AND decision=?',(self.i,'returned')).fetchone()[0])

 def test_does_not_apply(self):
  j=self.get()
  self.assertEqual(len(j['tasks']),20)
  ids=[t['id'] for t in j['tasks']]
  self.work('In progress')
  self.sign()
  def complete(done,exceptions,status):
   self.post(self.p+'/work',dict(version=self.get()['version'],status='Completed',notes='',done=done,exceptions=exceptions),self.b,status)
  complete(ids[1:],{},400)
  complete(ids[1:],{'90':'Does not apply'},400)
  complete(ids[1:],{'0':'Does not apply'},200)
  j=self.get()
  self.assertTrue(j['tasks'][0]['skipped'])
  self.assertFalse(j['tasks'][1]['skipped'])
  self.assertEqual(self.get('jobs')[0]['progress'],100)
  self.assertTrue(self.c.get(f'/api/ops/{self.i}/report',headers=self.a).content.startswith(b'%PDF'))

 def test_generic_skip_undo(self):
  n=self.post('jobs',dict(self.new,scheduled='',type='Service',checklist='service'),self.a)['id']
  self.p='jobs/'+str(n)
  tasks=self.get()['tasks']
  key='task:'+str(tasks[0]['id'])
  def change(ex):
   self.post(self.p+'/work',dict(version=self.get()['version'],status='In progress',notes='',done=[],exceptions=ex),self.b)
  change({key:'Does not apply'})
  self.assertTrue(self.get()['tasks'][0]['skipped'])
  change({})
  self.assertFalse(self.get()['tasks'][0]['done'])
