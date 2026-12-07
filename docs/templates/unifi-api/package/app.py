"""IOP public UniFi bridge. Standard library only; no production defaults."""
import argparse
import base64
import copy
import hashlib
import hmac
import html
import json
import math
import os
from pathlib import Path
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FIELDS = ('uptime', 'age', 'cpu', 'memory', 'rx', 'tx', 'temperature', 'poe')
COLORS = {'rx': '#69b4ff', 'tx': '#77deab'}
LOCK = threading.RLock()


def num(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0 else None


def uid(value):
    return str(uuid.UUID(value))


def atomic(path, state):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix('.tmp')
    with tmp.open('w', encoding='utf-8') as out:
        json.dump(state, out, allow_nan=False)
    try:
        tmp.chmod(0o600)
    except OSError:
        pass
    os.replace(tmp, path)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Official:
    """GET only, TLS verification, bounded requests, no response bodies in logs."""
    def __init__(self, origin, key_file, ca_file=None):
        p = urllib.parse.urlsplit(origin)
        if p.scheme != 'https' or not p.hostname or p.username or p.password or p.query or p.fragment or p.path not in ('', '/'):
            raise ValueError('https_origin_required')
        self.origin = origin.rstrip('/')
        self.key = Path(key_file).read_text(encoding='utf-8').strip()
        if not self.key or '\n' in self.key or '\r' in self.key:
            raise ValueError('invalid_key')
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect(), urllib.request.HTTPSHandler(context=ssl.create_default_context(cafile=ca_file)))
        self.calls = 0
        self.deadline = time.monotonic() + 25

    def get(self, path, offset=None):
        if not re.fullmatch(r'/sites(?:/[0-9a-f-]{36}/(?:clients|devices(?:/[0-9a-f-]{36}(?:/statistics/latest)?)?))?', path):
            raise ValueError('path_not_allowed')
        self.calls += 1
        remaining = self.deadline - time.monotonic()
        if remaining <= 0 or self.calls > 32:
            raise ValueError('cycle_budget')
        query = '' if offset is None else '?' + urllib.parse.urlencode({'limit': 200, 'offset': offset})
        req = urllib.request.Request(self.origin + '/proxy/network/integration/v1' + path + query, headers={'X-API-Key': self.key}, method='GET')
        with self.opener.open(req, timeout=min(8, remaining)) as res:
            raw = res.read(4 * 1024 * 1024 + 1)
            if len(raw) > 4 * 1024 * 1024:
                raise ValueError('response_limit')
            return json.loads(raw)

    def pages(self, path):
        rows, seen = [], set()
        for _ in range(5):
            data = self.get(path, len(rows))
            batch, total = data.get('data'), data.get('totalCount')
            if not isinstance(batch, list) or not isinstance(total, int) or total < 0:
                raise ValueError('pagination_invalid')
            for row in batch:
                ident = uid(row['id'])
                if ident in seen:
                    raise ValueError('duplicate_id')
                seen.add(ident)
            rows.extend(batch)
            if len(rows) == total:
                return rows
            if not batch or len(rows) > total:
                break
        raise ValueError('pagination_incomplete')

    def collect(self, site):
        root = '/sites/' + uid(site) + '/devices'
        result = []
        for item in self.pages(root):
            ident = uid(item['id'])
            d = self.get(root + '/' + ident)
            if d.get('id') != ident:
                raise ValueError('device_mismatch')
            s = self.get(root + '/' + ident + '/statistics/latest') if d.get('state') == 'ONLINE' else {}
            metrics = {k: num(s.get(k)) for k in ('cpuUtilizationPct', 'memoryUtilizationPct', 'uptimeSec')}
            for k in ('cpuUtilizationPct', 'memoryUtilizationPct'):
                if metrics[k] is not None and metrics[k] > 100:
                    metrics[k] = None
            # Official API rate fields are bit/s; never multiply these by eight.
            metrics.update({k: num((s.get('uplink') or {}).get(k)) for k in ('rxRateBps', 'txRateBps')})
            ports = []
            for p in (d.get('interfaces') or {}).get('ports', []):
                if not isinstance(p.get('idx'), int):
                    continue
                poe = p.get('poe') or {}
                ports.append({'port': p['idx'], 'state': str(p.get('state', 'UNKNOWN'))[:30], 'speedMbps': num(p.get('speedMbps')) if p.get('state') == 'UP' else None, 'poeEnabled': poe.get('enabled') is True, 'poeState': str(poe.get('state', 'UNKNOWN'))[:30], 'poeWatts': None, 'rxBps': None, 'txBps': None})
            parent = (d.get('uplink') or {}).get('deviceId')
            result.append({'id': ident, 'name': str(d.get('name') or 'Dispositivo')[:120], 'model': str(d.get('model') or '')[:100], 'state': str(d.get('state') or 'UNKNOWN')[:30], 'parent': parent if parent and re.fullmatch(r'[0-9a-f-]{36}', parent) else None, 'metrics': metrics, 'ports': ports})
        clients=self.pages('/sites/'+uid(site)+'/clients')
        # Only totals and device association; never MAC/IP/client names.
        groups={}
        for client in clients:
            parent=client.get('uplinkDeviceId')
            if parent in {d['id'] for d in result}:
                groups[parent]=groups.get(parent,0)+1
        return {'collectedAt': time.time(), 'devices': result, 'clientCount':len(clients), 'clientGroups':groups, 'source': 'API oficial Network', 'demo': False}


