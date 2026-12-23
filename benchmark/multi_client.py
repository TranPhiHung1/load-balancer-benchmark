"""Two client REST benchmark. No deployment changes."""
import statistics
import argparse
import ctypes
import json
import math
from pathlib import Path
import queue
import re
import shutil
import subprocess as sp
import sys
import threading
import time
import uuid
from contextlib import ExitStack

import rest_matrix as m
from envoy_diagnostic import events
from multi_worker import stop

B=m.BASE
SSH=['ssh',*m.SSH,m.HOST]
CLIENTS=['windows','ubuntu']
FILES=['multi_worker.py','rest_matrix.py','multi-client.js','envoy-diagnostic.js','rest_worker.py']
LIMIT=.1


def combine(a,b):
    pair=a,b
    for x in pair:
        if x['end']<=x['start'] or x['count']<=0 or x['requests']<=0:
            raise ValueError('invalid client window/count')
    n=sum(x['requests'] for x in pair)
    count=sum(x['count'] for x in pair)
    failures=sum(x['failed'] for x in pair)
    start=max(x['start'] for x in pair)
    end=min(x['end'] for x in pair)
    span=max(x['end'] for x in pair)-min(x['start'] for x in pair)
    overlap=max(0,end-start)
    return dict(requests=n,failed=failures,http200=a['http200']+b['http200'],
                non200=a['non200']+b['non200'],error_rate=failures/n,
                avg_ms=sum(x['avg_ms']*x['count'] for x in pair)/count,
                latency_samples=count,span_s=span,overlap_s=overlap,overlap_ratio=overlap/span,
                skew_ms=1000*abs(a['start']-b['start']),rps=n/span)


def parse(folder,offset,notes):
    data,w=m.metrics(folder/'k6.json')
    notes.extend(folder.name+' '+msg for msg in w)
    log=(folder/'execution.log').read_text(encoding='utf8',errors='replace')
    errors=events(log)
    with (folder/'errors.jsonl').open('w',encoding='utf8') as f:
        for event in errors:
            print(json.dumps(event),file=f)
    start=int(re.search(r'SCENARIO_MS=(\d+)',log)[1])/1000-offset
    raw=m.read(folder/'k6.json')['metrics']
    trend=raw['http_req_duration']
    trend=trend.get('values',trend)
    count=trend['count']
    data.update(p99_ms=trend['p(99)'],p99_9_ms=trend['p(99.9)'])
    failed=raw['http_req_failed']
    failed=failed.get('values',failed)['passes']
    n=data['requests']
    if count!=n or failed!=data['non200'] or len(errors)!=data['non200'] or not math.isclose(failed/n,data['error_rate'],abs_tol=1e-8):
        notes.append(folder.name+' count mismatch')
    proc=m.read(folder/'process.json')
    if proc['code'] or start<proc['start']-offset-.05 or start+n/data['rps']>proc['end']-offset+.2:
        raise ValueError('invalid process window')
    if (folder/'barrier.json').exists():
        first=int(re.search(r'FIRST_MS=(\d+)',log)[1])/1000-offset
        data['first']=first
        data['startup_gap_ms']=(first-start)*1000
    data.update(count=count,failed=failed,start=start,end=start+n/data['rps'])
    m.save(folder/'metrics.json',data)
    return data


def sync(p):
    answers=queue.Queue()
    def reader():
        for _ in range(7):
            answers.put(p.stdout.readline())
    threading.Thread(target=reader,daemon=True).start()
    points=[]
    for _ in range(7):
        t=time.time()
        p.stdin.write(b'ping\n')
        p.stdin.flush()
        peer=float(answers.get(timeout=12))
        e=time.time()
        points.append((e-t,peer-(t+e)/2))
    return points


def cleanup(p):
    try:
        p.stdin.close()
    except OSError:
        pass
    try:
        p.wait(10)
    except sp.TimeoutExpired:
        stop(p)
    p.stdout.close()


def heartbeat(workers,deadline,alerts=None):
    while time.time()<deadline:
        if alerts:
            raise RuntimeError('monitor unavailable '+str(alerts))
        pending=False
        for p in workers:
            if p.poll() is None:
                pending=True
                try:
                    p.stdin.write(b'.')
                    p.stdin.flush()
                except BrokenPipeError:
                    p.wait(2)
            if p.returncode:
                raise RuntimeError('worker failed '+str(p.returncode))
        if not pending:
            return
        time.sleep(.25)
    raise TimeoutError('pair deadline')


