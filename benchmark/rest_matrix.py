import argparse
import ipaddress
import os
import csv
import json
import math
from pathlib import Path
import re
import statistics
import subprocess as sp
import threading
import time
import uuid

BASE = Path(__file__).resolve().parent
PORTS = dict(nginx=8080, haproxy=8081, envoy=8082)
NAMES = [x+'-lb' for x in PORTS]+['backend-1','backend-2']
SSH = ['-oBatchMode=yes','-oStrictHostKeyChecking=yes','-oConnectTimeout=6',
       '-oServerAliveInterval=5','-oServerAliveCountMax=2']
HOST = os.environ.get('LB_SSH_HOST', '')
WINDOWS_IP = os.environ.get('LB_WINDOWS_IP', '')
URL = f'http://{WINDOWS_IP}:'


REMOTE = 'load-balancer-benchmark/runs/'

def require_lab():
    if not re.fullmatch(r'(?:[A-Za-z0-9_][A-Za-z0-9_.-]*@)?[A-Za-z0-9][A-Za-z0-9_.-]*', HOST):
        raise SystemExit('Set LB_SSH_HOST to user@host or an SSH alias.')
    try:
        ipaddress.IPv4Address(WINDOWS_IP)
    except ValueError:
        raise SystemExit('Set LB_WINDOWS_IP to the Windows LAN IPv4 address.') from None


def save(path, obj):
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding='utf8')


