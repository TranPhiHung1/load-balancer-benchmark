"""Paired worker. stdin is a lease, EOF or missed heartbeat cancels k6."""
import json
import os
from pathlib import Path
import subprocess as sp
import sys
import threading
import time

from rest_worker import cpu, sample
from rest_matrix import host_stat


def available():
    if os.name=='nt':
        import ctypes
        mem=(ctypes.c_ulonglong*8)()
        mem[0]=ctypes.sizeof(mem)
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(mem):
            raise ctypes.WinError()
        return mem[2]/1048576
    return int(Path('/proc/meminfo').read_text().split('MemAvailable:')[1].split()[0])/1024


def guard():
    free=available()
    if free<(1024 if os.name=='nt' else 128):
        raise MemoryError(f'critical available RAM {free:.1f} MiB')


def stop(p):
    if p.poll() is None:
        p.terminate()
        try:
            p.wait(3)
        except sp.TimeoutExpired:
            p.kill()
            p.wait()


def process_stats(p):
    if os.name!='nt':
        fields=Path(f'/proc/{p.pid}/stat').read_text().rsplit(')',1)[1].split()
        return (int(fields[11])+int(fields[12]))/os.sysconf('SC_CLK_TCK'),int(fields[21])*os.sysconf('SC_PAGE_SIZE')/1048576
    import ctypes as c
    handle=c.c_void_p(int(p._handle))
    times=[c.c_ulonglong() for _ in range(4)]
    mem=(c.c_size_t*12)()
    mem[0]=c.sizeof(mem)
    if not c.windll.kernel32.GetProcessTimes(handle,*map(c.byref,times)) or not c.windll.psapi.GetProcessMemoryInfo(handle,mem,c.sizeof(mem)):
        raise c.WinError()
    return (times[2].value+times[3].value)/1e7,mem[2]/1048576


def host():
    if os.name=='nt':

        idle,total,_=host_stat()
        return total,idle
    return cpu()


def streak(n,usage):
    n=n+1 if usage>=98 else 0
    if n>=5:
        raise RuntimeError('host CPU >=98% for five consecutive intervals')
    return n


def control(port,resume=False):
    import http.client
    h=http.client.HTTPConnection('127.0.0.1',port,timeout=.5)
    try:
        body=json.dumps(dict(data=dict(type='status',id='default',attributes=dict(paused=False))))
        h.request('PATCH' if resume else 'GET','/v1/status',body if resume else None)
        response=h.getresponse()
        if response.status!=200:
            raise RuntimeError(response.status)
        return json.loads(response.read())['data']['attributes']
    finally:
        h.close()


def supervise(cmd, target, seconds, folder, lease=5, port=None):
    cancelled = threading.Event()
    last = [time.monotonic()]

    def listen():
        while os.read(0, 1):
            last[0] = time.monotonic()
        cancelled.set()

    threading.Thread(target=listen, daemon=True).start()
    def check():
        if cancelled.is_set() or time.monotonic()-last[0]>lease:
            raise RuntimeError('controller disconnected')
    folder.mkdir()
    os.chdir(folder)
    with open('execution.log','wb') as out, open('ubuntu.jsonl','w',buffering=1) as samples:
        while not port and time.time()<target:
            check()
            cancelled.wait(min(.02,max(0,target-time.time())))
        check()
        guard()
        started=time.time()
        p=sp.Popen(cmd,stdout=out,stderr=sp.STDOUT,stdin=sp.DEVNULL)
        try:
            if port:
                while True:
                    check()
                    if p.poll() is not None or time.time()>target-1:
                        raise RuntimeError('k6 not ready in time')
                    try:
                        state=control(port)
                        if state['paused'] and state['status']==4 and state['vus-max']==int(cmd[cmd.index('--vus')+1]):
                            break
                    except OSError:
                        pass
                    cancelled.wait(.05)
                ready=time.time()
                guard()
                cancelled.wait(max(0,target-time.time()))
                check()
                sent=time.time()
                if control(port,True)['paused']:
                    raise RuntimeError('resume failed')
                Path('barrier.json').write_text(json.dumps(dict(ready=ready,target=target,sent=sent,ack=time.time(),state=state)))
            left=time.time()
            prev=host()
            before,rss=process_stats(p)
            tick=time.monotonic()
            high=0
            with open('k6-process.jsonl','w',buffering=1) as log:
                while p.poll() is None:
                    check()
                    if time.time()>target+seconds+45:
                        raise TimeoutError('k6 timeout')
                    if time.monotonic()-tick>=1:
                        guard()
                        right=time.time()
                        try:
                            now,rss=process_stats(p)
                        except OSError:
                            if p.poll() is not None:
                                break
                            raise
                        current=time.monotonic()
                        if os.name=='nt':
                            cur=host()
                        else:
                            cur,row=sample(prev)
                            row.update(start=left,available_mib=available())
                            print(json.dumps(row),file=samples)
                        usage=100*(1-(cur[1]-prev[1])/(cur[0]-prev[0]))
                        print(json.dumps(dict(pid=p.pid,start=left,t=time.time(),cpu=100*(now-before)/(current-tick),
                            ram=rss,host_cpu=usage,available=available())),file=log)
                        high=streak(high,usage)
                        prev,left,before,tick=cur,right,now,current
                    cancelled.wait(.03)
        finally:
            stop(p)
            Path('process.json').write_text(json.dumps(dict(start=started,end=time.time(),
                target=target,cmd=cmd,code=p.returncode)))
    return p.returncode


def main():
    folder,url,vus,seconds=sys.argv[1:]
    cmd=['k6','run','--no-usage-report','--quiet','--vus',vus,'--duration',seconds+'s',
         '--summary-export=k6.json','--summary-trend-stats=avg,min,med,max,p(90),p(95),p(99),p(99.9),count',
         '-e','BASE_URL='+url,'../multi-client.js']
    while True:
        line=sys.stdin.buffer.readline()
        if not line:
            return 1
        if line==b'ping\n':
            print(time.time(),flush=True)
        else:
            import socket
            with socket.socket() as sock:
                sock.bind(('127.0.0.1',0))
                port=sock.getsockname()[1]
            cmd[2:2]=['--paused','--address',f'127.0.0.1:{port}']
            return supervise(cmd,float(line),int(seconds),Path(folder),port=port)


if __name__=='__main__':
    sys.exit(main())