def fixture():
    """Synthetic ONLY, deliberately labeled; never used as a live fallback."""
    t = time.time()
    return {'collectedAt': t, 'source': 'DEMONSTRAÇÃO SINTÉTICA', 'demo': True, 'devices': [{'id': str(uuid.UUID(int=1)), 'name': 'Gateway de demonstração', 'model': 'UDM-SE · desenho IOP', 'state': 'ONLINE', 'parent': None, 'metrics': {'cpuUtilizationPct': 32, 'memoryUtilizationPct': 68, 'uptimeSec': 86400 + int(t) % 3600, 'rxRateBps': 12000000 + 4000000 * math.sin(t / 10), 'txRateBps': 3000000}, 'temperatureC': 53.2, 'poeWatts': 24.5, 'supplementSource': 'DEMO', 'ports': [{'port': i, 'state': 'UP' if i % 3 else 'DOWN', 'speedMbps': 1000 if i % 2 else 100, 'poeEnabled': i < 9, 'poeState': 'DELIVERING' if i < 5 else 'DISABLED', 'poeWatts': 4.2 if i < 5 else None, 'rxBps': None, 'txBps': None} for i in range(1, 12)]}]}


def supplement(snapshot, path):
    """Explicit operator-owned normalized input, no hidden legacy login."""
    if not path:
        return
    raw = Path(path).read_bytes()
    if len(raw) > 1024 * 1024:
        raise ValueError('supplement_limit')
    data = json.loads(raw)
    if not isinstance(data.get('collectedAt'), (int, float)) or abs(time.time() - data['collectedAt']) > 90:
        return
    for device in snapshot['devices']:
        extra = data.get('devices', {}).get(device['id'], {})
        if extra:
            device['temperatureC'] = num(extra.get('temperatureC'))
            device['poeWatts'] = num(extra.get('poeWatts'))
            device['supplementSource'] = str(extra.get('source', 'Suplemento local'))[:80]
            for port in device['ports']:
                p = extra.get('ports', {}).get(str(port['port']), {})
                for k in ('poeWatts', 'rxBps', 'txBps'):
                    port[k] = num(p.get(k))


def svg(body, w=280, h=170):
    return f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}"><defs><linearGradient id="metal" x2="0" y2="1"><stop stop-color="#c7d5de"/><stop offset=".15" stop-color="#4d6370"/><stop offset="1" stop-color="#142633"/></linearGradient></defs>{body}</svg>'


def text(x, y, value, size=18, color='#e7f1f8', anchor='middle'):
    return f'<text x="{x}" y="{y}" text-anchor="{anchor}" font-family="sans-serif" font-size="{size}" fill="{color}">{html.escape(str(value))}</text>'


