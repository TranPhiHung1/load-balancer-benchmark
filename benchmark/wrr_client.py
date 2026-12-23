"""Run on Ubuntu. Read ephemeral test token from stdin. No automatic retries."""
import csv, hashlib, http.client, json, platform, sys, threading, time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode

RUN, mode, server = sys.argv[1:]
TOKEN = sys.stdin.readline().strip()
assert TOKEN and mode in ('test', 'run')
PORTS = dict(nginx=18080, haproxy=18081, envoy=18082)
BACKENDS = ['backend-1', 'backend-2']
thread = threading.local()
log = open(mode+'.jsonl', 'x', encoding='utf8')
print(platform.platform(), platform.python_version(), RUN, mode, flush=True)

def sha(text):
    return hashlib.sha256(text.encode('utf8')).hexdigest()

def request(lb, i, phase, writes=None, store='shared', expected=None):
    ident = f'{RUN}-{lb}-{i:04d}'
    original = 'Bản ghi toàn vẹn | '+ident+' | '+('Dữ liệu 3:1 🚀\n'*16)+'END'
    write = phase == 'write'
    direct = phase in BACKENDS
    port = 13001+BACKENDS.index(phase) if direct else PORTS[lb]
    path = '/api' if direct else '/api/wrr'
    query = urlencode(dict(integrity=store, run=RUN, lb=lb, id=ident))
    body = json.dumps(dict(payload=original), ensure_ascii=False).encode() if write else None
    headers = {'X-WRR-Token': TOKEN, 'Content-Type': 'application/json'}
    if getattr(thread, 'port', None) != port:
        if hasattr(thread, 'conn'): thread.conn.close()
        thread.port = port
        thread.conn = http.client.HTTPConnection(server, port, timeout=10)
    status = 0
    data = {}
    start = time.time()
    try:
        thread.conn.request('POST' if write else 'GET', path+'?'+query, body, headers)
        response = thread.conn.getresponse()
        status = response.status
        raw = response.read().decode('utf8', errors='replace')
        data = json.loads(raw)
        if not isinstance(data, dict): data = dict(raw=raw)
    except Exception as exc:
        thread.conn.close()
        data = dict(error=str(exc), raw=locals().get('raw',''))
    actor = data.get('writer' if write else 'reader')
    payload = data.get('payload')
    actual = sha(payload) if isinstance(payload,str) else None
    errors = []
    target = expected or (201 if write else 200)
    if status != target: errors.append('status')
    if status in (200,201):
        if data.get('id') != ident: errors.append('id')
        if data.get('run') != RUN or data.get('lb') != lb: errors.append('namespace')
        if payload != original: errors.append('payload')
        if actual != sha(original) or data.get('sha256') != actual: errors.append('checksum')
        if actor not in BACKENDS or (direct and actor != phase): errors.append('backend')
        if not write and data.get('writer') != writes.get(ident): errors.append('writer')
    if status == 404 and direct and data.get('reader') != phase: errors.append('backend')
    return dict(t=start, lb=lb, phase=phase, store=store, id=ident, path=path+'?'+query,
                status=status, actor=actor, expected_sha256=sha(original), actual_sha256=actual,
                errors=errors, response=data)

def record(row):
    print(json.dumps(row, ensure_ascii=False), file=log)
    return row

def test(lb):
    def check(*args, **kwargs):
        r = record(request(lb,*args,**kwargs))
        log.flush()
        assert not r['errors'], r
        return r
    w = check(0,'write')
    writers = {w['id']:w['actor']}
    check(0,'write',expected=409)
    check(0,'read',writers)
    for c in BACKENDS: check(0,c,writers)
    check(9999,'read',expected=404)
    local = check(1,'write',store='local')
    own = local['actor']
    check(1,own,{local['id']:own},'local')
    other = next(b for b in BACKENDS if b != own)
    check(1,other,store='local',expected=404)
    print(lb, 'PASS shared, duplicate 409, missing 404; local',own,'200',other,'404',flush=True)

def experiment(lb):
    writers = {}
    for phase in ['write','read']+BACKENDS:
        with ThreadPoolExecutor(max_workers=10) as pool:
            rows = [record(r) for r in pool.map(lambda i: request(lb,i,phase,writers),range(1,1001))]
        log.flush()
        if phase == 'write':
            writers = {r['id']:r['actor'] for r in rows if not r['errors']}
        ids = [r['response'].get('id') for r in rows if r['status'] in (200,201)]
        missing = {r['id'] for r in rows}-set(ids)
        actors = Counter(r['actor'] for r in rows)
        valid = sum(not r['errors'] for r in rows)
        cross = sum(not r['errors'] and writers.get(r['id']) != r['actor'] for r in rows)
        stats = dict(lb=lb,phase=phase,requests=len(rows),b1=actors[BACKENDS[0]],b2=actors[BACKENDS[1]],
                     unique=len(set(ids)),missing=len(missing),duplicates=len(ids)-len(set(ids)),
                     invalid_id=sum('id' in r['errors'] for r in rows),
                     bad_payload=sum('payload' in r['errors'] for r in rows),
                     bad_checksum=sum('checksum' in r['errors'] for r in rows),
                     http_errors=sum(r['status']>=400 for r in rows),
                     transport_errors=sum(r['status']==0 for r in rows),valid=valid,cross_valid=cross)
        print(stats,flush=True)
        yield stats

if mode == 'test':
    for lb in PORTS: test(lb)
else:
    result = [s for lb in PORTS for s in experiment(lb)]
    with open('summary.json','x') as f: json.dump(result,f,indent=2)
    with open('summary.csv','x',newline='') as f:
        writer=csv.DictWriter(f,result[0].keys())
        writer.writeheader()
        writer.writerows(result)
log.close()
