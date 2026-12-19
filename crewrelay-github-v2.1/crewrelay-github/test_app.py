import os,tempfile,unittest
os.environ['DATA_DIR']=tempfile.mkdtemp()
from fastapi.testclient import TestClient
from app import app
class Flow(unittest.TestCase):
 def test_workflow(self):
  c=TestClient(app)
  def post(p,d,h=None,status=200):
   r=c.post('/api'+p,json=d,headers=h or {}); self.assertEqual(r.status_code,status,r.text); return r.json()
  def login(email): return {'Authorization':'Bearer '+post('/login',{'email':email,'password':'Testing123456!'})['token']}
  for n in ['a','b']: post('/register',dict(company=n,name=n,email=n+'@test.local',password='Testing123456!'))
  a=login('a@test.local'); b=login('b@test.local'); t=post('/team',dict(name='Tech',email='t@test.local',password='Testing123456!'),a)['id']; tech=login('t@test.local')
  cust=post('/customers',dict(name='Example',address='Example road'),a)['id']; j=post('/jobs',dict(customer=cust,title='Furnace',type='Installation'),a)['id']; p=f'/jobs/{j}'
  post(p+'/dispatch',dict(tech=t,scheduled='2026-12-18T08:00'),tech,403)
  self.assertEqual(c.get('/api/jobs',headers=b).json(),[]); self.assertEqual(c.get('/api'+p,headers=b).status_code,404)
  self.assertNotIn('customer_info',c.get('/api'+p,headers=tech).json())
  post(p+'/dispatch',dict(tech=t,scheduled='2026-12-18T08:00'),a)
  d=c.get('/api'+p,headers=tech).json(); self.assertTrue(d['editable']); ids=[x['id'] for x in d['tasks']]
  post(p+'/work',dict(status='In progress',notes='Work',done=ids,version=d['version']),tech)
  d=c.get('/api'+p,headers=tech).json(); post(p+'/work',dict(status='Completed',notes='',done=ids,version=d['version']),tech,400)
  post(p+'/equipment',dict(manufacturer='Example',model='M1',serial='S1'),tech)
  import base64
  png='iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+jR1sAAAAASUVORK5CYII='
  post(p+'/signature',dict(signer='Example',image='data:image/png;base64,'+png),tech)
  r=c.post('/api'+p+'/attachments',headers=tech,files={'file':('test.png',base64.b64decode(png),'image/png')}); self.assertEqual(r.status_code,200,r.text)
  d=c.get('/api'+p,headers=tech).json(); aid=d['attachments'][0]['id']; self.assertEqual(c.get('/api/attachments/'+str(aid),headers=b).status_code,404)
  post(p+'/work',dict(status='Completed',notes='Done',done=ids,version=d['version']),tech)
  d=c.get('/api'+p,headers=a).json(); post(p+'/work',dict(status='Closed',review='Reviewed',notes='Done',done=ids,version=d['version']),a)
  self.assertEqual(c.get('/api'+p,headers=a).json()['status'],'Closed'); self.assertEqual(c.get('/').status_code,200)
  pdf=c.get('/api/ops/'+str(j)+'/report',headers=a); self.assertEqual(pdf.status_code,200,pdf.text[:200]); self.assertTrue(pdf.content.startswith(b'%PDF'))
  self.assertEqual(c.get('/api/ops/'+str(j)+'/report',headers=b).status_code,404)
if __name__=='__main__': unittest.main()