def read(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def command(*args):
    p = sp.run(args, cwd=BASE.parent, stdout=sp.PIPE, stderr=sp.PIPE,
               encoding='utf8', errors='replace', timeout=35)
    if p.returncode:
        raise RuntimeError(str(args)+' '+p.stderr+p.stdout)
    return p.stdout.strip()


def plan(loads, repeats, lbs):
    for i,v in enumerate(loads):
        for r in range(repeats):
            k = (i+r)%len(lbs)
            for lb in lbs[k:]+lbs[:k]:
                yield dict(lb=lb,vus=v,repeat=r+1)


def metrics(path):
    m = read(path)['metrics']
    def get(key):
        return m[key].get('values',m[key])
    h,c,e = map(get,['http_reqs','checks','http_req_failed'])
    d = get('http_req_duration')
    result = dict(requests=h['count'],iterations=get('iterations')['count'],rps=h['rate'],
                  http200=c['passes'],non200=c['fails'],error_rate=e.get('value',e.get('rate')))
    for key, label in zip(['avg','med','min','max','p(90)','p(95)'],
                          ['avg','median','min','max','p90','p95']):
        result[label+'_ms'] = d[key]
    if any(type(x) not in (int,float) or not math.isfinite(x) or x<0 for x in result.values()):
        raise ValueError('invalid numeric metric')
    n = result['requests']
    if not n or result['error_rate']>1 or result['rps']==0:
        raise ValueError('invalid rate or count')
    warnings = []
    if n != result['iterations'] or n != c['passes']+c['fails']:
        warnings.append('requests != iterations or checks')
    if c['fails'] or result['error_rate']:
        warnings.append('HTTP errors')
    return result,warnings


def mib(s):
    value, unit = re.fullmatch(r'([0-9.]+)([KMGT]?i?B)',s.split()[0]).groups()
    return float(value)*1024**(['B','KiB','MiB','GiB','TiB'].index(unit)-2)


def host_stat():
    import ctypes as ct
    idle,kernel,user = (ct.c_ulonglong() for _ in range(3))
    mem = (ct.c_ulonglong*8)()
    mem[0] = ct.sizeof(mem)
    api = ct.windll.kernel32
    if not api.GetSystemTimes(ct.byref(idle),ct.byref(kernel),ct.byref(user)) or not api.GlobalMemoryStatusEx(mem):
        raise ct.WinError()
    return idle.value,kernel.value+user.value,(mem[1]-mem[2])/1048576


def monitor(path, stop, errors):
    try:
        with path.open('w',buffering=1) as f:
            while not stop.is_set():
                start = time.time()
                idle,total,_ = host_stat()
                raw = command('docker','stats','--no-stream','--format','{{json .}}',*NAMES)
                idle2,total2,ram = host_stat()
                end = time.time()
                print(json.dumps(dict(name="windows",start=start,t=end,ram=ram,
                      cpu=100*(1-(idle2-idle)/(total2-total)))),file=f)
                for line in raw.splitlines():
                    d = json.loads(line)
                    print(json.dumps(dict(name=d['Name'],start=start,t=end,
                          cpu=float(d['CPUPerc'].rstrip('%')),ram=mib(d['MemUsage']),raw=d)),file=f)
    except Exception as exc:
        errors.append('docker monitor '+str(exc))


def resources(folder, row, warnings):
    w = read(folder/'window.json')
    row.update(start=w['start'],end=w['end'],exit_code=w['code'])
    if w['code'] or w['end']<=w['start']:
        warnings.append('invalid k6 window or exit')
    for file,names,a,b in [('ubuntu.jsonl',['client'],w['start'],min(w['end'],w['start']+row['seconds'])),
                           ('docker.jsonl',NAMES+['windows'],row['host_start'],min(row['host_end'],row['host_start']+row['seconds']))]:
        path = folder/file
        data = [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []
        for name in names:
            samples = [x for x in data if x.get('name','client')==name
                       and a<=x.get('start',x['t'])<=x['t']<=b]
            row[name+'_samples'] = len(samples)
            times = [a]+[x['t'] for x in samples]+[b]
            if not samples or max(y-x for x,y in zip(times,times[1:])) > (2.5 if name=='client' else 6):
                warnings.append('missing samples/gap '+name)
            if samples:
                for key in ['cpu','ram']:
                    values = [x[key] for x in samples]
                    row[name+'_'+key+'_avg'] = statistics.mean(values)
                    row[name+'_'+key+'_max'] = max(values)
                if name=='client' and row['client_cpu_max']>=95:
                    warnings.append('client CPU >=95%')


def report(root, rows):
    groups = []
    for lb,v in sorted({(r['lb'],r['vus']) for r in rows}):
        runs = [r for r in rows if (r['lb'],r['vus'])==(lb,v)]
        for key in sorted(set().union(*runs)-{'repeat','vus','start','end','host_start','host_end','exit_code'}):
            vals = [r[key] for r in runs if type(r.get(key)) in (float,int)]
            if vals:
                groups.append(dict(lb=lb,vus=v,metric=key,n=len(vals),mean=statistics.mean(vals),
                                   sd=statistics.stdev(vals) if len(vals)>1 else None))
    lines = ['# REST API','', 'Shared physical laptop. CPU %, RAM MiB, error_rate 0–1, UTC epoch seconds.',
             'Sample SD. Mean p95_ms averages per-run P95, not pooled requests.',
             'Includes available values even for failed runs. Check status and n before comparison.',
             'Client and backends may limit throughput.','']
    for title,data in [('runs',rows),('groups',groups)]:
        save(root/(title+'.json'),data)
        keys = list(dict.fromkeys(k for r in data for k in r))
        with (root/(title+'.csv')).open('w',newline='',encoding='utf-8-sig') as f:
            writer = csv.DictWriter(f,keys)
            writer.writeheader()
            writer.writerows(data)
        if title=='runs':
            keys = ['id','status','requests','rps','avg_ms','p95_ms','error_rate','http200','notes']
        if data:
            lines += ['## '+title,'','|'+'|'.join(keys)+'|','|'+'---|'*len(keys)]
            for r in data:
                lines.append('|'+'|'.join(str(r.get(k,'') if r.get(k)!=None else '').replace('|','/').replace('\n',' ') for k in keys)+'|')
            lines.append('')
    (root/'report.md').write_text('\n'.join(lines),encoding='utf8')


def execute(root, remote, row, seconds):
    folder = root/row['id']
    folder.mkdir()
    issues = []
    row.update(status='FAILED',seconds=seconds)
    save(folder/'status.json',row)
    stop = threading.Event()
    worker = threading.Thread(target=monitor,args=(folder/'docker.jsonl',stop,issues))
    cmd = f"cd {remote} && exec python3 rest_worker.py {folder.name} {URL}{PORTS[row['lb']]} {row['vus']} {seconds}"
    try:
        with (folder/'ssh.log').open('w') as log:
            p = sp.Popen(['ssh',*SSH,HOST,cmd],stdin=sp.PIPE,stdout=sp.PIPE,stderr=log)
            try:
                if p.stdout.readline().strip()!=b'START':
                    raise RuntimeError('worker startup failed, see ssh.log')
                row['host_start'] = time.time()
                worker.start()
                rc = p.wait(timeout=seconds+75)
                row['host_end'] = time.time()
                if rc:
                    issues.append('SSH/k6 exit '+str(rc))
            finally:
                stop.set()
                p.stdin.close()
                if p.poll() is None:
                    try:
                        p.wait(7)
                    except sp.TimeoutExpired:
                        p.kill()
                        p.wait()
                p.stdout.close()
                if worker.ident is not None:
                    worker.join()
    except KeyboardInterrupt:
        issues.append('interrupted')
        raise
    except Exception as exc:
        issues.append(str(exc))
    finally:
        try:
            command('scp',*SSH,'-r',HOST+':'+remote+'/'+folder.name,str(root))
        except Exception as exc:
            issues.append(str(exc))
        try:
            values, problems = metrics(folder/'k6.json')
            row.update(values)
            issues.extend(problems)
        except Exception as exc:
            issues.append('invalid summary '+str(exc))
        failed = bool(issues)
        try:
            resources(folder,row,issues)
        except Exception as exc:
            issues.append('monitor/window '+str(exc))
            failed = True
        if not failed and row['exit_code']==0 and row['end']>row['start']:
            row['status'] = 'WARN' if issues else 'OK'
        row['notes'] = ' / '.join(issues)
        save(folder/'status.json',row)
        print(folder.name,row['status'],ascii(row['notes']),flush=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('mode',choices=['plan','preflight','run'],nargs='?',default='plan')
    parser.add_argument('--loads',type=int,nargs='+',default=[10,50,100,200])
    parser.add_argument('--lbs',choices=list(PORTS),nargs='+',default=list(PORTS))
    for name,default in [('seconds',30),('repeats',3),('warmup',5),('rest',10)]:
        parser.add_argument('--'+name,type=int,default=default)
    a = parser.parse_args()
    if min(*a.loads,a.seconds,a.repeats,a.warmup,a.rest)<1:
        parser.error('positive parameters required')
    schedule = list(plan(a.loads,a.repeats,a.lbs))
    for i,r in enumerate(schedule,1):
        r['id'] = f"{i:03}-{r['lb']}-{r['vus']}vu-r{r['repeat']}"
    if a.mode=='plan':
        print(*[r['id'] for r in schedule],sep='\n')
        return 0
    require_lab()
    rid = time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())+'-'+uuid.uuid4().hex
    root = BASE/'results'/'rest-matrix'/rid
    remote = REMOTE+rid
    meta = dict(id=rid,start=time.time(),config=vars(a),plan=schedule,client=HOST,url=URL,
                ports=PORTS,shared_physical_laptop=True,vm='VMware bridged',status='FAILED',
                git=command('git','rev-parse','HEAD'),tree=command('git','status','--porcelain'))
    root.mkdir(parents=True)
    print(root.relative_to(BASE.parent),flush=True)
    rows = []
    try:
        save(root/'metadata.json',meta)
        meta['windows'] = command('powershell.exe','-NoProfile','-Command',
            'Get-CimInstance Win32_Processor | Format-List Name,NumberOfLogicalProcessors; Get-CimInstance Win32_OperatingSystem | Format-List Caption,Version,TotalVisibleMemorySize')
        meta['docker'] = command('docker','version')
        meta['compose'] = command('docker','compose','ps')
        meta['images'] = command('docker','inspect','--format','{{.Name}} {{.Image}} {{.State.Running}}',*NAMES)
        if sum(s.endswith(' true') for s in meta['images'].splitlines())!=5:
            raise RuntimeError('containers inactive')
        for name in ['rest-api.js','rest_worker.py','rest_matrix.py','../docker-compose.yml',
                     '../nginx/nginx.conf','../haproxy/haproxy.cfg','../envoy/envoy.yaml']:
            (root/Path(name).name).write_bytes((BASE/name).read_bytes())
        meta['ubuntu'] = command('ssh',*SSH,HOST,
            'set -e; uname -a; cat /etc/os-release; python3 --version; k6 version; nproc; free -m; uptime; test -d ~/load-balancer-benchmark')
        meta['endpoints'] = {}
        for lb in a.lbs:
            code = command('ssh',*SSH,HOST,'curl -sS -o /dev/null --max-time 5 -w "%{http_code}" '+URL+str(PORTS[lb])+'/api')
            meta['endpoints'][lb] = code
            if code!='200':
                raise RuntimeError(lb+' HTTP '+code)
        if a.mode=='run':
            command('ssh',*SSH,HOST,'mkdir -p load-balancer-benchmark/runs && mkdir '+remote)
            command('scp',*SSH,str(root/'rest-api.js'),str(root/'rest_worker.py'),HOST+':'+remote+'/')
            meta['status']='RUNNING'
            save(root/'metadata.json',meta)
            for index,item in enumerate(schedule):
                if index:
                    time.sleep(a.rest)
                warm = dict(item,id='warm-'+item['id'])
                execute(root,remote,warm,a.warmup)
                if warm['status']=='FAILED':
                    raise RuntimeError('warm-up failed '+warm['id'])
                row = item.copy()
                rows.append(row)
                execute(root,remote,row,a.seconds)
                report(root,rows)
                if 'end' not in row or row.get('exit_code')!=0:
                    raise RuntimeError('cannot confirm normal k6 completion')
        meta['status']='OK' if all(r['status']=='OK' for r in rows) else 'REVIEW'
        return int(meta['status']!='OK')
    except (Exception,KeyboardInterrupt) as exc:
        meta.update(status='FAILED',error=repr(exc))
        print(ascii(exc))
        return 1
    finally:
        meta['end']=time.time()
        save(root/'metadata.json',meta)
        if rows:
            report(root,rows)


if __name__=='__main__':
    raise SystemExit(main())