def rate(value):
    if value is None:
        return 'Sem dados', ''
    scale, unit = (1e9, 'Gb/s') if value >= 1e9 else (1e6, 'Mb/s') if value >= 1e6 else (1e3, 'kb/s') if value >= 1e3 else (1, 'b/s')
    return f'{value / scale:.2f}', unit


def spark(values, color):
    values = [num(v) for v in values][-80:]
    good = [v for v in values if v is not None]
    if not good:
        return ''
    lo, hi = min(good), max(good)
    segments, pts = [], []
    for i, v in enumerate(values):
        if v is None:
            if pts:
                segments.append(' '.join(pts))
            pts = []
        else:
            pts.append(f'{8 + i * 264 / max(1,len(values)-1):.1f},{155 - 30 * (v-lo)/max(1,hi-lo):.1f}')
    if pts:
        segments.append(' '.join(pts))
    return ''.join(f'<polyline points="{p}" fill="none" stroke="{color}" opacity=".25"/>' for p in segments)


def instrument(kind, value, history=(), source='', limit=None):
    body = spark(history, COLORS.get(kind, '#77cdbb'))
    if kind in ('rx', 'tx'):
        limit = limit or 10000000
        a = math.radians(210 - 240 * min(1, (value or 0) / limit))
        x, y = 140 + 69 * math.cos(a), 100 - 69 * math.sin(a)
        body += '<path d="M62 145 A90 90 0 1 1 218 145" fill="#142632" stroke="url(#metal)" stroke-width="6"/>'
        for i in range(13):
            a1 = math.radians(210 - i * 20)
            body += f'<path d="M{140+82*math.cos(a1):.1f} {100-82*math.sin(a1):.1f} L{140+75*math.cos(a1):.1f} {100-75*math.sin(a1):.1f}" stroke="#90aab8"/>'
        if value is not None:
            body += f'<path d="M140 100 L{x:.1f} {y:.1f}" stroke="{COLORS[kind]}" stroke-width="3"/>'
        body += '<circle cx="140" cy="100" r="5" fill="#aabfc8"/>'
        v, unit = rate(value)
        body += text(140, 133, v, 22) + text(140, 148, unit, 11) + text(140, 166, 'AUTO · 0–' + ' '.join(rate(limit)), 10, '#9ebaca')
    elif kind in ('cpu', 'memory'):
        body += text(140, 80, 'Sem dados' if value is None else f'{value:.1f}%', 32)
        body += '<rect x="22" y="99" width="236" height="25" rx="3" fill="#101b24" stroke="url(#metal)" stroke-width="3"/>'
        for i in range(30):
            c = ('#6fb6ff' if kind == 'cpu' else '#81d9ad') if value is not None and i < value * .3 else '#2a3d49'
            body += f'<rect x="{28+i*7.5}" y="104" width="5" height="15" fill="{c}"/>'
    elif kind == 'temperature':
        body += '<rect x="65" y="25" width="27" height="110" rx="13" fill="url(#metal)"/><rect x="76" y="35" width="6" height="90" rx="3" fill="#213742"/>'
        if value is not None:
            height = min(85, value * .85)
            body += f'<rect x="76" y="{125-height}" width="6" height="{height}" fill="#ff726f"/><circle cx="79" cy="127" r="9" fill="#ff726f"/>'
        body += text(178, 90, 'Sem dados' if value is None else f'{value:.1f} °C', 26)
    else:
        body += '<rect x="25" y="45" width="230" height="80" rx="7" fill="url(#metal)"/><rect x="31" y="51" width="218" height="68" rx="4" fill="#122b2b"/>'
        if kind == 'uptime':
            v = 'Sem dados' if value is None else f'{int(value)//86400} d {int(value)//3600%24:02}:{int(value)//60%60:02}:{int(value)%60:02}'
        elif kind == 'age':
            v = 'Sem dados' if value is None else f'{int(value)} s'
        else:
            v = 'Sem dados' if value is None else f'{value:.1f} W'
        body += text(140, 94, v, 25, '#c8f3e0')
    body += text(140, 184, source[:45], 9, '#96adbb')
    return svg(body,280,190)


