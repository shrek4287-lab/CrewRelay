"""v2.3 technician access and company-scoped synchronization."""
import test_app
from test_app import TestClient
from launch import app
from deployment import public_url
import unittest
from starlette.websockets import WebSocketDisconnect

class FieldTests(unittest.TestCase):
 def test_field(self):
  office=TestClient(app,base_url=public_url())
  browser=TestClient(app,base_url=public_url())
  origin={'Origin':public_url(),'X-CrewRelay-Session':'cookie'}
  pwd='ExampleOnlyTech123!'
  def post(c,path,data,code=200):
   r=c.post('/api/'+path,json=data,headers=origin)
   self.assertEqual(r.status_code,code,r.text);return r.json()
  login={'email':'owner@field.test','password':pwd}
  post(office,'register',dict(login,name='Owner',company='Example Office'))
  post(office,'login',dict(login,technician=True),401)
  post(office,'login',login)
  tech={'email':'worker@field.test','password':pwd}
  uid=post(office,'team',dict(tech,name='Installer',role='tech'))['id']
  post(browser,'login',dict(tech,technician=True))
  self.assertEqual(browser.get('/api/me').json()['role'],'tech')
  with self.assertRaises(WebSocketDisconnect):
   with browser.websocket_connect('/api/live',headers={'Origin':'https://wrong.example'}): pass
  with browser.websocket_connect('/api/live',headers={'Origin':public_url(),'Cookie':'crewrelay_session='+browser.cookies['crewrelay_session']}) as stream:
   initial=stream.receive_json()
   self.assertEqual(initial,{'uid':uid,'revision':0})
   customer=post(office,'customers',{'name':'Example Home','address':'Fixture Rd','phone':'555-0100'})['id']
   i=post(office,'jobs',dict(customer=customer,tech=uid,title='Furnace',type='Installation'))['id']
   received=stream.receive_json()
   self.assertGreater(received['revision'],initial['revision'])
   self.assertEqual(browser.get('/api/jobs').json()[0]['address'],'Fixture Rd')
   path='jobs/'+str(i)
   work=dict(status='En route',done=[],notes='Driving to site',version=0)
   post(browser,path+'/work',work)
   self.assertGreater(stream.receive_json()['revision'],received['revision'])
   self.assertEqual(office.get('/api/'+path).json()['notes'],work['notes'])
   post(office,path+'/work',work,409)
   post(browser,path+'/dispatch',dict(tech=None),403)
   start=f'ops/{i}/clock/start'
   post(browser,start,{},409)
   current=browser.get('/api/'+path).json()
   post(browser,path+'/work',dict(work,status='On site',version=current['version']))
   post(browser,start,{})
   post(browser,start,{},409)
   running=office.get('/api/'+path).json()
   self.assertEqual((running['status'],running['notes']),('In progress',work['notes']))
   self.assertTrue(browser.get('/api/jobs').json()[0]['my_open_clock'])
   dispatch=office.get('/api/jobs').json()[0]
   self.assertEqual(dispatch['phone'],'555-0100')
   self.assertEqual(dispatch['technician'],'Installer')
   self.assertTrue(dispatch['clock_start'])
   self.assertEqual(dispatch['latest_action'],'Clock in')
   self.assertTrue(dispatch['updated'])
   self.assertNotIn('phone',browser.get('/api/jobs').json()[0])
   self.assertNotIn('clock_start',browser.get('/api/jobs').json()[0])
   public=TestClient(app).get('/api/public-checklists').json()
   self.assertEqual(len(public),128)
   for spec in public.values(): self.assertEqual(set(spec),{'name','tasks'})
   self.assertNotIn('Fixture Rd',str(public))
   post(office,path+'/dispatch',dict(tech=None),409)
   post(browser,f'ops/{i}/clock/out',{})
   post(office,path+'/dispatch',dict(tech=None))
   self.assertIsNone(browser.get('/api/jobs').json()[0]['address'])
   post(browser,path+'/work',work,403)
   post(office,path+'/dispatch',dict(tech=uid))
   self.assertEqual(browser.get('/api/jobs').json()[0]['address'],'Fixture Rd')
   post(office,'team/'+str(uid)+'/revoke',{})
   self.assertEqual(browser.get('/api/revision').status_code,401)
   with self.assertRaises(WebSocketDisconnect):
    for _ in range(3):stream.receive_json()
