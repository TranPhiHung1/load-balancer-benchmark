"""Explicit Envoy diagnostics only. Never changes compose services."""
import argparse
import hashlib
import http.client
import io
import json
from pathlib import Path
import re
import subprocess
import time
from urllib.parse import unquote
import uuid
import rest_matrix as m

B = m.BASE
D = B/'envoy-diagnostic.yaml'
JS = B/'envoy-diagnostic.js'
ORIGINAL = B.parent/'envoy/envoy.yaml'
OFFICIAL = '539fe69c617e5102a5677c771f6694d2ceef61d536dfe063ac3729b96ef405de'
LOG = '/tmp/envoy-diagnostic.jsonl'
URL = m.URL+'8082/api'
COMPOSE = ['docker','compose','-f','docker-compose.yml','-f','benchmark/compose.diagnostic.yaml']


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_config():
    if digest(ORIGINAL)!=OFFICIAL:
        raise ValueError('Original differs from official snapshot')
    text = D.read_text()
    start = text.index('                access_log:')
    end = text.index('                route_config:',start)
    if (text[:start]+text[end:]).split('\nadmin:')[0].rstrip()!=ORIGINAL.read_text().rstrip():
        raise ValueError('Unexpected routing change')
    if text.split('\nadmin:')[1].strip()!='address:\n    socket_address: {address: 127.0.0.1, port_value: 9901}':
        raise ValueError('Unexpected admin address')
    merged = json.loads(m.command(*COMPOSE,'config','--format','json'))['services']['envoy']
    if any(str(p['target'])=='9901' for p in merged['ports']):
        raise ValueError('Published admin')
    image = m.command('docker','inspect','envoy-lb','--format','{{.Image}}')
    if image != m.command('docker','image','inspect',merged['image'],'--format','{{.Id}}'):
        raise ValueError('Image tag drift')
    m.command('docker','run','--rm','--network','none','-v',str(D)+':/etc/envoy/envoy.yaml:ro',
              '-v',str(B.parent/'certs')+':/etc/lb-certs:ro','--entrypoint','envoy',image,
              '--mode','validate','-c','/etc/envoy/envoy.yaml')
    return image


class Wire:
    def __init__(self,data):
        self.data=data

    def makefile(self,*args):
        return io.BytesIO(self.data)


def counters(container):
    req = b'GET /stats?type=Counters HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n'
    raw = subprocess.check_output(['docker','exec','-i',container,'bash','-ec',
        'exec 3<>/dev/tcp/127.0.0.1/9901; cat >&3; cat <&3'],input=req,timeout=10)
    response = http.client.HTTPResponse(Wire(raw))
    response.begin()
    if response.status!=200:
        raise ValueError(response.status)
    stats = {}
    for line in response.read().decode().splitlines():
        name,value = line.rsplit(': ',1)
        stats[name]=int(value)
    if 'http.ingress_http.downstream_rq_total' not in stats:
        raise ValueError('missing HTTP counters')
    return stats


def delta(before,after):
    return {k:after[k]-before[k] if k in before and k in after else None
            for k in sorted(before.keys()|after.keys())}


def events(log):
    return [json.loads(unquote(s)) for s in re.findall(r'DIAG_EVENT=([^"\s]+)',log)]


def size(container):
    return int(m.command('docker','exec',container,'wc','-c',LOG).split()[0])