def chassis(device, selected, demo=False):
    body = '<style>@keyframes breathe{0%,100%{opacity:.5}50%{opacity:1}}.pulse{animation:breathe 3s ease-in-out infinite}@media(prefers-reduced-motion:reduce){.pulse{animation:none}}</style><rect x="10" y="12" width="1180" height="140" rx="10" fill="url(#metal)" stroke="#b2c4cd"/><rect x="30" y="45" width="85" height="75" rx="8" fill="#09141e"/>'
    body += text(72, 90, 'IOP', 28, '#6bddd0') + text(150, 48, device.get('name', 'Sem dados'), 20, anchor='start')
    body += '<rect x="360" y="58" width="290" height="75" fill="#4a5d68" stroke="#101c25"/>'
    body += text(505, 102, 'API · ' + device.get('state', 'UNKNOWN'), 20)
    body += '<circle class="pulse" cx="628" cy="97" r="3" fill="#7df4c6"/>'
    ports = {p['port']: p for p in device.get('ports', [])}
    for i in range(1, 12):
        x, y = port_xy(i)
        p = ports.get(i, {})
        color = '#738894' if p.get('state') != 'UP' else '#69e6b5' if (p.get('speedMbps') or 0) >= 1000 else '#eac85f'
        body += f'<rect x="{x}" y="{y}" width="44" height="30" rx="2" fill="#08121a" stroke="{"#79beff" if selected==i else "#8499a4"}" stroke-width="2"/><rect x="{x+29}" y="{y+3}" width="10" height="4" fill="{color}"/>'
        body += text(x+22, y+44, i, 11)
    body += text(1180, 180, 'IOP · Infrastructure Operations Platform · ' + ('DEMONSTRAÇÃO SINTÉTICA' if demo else 'API independente'), 13, '#8fc7dd', 'end')
    return svg(body, 1200, 190)