def launch(root,remote,row,folder,alerts=None):
    args=[row['id'],m.URL+str(m.PORTS[row['lb']]),str(row['vus']//2),str(row['seconds'])]
    commands=[[sys.executable,'-B','multi_worker.py',*args],
              [*SSH,'cd '+remote+' && exec python3 -B multi_worker.py '+' '.join(args)]]
    workers=[]
    with ExitStack() as stack:
        for name,cmd in zip(CLIENTS,commands):
            log=stack.enter_context((folder/(name+'.log')).open('wb'))
            p=sp.Popen(cmd,cwd=root/'windows',stdin=sp.PIPE,stdout=sp.PIPE,stderr=log)
            stack.callback(cleanup,p)
            workers.append(p)
        probes=[sync(p) for p in workers]
        m.save(folder/'clock.json',dict(zip(CLIENTS,probes)))
        rtt,offset=min(probes[1])
        row.update(rtt_ms=rtt*1000,offset_ms=offset*1000)
        if rtt>LIMIT or abs(offset)>1:
            raise RuntimeError('check clock synchronization or network')
        target=time.time()+4
        row['target']=target
        for p,shift in zip(workers,[0,offset]):
            p.stdin.write(f'{target+shift}\n'.encode())
            p.stdin.flush()
        heartbeat(workers,target+row['seconds']+55,alerts)


def contained(samples,lo,hi):
    return [x for x in samples if 'start' in x and lo<=x['start']<x['t']<=hi]


def collect(folder,row,notes):
    off=row['offset_ms']/1000
    clients=[]
    for name,shift in zip(CLIENTS,[0,off]):
        client=parse(folder/name,shift,notes)
        clients.append(client)
        row.update({name+'_'+k:v for k,v in client.items()})
    a,b=clients
    row.update(combine(a,b))
    row['first_skew_ms']=abs(a['first']-b['first'])*1000
    if row['first_skew_ms']>100 or row['skew_ms']>100 or row['overlap_ratio']<.95 or row['overlap_s']<row['seconds']*.95:
        notes.append('check synchronization')
    lo=max(a['start'],b['start'])
    hi=min(a['end'],b['end'])
    shutil.copyfile(folder/'ubuntu/ubuntu.jsonl',folder/'ubuntu.jsonl')
    m.save(folder/'window.json',dict(start=lo,end_estimated=hi,ubuntu_offset_s=off,
        method='scenario start + http_reqs.count / rate; Docker intervals are CLI bounds only'))
    system=[json.loads(x) for x in (folder/'docker.jsonl').read_text().splitlines()]
    ubuntu=[json.loads(x) for x in (folder/'ubuntu.jsonl').read_text().splitlines()]
    samples=contained(ubuntu,lo+off,hi+off)
    for name in CLIENTS+m.NAMES:
        remote=name=='ubuntu'
        valid=samples if remote else contained([x for x in system if x['name']==name],lo,hi)
        row[name+'_samples']=len(valid)
        times=[lo]+[x['t']-(off if remote else 0) for x in valid]+[hi]
        if not valid or max(b-a for a,b in zip(times,times[1:]))>(2.5 if remote else 6):
            notes.append('missing samples/gap '+name)
        if not valid:
            continue
        for key in ['cpu','ram']:
            vals=[x[key] for x in valid]
            row[name+'_'+key+'_avg']=statistics.mean(vals)
            row[name+'_'+key+'_max']=max(vals)
        if name in CLIENTS and row[name+'_cpu_max']>=95:
            notes.append(name+' CPU >=95%')
    for name,shift in zip(CLIENTS,[0,off]):
        data=[json.loads(x) for x in (folder/name/'k6-process.jsonl').read_text().splitlines()]
        valid=contained(data,lo+shift,hi+shift)
        prefix=name+'_k6_'
        row[prefix+'samples']=len(valid)
        if not valid:
            notes.append('missing process samples '+name)
            continue
        for key in ['cpu','ram']:
            vals=[x[key] for x in valid]
            row[prefix+key+'_avg']=statistics.mean(vals)
            row[prefix+key+'_max']=max(vals)
        row[name+'_guard_free_min']=min(x['available'] for x in valid)
        row[name+'_guard_cpu_max']=max(x['host_cpu'] for x in valid)
    if samples:
        row['ubuntu_available_min']=min(x['available_mib'] for x in samples)
        row['ubuntu_swap_max']=max(x['swap'] for x in samples)
        for i,minutes in enumerate([1,5,15]):
            row[f'load{minutes}_max']=max(x['load'][i] for x in samples)
    if 'windows_ram_max' in row:
        row['windows_available_min']=row['physical_mib']-row['windows_ram_max']
    if samples and max(s['swap'] for s in samples)>0:
        notes.append('Ubuntu swap in use')
    if row.get('windows_ram_max',0)>row['physical_mib']-2048:
        notes.append('Windows available RAM <2GiB')
    if row.get('ubuntu_ram_max',0)>row['ubuntu_mib']-256:
        notes.append('Ubuntu available RAM <256MiB')
    if samples and max(s['load'][0] for s in samples)>=4:
        notes.append('Ubuntu load1 >=4 vCPUs')
    if row['overlap_s']==0:
        raise ValueError('disjoint windows')


def measure(root,remote,row):
    folder=root/row['id']
    folder.mkdir()
    notes=[]
    row['status']='FAILED'
    m.save(folder/'status.json',row)
    done=threading.Event()
    thread=threading.Thread(target=m.monitor,args=(folder/'docker.jsonl',done,notes))
    thread.start()
    try:
        try:
            launch(root,remote,row,folder,notes)
        finally:
            done.set()
            thread.join()
            local=root/'windows'/row['id']
            if local.exists():
                local.rename(folder/'windows')
            try:
                m.command('scp',*m.SSH,'-r',m.HOST+':'+remote+'/'+row['id'],str(folder/'ubuntu'))
            except Exception as exc:
                notes.append(str(exc))
        collect(folder,row,notes)
        row['status']='FAILED' if row['failed'] or row['non200'] else ('WARN' if notes else 'OK')
    except BaseException as exc:
        notes.append(repr(exc))
        raise
    finally:
        row['notes']=' / '.join(notes)
        m.save(folder/'status.json',row)
        print(row['id'],row['status'],ascii(row['notes']),flush=True)


def preflight(root,meta):
    meta['windows_k6']=m.command('k6','version')
    meta['ubuntu_k6']=m.command(*SSH,'k6 version')
    if meta['windows_k6'].split(' (commit/')[-1].split(',')[0]!=meta['ubuntu_k6'].split(' (commit/')[-1].split(',')[0]:
        raise ValueError('k6 commit mismatch')
    meta['ubuntu']=m.command(*SSH,'set -e; uname -a; python3 --version; nproc; free -m; uptime')
    meta['ubuntu_mib']=int(m.command(*SSH,"awk '/MemTotal/ {print int($2/1024)}' /proc/meminfo"))
    mem=(ctypes.c_ulonglong*8)()
    mem[0]=ctypes.sizeof(mem)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(mem):
        raise ctypes.WinError()
    meta.update(physical_mib=mem[1]/1048576,available_mib=mem[2]/1048576)
    meta['windows']=m.command('powershell.exe','-NoProfile','-Command',
        'Get-CimInstance Win32_Processor | Format-List Name,NumberOfLogicalProcessors; Get-CimInstance Win32_OperatingSystem | Format-List Caption,Version')
    meta['docker']=m.command('docker','version')
    meta['containers']=m.command('docker','inspect','--format','{{.Id}} {{.Name}} {{.Image}} {{.State.Running}}',*m.NAMES)
    if sum(line.endswith(' true') for line in meta['containers'].splitlines())!=5:
        raise RuntimeError('container down')
    meta['probes']={}
    for name,port in {**m.PORTS,'backend-1':3001,'backend-2':3002}.items():
        url=m.URL+str(port)+'/api'
        for client in CLIENTS:
            args=['curl.exe','--noproxy','*','-fsS','--max-time','5',url] if client=='windows' else [*SSH,"curl --noproxy '*' -fsS --max-time 5 "+url]
            obj=json.loads(m.command(*args))
            meta['probes'][client+'_'+name]=obj
            valid=[i for i in [1,2] if obj==dict(message=f'Hello from Backend {i}',port=3000+i)]
            if not valid or (port<4000 and port!=obj['port']):
                raise ValueError(client+' invalid backend response '+name)
    remote='load-balancer-benchmark/multi-client/'+root.name
    meta['remote']=remote
    work=root/'windows'
    work.mkdir()
    for name in FILES:
        shutil.copyfile(B/name,work/name)
    for name in ['multi_client.py','rest_matrix.py','rest-api.js','envoy_diagnostic.py',
                 '../docker-compose.yml','../envoy/envoy.yaml','../nginx/nginx.conf','../haproxy/haproxy.cfg']:
        shutil.copyfile(B/name,root/Path(name).name)
    m.command('k6','inspect',str(work/'multi-client.js'))
    m.command(*SSH,'mkdir -p load-balancer-benchmark/multi-client && mkdir '+remote)
    m.command('scp',*m.SSH,*[str(work/name) for name in FILES],m.HOST+':'+remote+'/')
    m.command(*SSH,'cd '+remote+' && python3 -B -c "import multi_worker" && k6 inspect multi-client.js')
    from multi_worker import guard
    guard()
    m.command(*SSH,'cd '+remote+' && python3 -B -c "from multi_worker import guard; guard()"')
    return remote


STAGES={'A':(10,50),'B':(100,),'C':(200,)}


def schedule(mode,stage=None):
    if mode in ['sync-test','explore200']:
        return list(m.plan([2 if mode=='sync-test' else 200],1,['nginx']))
    if mode=='exploratory':
        return list(m.plan([100],1,['nginx']))
    if mode=='pilot':
        return list(m.plan([10],1,['nginx']))
    return [r for r in m.plan([10,50,100,200],3,list(m.PORTS))
            if stage is None or r['vus'] in STAGES[stage]]


def report(root,rows):
    m.report(root,rows)
    path=root/'report.md'
    lines=path.read_text(encoding='utf8').splitlines()
    first=lines.index('## runs')+2
    col=lines[first].split('|').index('p95_ms')
    for i in range(first,first+2+len(rows)):
        cells=lines[i].split('|')
        del cells[col]
        lines[i]='|'.join(cells)
    path.write_text('\n'.join(lines)+'\n',encoding='utf8')
    with (root/'report.md').open('a',encoding='utf8') as f:
        print('\n## Two clients on one laptop with Docker\n',file=f)
        print('End estimated from scenario start + count/rate. Docker times bound CLI collection only. FAILED rows retained. P95, P99 and P99.9 stay separate. CPU/RAM use overlap only.\n',file=f)
        print('|Run|Overlap s|Skew ms|Windows P95 ms|Ubuntu P95 ms|Windows P99 ms|Ubuntu P99 ms|Windows P99.9 ms|Ubuntu P99.9 ms|\n|---|---|---|---|---|---|---|---|---|',file=f)
        for r in rows:
            print('|'+'|'.join(str(r.get(k,'')) for k in ['id','overlap_s','skew_ms','windows_p95_ms','ubuntu_p95_ms','windows_p99_ms','ubuntu_p99_ms','windows_p99_9_ms','ubuntu_p99_9_ms'])+'|',file=f)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('mode',choices=['plan','check','pilot','exploratory','matrix','sync-test','explore200'],default='plan',nargs='?')
    parser.add_argument('--stage',choices=STAGES)
    args=parser.parse_args()
    mode=args.mode
    if args.stage and mode not in ('plan','matrix','check'):
        parser.error('--stage requires plan, check or matrix')
    plan=schedule(mode,args.stage)
    seconds=6 if mode=='sync-test' else (10 if mode=='pilot' else 30)
    for i,r in enumerate(plan,1):
        r.update(id=f"{i:03}-{r['lb']}-{r['vus']}vu-r{r['repeat']}",per_client=r['vus']//2,seconds=seconds)
    if mode=='plan':
        print(*plan,sep='\n')
        return
    m.require_lab()
    rid=time.strftime('%Y%m%dT%H%M%SZ',time.gmtime())+'-'+uuid.uuid4().hex
    root=B/'results/multi-client'/rid
    meta=dict(id=rid,stage=args.stage,executor="constant-vus",workload="GET /api",percentiles=[95,99,99.9],tool_version='multi-2.0-paused',profile=mode,mode='exploratory' if mode=='explore200' else mode,start=time.time(),status='INCOMPLETE',shared_physical_laptop=True,
              client=m.HOST,url=m.URL,ports=m.PORTS,warmup=5,cooldown=10,plan=plan,
              git=m.command('git','rev-parse','HEAD'),tree=m.command('git','status','--porcelain'))
    root.mkdir(parents=True)
    print(rid,flush=True)
    rows=[]
    try:
        remote=preflight(root,meta)
        m.save(root/'metadata.json',meta)
        if mode!='check':
            for i,item in enumerate(plan):
                if i:
                    time.sleep(10)
                row=dict(item,physical_mib=meta['physical_mib'],ubuntu_mib=meta['ubuntu_mib'])
                warm=dict(row,id='warm-'+item['id'],seconds=5)
                measure(root,remote,warm)
                if mode in ['sync-test','explore200','matrix'] and (warm['status']=='FAILED' or
                        'check synchronization' in warm['notes'] or 'missing' in warm['notes'] or
                        warm['windows_guard_free_min']<2048 or warm['ubuntu_guard_free_min']<256 or
                        warm['windows_cpu_avg']>=98 or warm['ubuntu_cpu_avg']>=98):
                    raise RuntimeError('warmup safety gate failed')
                if mode=='exploratory' and (warm['status']=='FAILED' or not warm.get('windows_samples') or not warm.get('ubuntu_samples')):
                    raise RuntimeError('unsafe warmup')
                row['warmup']=warm['status']
                rows.append(row)
                measure(root,remote,row)
                report(root,rows)
        meta['status']='REVIEW' if any(r['status']!='OK' or r['warmup']!='OK' for r in rows) else 'OK'
    except BaseException as exc:
        meta['error']=repr(exc)
        raise
    finally:
        meta['end']=time.time()
        m.save(root/'metadata.json',meta)
        if rows:
            report(root,rows)


if __name__=='__main__':
    main()
