import test_app
from test_app import TestClient,app
import unittest
class Operations(unittest.TestCase):
 def test_operations(self):
  c=TestClient(app)
  def post(p,d,h={},status=200):
   r=c.post('/api'+p,json=d,headers=h); self.assertEqual(r.status_code,status,r.text); return r.json()
  def account(n):
   post('/register',dict(company=n,name=n,email=n+'@ops.test',password='Testing123456!')); return login(n)
  def login(n): return {'Authorization':'Bearer '+post('/login',dict(email=n+'@ops.test',password='Testing123456!'))['token']}
  a=account('ops'); b=account('other'); t=post('/team',dict(name='Installer',email='installer@ops.test',password='Testing123456!'),a)['id']; h=login('installer'); cust=post('/customers',dict(name='Customer',address='Road'),a)['id']; j=post('/jobs',dict(customer=cust,tech=t,title='Heat pump',type='Installation'),a)['id']; p=f'/ops/{j}'
  self.assertIn(c.post('/api'+p+'/helpers',json={'ids':[t]},headers=a).status_code,(404,405))
  self.assertNotIn('helpers',c.get('/api'+p,headers=h).json())
  post(p+'/record',{'kind':'commissioning','body':'Voltage: 120 V'},h); post(p+'/parts',{'name':'Pipe','quantity':2},h); post(p+'/asset',{'serial':'ABC','event':'Repair','warranty':'2028'},h); post(p+'/clock/in',{},h); post(p+'/clock/out',{},h); post('/announcements',{'body':'Notice'},a); self.assertEqual(c.get('/api'+p,headers=b).status_code,404); r=c.get('/api'+p,headers=h); self.assertEqual(r.status_code,200,r.text); self.assertEqual(len(r.json()['parts']),1); self.assertEqual(len(c.get('/api/search?q=ABC',headers=h).json()),1)
