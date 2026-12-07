"""Offline isolation tests: no DNS, no console, no production credentials."""
import concurrent.futures
import json
from pathlib import Path
import socket
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch
import xml.etree.ElementTree as ET
import app
import build_dashboard


class PackageTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.store=app.Store(Path(self.tmp.name)/'state.json')
        self.store.update(app.fixture())

    def tearDown(self):
        self.tmp.cleanup()

    def test_finite_and_bool(self):
        for value in (None,True,-1,float('nan'),float('inf'),'2'):
            self.assertIsNone(app.num(value))
        self.assertEqual(app.num(0),0)

    def test_fixture_explicit(self):
        row,_,_=self.store.render()
        self.assertIn('DEMO',row['status'])
        import base64
        for field in (*app.FIELDS,'map'):
            raw=base64.b64decode(row[field].split(',',1)[1]).decode()
            ET.fromstring(raw)
            self.assertNotIn('<script',raw)
            self.assertNotIn('href="http',raw)

    def test_missing_is_not_zero(self):
        self.assertIn('Sem dados',app.instrument('poe',None))
        self.assertIn('0.0 W',app.instrument('poe',0))
        self.assertEqual(app.rate(None),('Sem dados',''))

    def test_stale_retains_last_snapshot(self):
        old=self.store.data['snapshot']['collectedAt']
        self.store.update(error='collection_failure')
        self.assertEqual(self.store.data['snapshot']['collectedAt'],old)
        row,_,_=self.store.render()
        self.assertEqual(row['status'],'DESATUALIZADA')
        self.assertEqual(self.store.data['history'][-1]['devices'],{})

    def test_xml_escape(self):
        d=app.fixture()['devices'][0];d['name']='<script>alert("x")</script>'
        image=app.chassis(d,1)
        ET.fromstring(image)
        self.assertIn('&lt;script&gt;',image)
        self.assertNotIn('<script>',image)

    def test_scale_up_and_delayed_down(self):
        self.store.render()
        ident=self.store.data['snapshot']['devices'][0]['id']
        self.store.data['snapshot']['devices'][0]['metrics']['rxRateBps']=100000000
        self.store.render();self.assertEqual(self.store.scales[(ident,'rx')][0],100000000)
        self.store.data['snapshot']['devices'][0]['metrics']['rxRateBps']=1
        self.store.render();self.assertEqual(self.store.scales[(ident,'rx')][0],100000000)
        self.store.scales[(ident,'rx')]=(100000000,time.time()-121)
        self.store.render();self.assertEqual(self.store.scales[(ident,'rx')][0],10000000)

    def test_reject_origin_and_path(self):
        for origin in ('http://console.example.invalid','https://u:p@console.example.invalid','https://console.example.invalid/path','https://console.example.invalid?key=x'):
            with self.assertRaises(ValueError):app.Official(origin,'not-read')
        obj=object.__new__(app.Official)
        with self.assertRaises(ValueError):obj.get('/login')

    def test_get_only_pagination(self):
        obj=object.__new__(app.Official)
        obj.get=lambda *args: {'data':[{'id':'00000000-0000-0000-0000-000000000001'}],'totalCount':2}
        with self.assertRaisesRegex(ValueError,'duplicate'):obj.pages('/sites')

    def test_whitelist_collector(self):
        obj=object.__new__(app.Official)
        ident='00000000-0000-0000-0000-000000000001'
        obj.pages=lambda path: [] if path.endswith('clients') else [{'id':ident}]
        def get(path,*args):
            if path.endswith('/statistics/latest'):
                return {'cpuUtilizationPct':999,'memoryUtilizationPct':42,'uplink':{'rxRateBps':100},'secret':'not-exported'}
            return {'id':ident,'name':'Test','state':'ONLINE','mac':'not-exported','ipAddress':'not-exported','interfaces':{'ports':[{'idx':1,'state':'UP','speedMbps':1000,'poe':{'enabled':True,'state':'DISABLED'}}]}}
        obj.get=get
        d=obj.collect(ident)
        raw=json.dumps(d)
        self.assertNotIn('not-exported',raw)
        self.assertIsNone(d['devices'][0]['metrics']['cpuUtilizationPct'])
        self.assertIsNone(d['devices'][0]['ports'][0]['poeWatts'])

    def test_supplement_stale_and_whitelist(self):
        p=Path(self.tmp.name)/'extra.json';d=app.fixture();ident=d['devices'][0]['id']
        p.write_text(json.dumps({'collectedAt':time.time(),'devices':{ident:{'temperatureC':60,'poeWatts':20,'secret':'not-exported','source':'Operator adapter','ports':{'1':{'poeWatts':3}}}}}))
        app.supplement(d,p)
        self.assertEqual(d['devices'][0]['temperatureC'],60)
        self.assertEqual(d['devices'][0]['ports'][0]['poeWatts'],3)
        self.assertNotIn('not-exported',json.dumps(d))

    def test_dashboard_contract(self):
        d=build_dashboard.artifact();ids=[p['id'] for p in d['panels']]
        self.assertEqual(len(ids),len(set(ids)))
        self.assertIsNone(d['uid'])
        calls=[t for p in d['panels'] for t in p.get('targets',[]) if '/cockpit?' in t.get('url','')]
        self.assertEqual(len(calls),1)
        self.assertEqual(calls[0]['url_options']['method'],'GET')
        for p in d['panels']:
            for t in p.get('targets',[]):
                for c in t.get('columns',[]):
                    if c['selector']=='time':self.assertEqual(c['type'],'timestamp_epoch')
        canvases=[p for p in d['panels'] if p['type']=='canvas']
        self.assertEqual(len(canvases),10)
        self.assertTrue(all(p['options']['panZoom'] is False for p in canvases))
        self.assertEqual(len(next(p for p in canvases if p['id']==30)['options']['root']['elements']),12)

    def test_http_auth_parallel_no_eof(self):
        server=app.Server(('127.0.0.1',0),app.handler(self.store,'x'*32,False))
        th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
        base='http://127.0.0.1:'+str(server.server_address[1])
        def read(path):
            req=urllib.request.Request(base+path,headers={'Authorization':'Bearer '+'x'*32})
            with urllib.request.urlopen(req,timeout=10) as r:
                raw=r.read();self.assertEqual(len(raw),int(r.headers['Content-Length']));return json.loads(raw)
        try:
            with self.assertRaises(urllib.error.HTTPError) as c:urllib.request.urlopen(base+'/cockpit')
            self.assertEqual(c.exception.code,401)
            with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
                results=list(ex.map(read,['/cockpit']*40))
            self.assertEqual(len(results),40)
            self.assertTrue(all(set(app.FIELDS)<=set(r[0]) for r in results))
            for path in ('/ports','/devices','/history','/topology'):
                self.assertIsInstance(read(path),list)
            with self.assertRaises(urllib.error.HTTPError) as c:read('/cockpit?port=999')
            self.assertEqual(c.exception.code,400)
            req=urllib.request.Request(base+'/cockpit',method='POST',headers={'Authorization':'Bearer '+'x'*32})
            with self.assertRaises(urllib.error.HTTPError) as c:urllib.request.urlopen(req)
            self.assertEqual(c.exception.code,501)
        finally:
            server.shutdown();server.server_close();th.join()

    def test_public_layout_variants_preserve_instruments_and_queries(self):
        original=build_dashboard.artifact()
        by_id={p['id']:p for p in original['panels']}
        for compact in (False,True):
            d=build_dashboard.layout_artifact(compact)
            for p in d['panels']:
                self.assertEqual(p.get('targets'),by_id[p['id']].get('targets'))
                if p['type']=='canvas':
                    self.assertEqual(p['options'],by_id[p['id']]['options'])
            self.assertIsNone(d['uid'])
            self.assertIn('IOP',d['panels'][0]['title'])

    def test_public_layout_card_width_titles_and_no_overlap(self):
        for compact,columns in [(False,4),(True,2)]:
            d=build_dashboard.layout_artifact(compact)
            cards=[p for p in d['panels'] if 10<=p['id']<=17]
            self.assertEqual(len(cards),8)
            self.assertTrue(all(p['gridPos']['w']==24//columns for p in cards))
            self.assertTrue(all(len(p['title'])<=12 and p['description'] for p in cards))
            positions=[p['gridPos'] for p in d['panels']]
            for i,a in enumerate(positions):
                for b in positions[i+1:]:
                    overlap=a['x']<b['x']+b['w'] and b['x']<a['x']+a['w'] and a['y']<b['y']+b['h'] and b['y']<a['y']+a['h']
                    self.assertFalse(overlap,(a,b))

    def test_proxy_svg_still_requires_token(self):
        server=app.Server(('127.0.0.1',0),app.handler(self.store,'x'*32,False,'iop-test','https://grafana.example.invalid'))
        th=threading.Thread(target=server.serve_forever,daemon=True);th.start()
        base='http://127.0.0.1:'+str(server.server_address[1])
        try:
            with self.assertRaises(urllib.error.HTTPError) as c:urllib.request.urlopen(base+'/image/tx.svg')
            self.assertEqual(c.exception.code,401)
            req=urllib.request.Request(base+'/image/tx.svg',headers={'Authorization':'Bearer '+'x'*32})
            with urllib.request.urlopen(req) as r:
                self.assertEqual(r.headers['Content-Type'],'image/svg+xml');ET.fromstring(r.read())
            req=urllib.request.Request(base+'/cockpit',headers={'Authorization':'Bearer '+'x'*32})
            row=json.load(urllib.request.urlopen(req))[0]
            self.assertTrue(row['tx'].startswith('https://grafana.example.invalid/api/datasources/proxy/uid/iop-test/image/tx.svg'))
            self.assertNotIn('x'*32,json.dumps(row))
        finally:
            server.shutdown();server.server_close();th.join()


if __name__=='__main__':unittest.main(verbosity=2)