def measure(root,remote,container,row,seconds):
    folder=root/row['id']
    before=counters(container)
    offset=size(container)
    start=time.time()
    try:
        m.execute(root,remote,row,seconds)
    finally:
        m.save(folder/'before.json',before)
        after=counters(container)
        end=time.time()
        m.save(folder/'after.json',after)
        changes=delta(before,after)
        m.save(folder/'delta.json',changes)
        time.sleep(2)
        raw=m.command('docker','exec',container,'tail','-c','+'+str(offset+1),LOG)
        (folder/'envoy.jsonl').write_text(raw+'\n' if raw else '',encoding='utf8')
        m.save(folder/'capture.json',dict(start=start,end=end,offset=offset,
               counter_reset=any(x is not None and x<0 for x in changes.values())))
        log=folder/'execution.log'
        if log.exists():
            errors=events(log.read_text(encoding='utf-8-sig',errors='replace'))
            with (folder/'errors.jsonl').open('w',encoding='utf8') as f:
                for item in errors:
                    print(json.dumps(item,ensure_ascii=True),file=f)
            row['error_events']=len(errors)
        if row.get('error_events') is None or row['error_events']!=row.get('non200'):
            row['notes']+=' / verify client event count'
            row['status']='FAILED'
        m.save(folder/'status.json',row)
    if row.get('exit_code')!=0 or 'requests' not in row:
        raise RuntimeError('Incomplete k6 execution')


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['check','run'],default='check',nargs='?')
    args=parser.parse_args()
    m.require_lab()
    image=check_config()
    for name in m.NAMES:
        if m.command('docker','inspect',name,'--format','{{.State.Running}}')!='true':
            raise RuntimeError(name)
    ssh=['ssh',*m.SSH,m.HOST]
    client=m.command(*ssh,'set -e; k6 version; python3 --version; uname -a; nproc; free -m')
    subprocess.run([*ssh,'k6 inspect -'],input=JS.read_bytes(),check=True,timeout=20,stdout=subprocess.DEVNULL)
    if m.command(*ssh,'curl -sS -o /dev/null -w "%{http_code}" --max-time 5 '+URL)!='200':
        raise RuntimeError('Endpoint check failed')
    print('Validated compose, Envoy, client, k6 and GET /api')
    if args.mode=='check':
        return
    info=json.loads(m.command('docker','inspect','envoy-lb'))[0]
    cid=info['Id']
    if info['HostConfig']['NetworkMode']=='host' or any(k.startswith('9901/') for k in info['NetworkSettings']['Ports']):
        raise RuntimeError('Unsafe admin exposure')
    if m.command('docker','exec',cid,'sha256sum','/etc/envoy/envoy.yaml').split()[0]!=digest(D):
        raise RuntimeError('Diagnostic configuration is not mounted')
    counters(cid)
    size(cid)
    rid=time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())+'-'+uuid.uuid4().hex
    root=B/'results/envoy-diagnostic'/rid
    remote='load-balancer-benchmark/envoy-diagnostic/'+rid
    meta=dict(kind='diagnostic only, logging overhead',id=rid,client=client,ssh=m.HOST,
              shared_physical_laptop=True,url=URL,image=image,container=cid,original=OFFICIAL,
              diagnostic=digest(D),git=m.command('git','rev-parse','HEAD'),start=time.time(),
              vus=200,seconds=30,repeats=3,warmup=5,cooldown=10,status='INCOMPLETE')
    root.mkdir(parents=True)
    print(rid,flush=True)
    rows=[]
    try:
        m.save(root/'metadata.json',meta)
        for src in [D,JS,B/'compose.diagnostic.yaml',Path(__file__),B/'rest_matrix.py',B/'rest_worker.py']:
            (root/src.name).write_bytes(src.read_bytes())
        m.command(*ssh,'mkdir -p load-balancer-benchmark/envoy-diagnostic && mkdir '+remote)
        for local,target in [(JS.name,'rest-api.js'),('rest_worker.py','rest_worker.py')]:
            m.command('scp',*m.SSH,str(root/local),m.HOST+':'+remote+'/'+target)
        for i in range(1,4):
            if i>1:
                time.sleep(10)
            row=dict(id=f'envoy-200vu-r{i}',lb='envoy',vus=200,repeat=i)
            measure(root,remote,cid,dict(row,id='warm-'+row['id']),5)
            rows.append(row)
            measure(root,remote,cid,row,30)
            m.report(root,rows)
        meta['status']='COMPLETE'
    finally:
        meta['end']=time.time()
        m.save(root/'metadata.json',meta)
        if rows:
            m.report(root,rows)


if __name__=='__main__':
    main()
