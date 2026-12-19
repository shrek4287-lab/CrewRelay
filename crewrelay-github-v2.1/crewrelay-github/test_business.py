import unittest, os
from html.parser import HTMLParser
from urllib.parse import urlsplit
from unittest.mock import patch
import test_app
from launch import app
from test_app import TestClient

class Links(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.paths = []
        self.ids = set()
        self.feed(html)
    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.add(a['id'])
        for attr in ('href','src'):
            if attr in a:
                self.paths.append(a[attr])

class BusinessPages(unittest.TestCase):
    def test_pages(self):
        client=TestClient(app)
        docs={}
        pages=['/'+s+'.html' for s in ('privacy','terms','cancellation','retention','support')]
        for path in pages+['/','/beta.html','/app.html']:
            r=client.get(path)
            self.assertEqual(r.status_code,200,path)
            docs[path]=Links(r.text)
            for link in pages:self.assertIn(link,docs[path].paths,path)
        for path,doc in docs.items():
            for link in doc.paths:
                loc=urlsplit(link)
                if loc.scheme=='mailto':
                    self.assertEqual(loc.path,'shrek4287@gmail.com')
                elif not loc.scheme:
                    dest=loc.path or path
                    if loc.fragment:self.assertIn(loc.fragment,docs[dest].ids)
                    if dest not in docs:self.assertEqual(client.get(dest).status_code,200,dest)
        self.assertIn('unused subscription time',client.get('/cancellation.html').text)
        self.assertIn('billing errors',client.get('/cancellation.html').text)
    def test_contact(self):
        with patch.dict(os.environ,{'BUSINESS_NAME':'','SUPPORT_EMAIL':''}):
            conf=TestClient(app).get('/api/public-config').json()
            self.assertEqual(conf['business_name'],'CrewRelay')
            self.assertEqual(conf['support_email'],'shrek4287@gmail.com')
        with patch.dict(os.environ,{'BUSINESS_NAME':'Example Co','SUPPORT_EMAIL':'support@example.test'}):
            conf=TestClient(app).get('/api/public-config').json()
            self.assertEqual(conf['business_name'],'Example Co')
            self.assertEqual(conf['support_email'],'support@example.test')
