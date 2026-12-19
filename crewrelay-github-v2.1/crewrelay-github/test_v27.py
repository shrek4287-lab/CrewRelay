import unittest
import test_app
from test_app import TestClient
from launch import app

class Templates(unittest.TestCase):
 def test_snapshots(self):
  c=TestClient(app)
  def post(p,d,h=None,status=200):
   r=c.post('/api/'+p,json=d,headers=h or {})
   self.assertEqual(r.status_code,status,r.text)
   return r.json()
  creds=dict(email='dispatcher@check.test',password='FictionalPassword123!')
  post('register',dict(creds,name='Owner',company='Checklist sample'))
  h={'Authorization':'Bearer '+post('login',creds)['token']}
  cust=post('customers',dict(name='Sample',address='1 Example St'),h)['id']
  catalog=c.get('/api/checklists',headers=h).json()
  self.assertEqual(len(catalog),128)
  self.assertNotIn('gas pressure',str(catalog['ac']['fields']))
  self.assertIn('Subcooling',str(catalog['ac']['fields']))
  self.assertIn('Temperature rise',str(catalog['furnace']['fields']))
  self.assertIn('fault',str(catalog['service']['fields']))
  for k,spec in catalog.items():
   data=dict(title='Test',customer=cust,type=spec['kind'],checklist=k)
   if k=='service':del data['checklist']
   key=post('jobs',data,h)['id']
   job=c.get('/api/jobs/'+str(key),headers=h).json()
   self.assertEqual(job['checklist_name'],spec['name'])
   self.assertEqual(job['reading_fields'],spec['fields'])
   self.assertEqual([{'label':t['label'],'phase':t['phase']} for t in job['tasks']],spec['tasks'])
  for k in ['furnace','invalid']:
   post('jobs',dict(customer=cust,title='Mismatch',checklist=k,type='Service'),h,400)
  self.assertEqual(len(c.get('/api/jobs',headers=h).json()),len(catalog))