def port_xy(i):
    return (700 + ((i-1)//2)*55, 45 if i%2 else 100) if i<=8 else (955+(i-9)*65, 75)


def uri(value):
    return 'data:image/svg+xml;base64,' + base64.b64encode(value.encode()).decode()


class Store:
    def __init__(self, path):
        self.path = Path(path)
        self.data = {'snapshot': None, 'history': [], 'error': 'unavailable'}
        self.scales = {}
        if self.path.exists():
            self.data = json.loads(self.path.read_text(encoding='utf-8'))

    def update(self, snapshot=None, error=None):
        with LOCK:
            t = time.time()
            history = [h for h in self.data.get('history', []) if t-86400 <= h['time'] <= t][-2879:]
            history.append({'time': t, 'devices': {d['id']: d['metrics'] for d in snapshot['devices']} if snapshot else {}})
            if snapshot:
                self.data['snapshot'] = snapshot
            self.data.update(history=history, error=error)
            atomic(self.path, self.data)

    def render(self, device_id=None, port=1):
        with LOCK:
            state = copy.deepcopy(self.data)
        snap = state.get('snapshot') or {}
        devices = snap.get('devices', [])
        d = next((d for d in devices if d['id']==device_id), None) if device_id else (devices[0] if devices else {})
        if d is None:
            raise ValueError('device_not_found')
        st = d.get('metrics', {})
        age = max(0, time.time()-snap['collectedAt']) if snap.get('collectedAt') else None
        stale = age is None or age>90 or bool(state.get('error'))
        source = 'DEMO SINTÉTICA' if snap.get('demo') else 'API oficial Network'
        if stale:
            source += ' · DESATUALIZADA'
        values = {'uptime':st.get('uptimeSec'),'age':age,'cpu':st.get('cpuUtilizationPct'),'memory':st.get('memoryUtilizationPct'),'rx':st.get('rxRateBps'),'tx':st.get('txRateBps'),'temperature':d.get('temperatureC'),'poe':d.get('poeWatts')}
        mapping = {'cpu':'cpuUtilizationPct','memory':'memoryUtilizationPct','rx':'rxRateBps','tx':'txRateBps'}
        row = {}
        for k in FIELDS:
            history = [h['devices'].get(d.get('id'),{}).get(mapping[k]) for h in state.get('history',[])] if k in mapping else []
            limit = None
            if k in ('rx','tx'):
                with LOCK:
                    sk = (d.get('id'),k)
                    needed = next((n for n in (1e7,2.5e7,5e7,1e8,2.5e8,5e8,1e9,2.5e9,1e10) if n >= (values[k] or 0)), max(1e10,(values[k] or 0)))
                    current, since = self.scales.get(sk,(needed,time.time()))
                    if needed >= current:
                        current,since=needed,time.time()
                    elif time.time()-since>120:
                        current,since=needed,time.time()
                    self.scales[sk]=(current,since)
                    limit=current
            origin = d.get('supplementSource','Não disponível na API oficial') if k in ('temperature','poe') else source
            row[k]=uri(instrument(k,values[k],history,origin,limit))
        row['map']=uri(chassis(d,port,snap.get('demo',False)))
        p=next((p for p in d.get('ports',[]) if p['port']==port),{})
        detail=text(20,28,'Porta '+str(port)+' · '+str(p.get('state','Não reportada')),21,anchor='start')
        values=[('Velocidade', 'Sem dados' if p.get('speedMbps') is None else str(p['speedMbps'])+' Mb/s'),('Entrada · RX',' '.join(rate(p.get('rxBps')))),('Saída · TX',' '.join(rate(p.get('txBps')))),('Potência · PoE','Sem dados' if p.get('poeWatts') is None else str(p['poeWatts'])+' W')]
        for i,(label,val) in enumerate(values):
            detail+=text(20+i*290,60,label,14,'#95bacf','start')+text(20+i*290,89,val,23,anchor='start')
        row['portDetail']=uri(svg(detail,1200,110))
        row['status']='DESATUALIZADA' if stale else source
        return row, state, d


class Server(ThreadingHTTPServer):
    daemon_threads = True
    request_queue_size = 32


def handler(store, token, demo, image_proxy_uid=None, grafana_url=''):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass  # Never log URLs, keys or response bodies.

        def do_GET(self):
            parsed = urllib.parse.urlsplit(self.path)
            if parsed.path == '/healthz':
                return self.send(200, {'alive': True})
            if token and not hmac.compare_digest(self.headers.get('Authorization',''), 'Bearer '+token):
                return self.send(401, {'error':'unauthorized'})
            try:
                q=urllib.parse.parse_qs(parsed.query)
                device=q.get('device',[None])[0]
                if device:
                    uid(device)
                port=int(q.get('port',['1'])[0])
                if not 1<=port<=128:
                    raise ValueError('port')
                row,state,d=store.render(device,port)
                if parsed.path.startswith('/image/'):
                    field=parsed.path.removeprefix('/image/').removesuffix('.svg')
                    if field not in (*FIELDS,'map','portDetail'):
                        return self.send(404,{'error':'not_found'})
                    raw=base64.b64decode(row[field].split(',',1)[1]).decode()
                    return self.send(200,raw,'image/svg+xml')
                if parsed.path == '/cockpit':
                    if image_proxy_uid:
                        query=urllib.parse.urlencode({'port':port,**({'device':device} if device else {})})
                        for field in (*FIELDS,'map','portDetail'):
                            row[field]=grafana_url.rstrip('/')+'/api/datasources/proxy/uid/'+image_proxy_uid+'/image/'+field+'.svg?'+query
                    return self.send(200,[row])
                if parsed.path == '/ports':
                    return self.send(200,d.get('ports',[]))
                if parsed.path == '/devices':
                    return self.send(200,[{'id':x['id'],'name':x['name'],'state':x['state'],'model':x['model']} for x in (state.get('snapshot') or {}).get('devices',[])])
                if parsed.path == '/history':
                    return self.send(200,[{'time':int(h['time']*1000),**h['devices'].get(d.get('id'),{})} for h in state.get('history',[])])
                if parsed.path == '/topology':
                    ds=(state.get('snapshot') or {}).get('devices',[])
                    return self.send(200,[{'device':x['name'],'parentId':x.get('parent'),'relationship':'Associação reportada, porta física não inferida'} for x in ds])
                if parsed.path == '/' and demo:
                    # Isolated preview is explicitly synthetic. Production uses Grafana.
                    out='<html lang="pt-BR"><meta charset="utf-8"><meta http-equiv="refresh" content="10"><title>IOP · demonstração isolada</title><style>body{background:#0b1520;color:#dceaf4;font:16px sans-serif;margin:24px} .cards{display:grid;grid-template-columns:repeat(4,1fr);gap:8px}img{width:100%} article{background:#152635;border:1px solid #28455b;border-radius:8px;padding:8px}a{color:#8dceff}</style><h2>IOP · DEMONSTRAÇÃO SINTÉTICA · ambiente isolado</h2><p>Sem acesso a UDM, OPS ou LAB. Desenho original IOP, não fotografia do fabricante.</p><div class="cards">'
                    for k in FIELDS:
                        out+='<article>'+html.escape(k)+'<img alt="'+k+'" src="'+row[k]+'"></article>'
                    out+='</div><img alt="Mapa IOP" src="'+row['map']+'"><p>Selecionar porta: '+ ' '.join(f'<a href="/?port={i}">{i}</a>' for i in range(1,12))+'</p>'
                    return self.send(200,out,'text/html; charset=utf-8')
                return self.send(404,{'error':'not_found'})
            except (ValueError,TypeError,KeyError):
                return self.send(400,{'error':'invalid_request'})
            except Exception:
                return self.send(503,{'error':'temporarily_unavailable'})

        def send(self, code, value, content_type='application/json'):
            raw=(json.dumps(value,allow_nan=False) if content_type=='application/json' else value).encode()
            try:
                self.send_response(code);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(raw)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(raw)
            except (BrokenPipeError,ConnectionResetError):
                pass
    return Handler


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--demo',action='store_true');p.add_argument('--bind',default='127.0.0.1');p.add_argument('--port',type=int,default=18081);p.add_argument('--state',default='state/snapshot.json');p.add_argument('--origin');p.add_argument('--site-id');p.add_argument('--key-file');p.add_argument('--ca-file');p.add_argument('--token-file');p.add_argument('--supplement-file');p.add_argument('--interval',type=int,default=30);p.add_argument('--image-proxy-uid',default='iop-unifi-public')
    p.add_argument('--grafana-url',default='')
    a=p.parse_args()
    if a.demo and not a.grafana_url:
        a.grafana_url='http://127.0.0.1:13001'
    u=urllib.parse.urlsplit(a.grafana_url)
    if u.scheme not in ('http','https') or not u.hostname or u.username or u.password or u.query or u.fragment:
        p.error('grafana-url must be an absolute URL without credentials')
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',a.image_proxy_uid):
        p.error('invalid datasource UID')
    if a.interval<30:
        p.error('interval must be at least 30 seconds')
    if a.demo and a.origin:
        p.error('demo cannot contact an origin')
    if not a.demo and not all((a.origin,a.site_id,a.key_file,a.token_file)):
        p.error('live mode requires origin, site-id, key-file and token-file')
    if a.demo and a.bind!='127.0.0.1':
        p.error('demo is loopback-only')
    token=Path(a.token_file).read_text().strip() if a.token_file else None
    if not a.demo and (not token or len(token)<32):
        p.error('bridge token must have at least 32 characters')
    store=Store(a.state)
    def poll():
        delay=a.interval
        while True:
            try:
                snapshot=fixture() if a.demo else Official(a.origin,a.key_file,a.ca_file).collect(a.site_id)
                supplement(snapshot,a.supplement_file)
                store.update(snapshot);delay=a.interval
            except urllib.error.HTTPError as exc:
                store.update(error='auth_suspended' if exc.code in (401,403) else 'upstream_failure')
                if exc.code in (401,403):
                    return
                delay=min(900,max(delay*2,60))
                if exc.code==429:
                    try:delay=max(delay,min(3600,int(exc.headers.get('Retry-After',delay))))
                    except ValueError:delay=3600
            except Exception:
                store.update(error='collection_failure');delay=min(900,max(delay*2,60))
            time.sleep(delay)
    threading.Thread(target=poll,daemon=True).start()
    Server((a.bind,a.port),handler(store,token,a.demo,a.image_proxy_uid,a.grafana_url)).serve_forever()


if __name__=='__main__':
    main()
