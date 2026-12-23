"""Ubuntu worker. stdin is the SSH lifetime signal."""
import json
import os
from pathlib import Path
import select
import subprocess
import sys
import time


def cpu():
    fields = list(map(int, Path('/proc/stat').read_text().splitlines()[0].split()[1:9]))
    return sum(fields), fields[3] + fields[4]


def sample(prev):
    total, idle = cur = cpu()
    mem = {k: int(v.split()[0]) for k, v in
           (line.split(':') for line in Path('/proc/meminfo').read_text().splitlines())}
    return cur, dict(t=time.time(), cpu=100*(1-(idle-prev[1])/(total-prev[0])),
                     ram=(mem['MemTotal']-mem['MemAvailable'])/1024,
                     swap=(mem['SwapTotal']-mem['SwapFree'])/1024,
                     load=os.getloadavg())


def run(folder, url, vus, seconds):
    Path(folder).mkdir()
    os.chdir(folder)
    cmd = ['k6','run','--quiet','--no-usage-report','--vus',vus,'--duration',seconds+'s',
           '--summary-trend-stats=avg,min,med,max,p(90),p(95)',
           '--summary-export=k6.json','-e','BASE_URL='+url,'../rest-api.js']
    with open('execution.log','w') as log, open('ubuntu.jsonl','w', buffering=1) as out:
        start = time.time()
        p = subprocess.Popen(cmd, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL)
        try:
            print('START', flush=True)
            prev = cpu()
            deadline = time.monotonic()+int(seconds)+50
            while p.poll() is None:
                if select.select([sys.stdin],[],[],1)[0] or time.monotonic()>deadline:
                    raise RuntimeError('SSH closed or timeout')
                if p.poll() is None:
                    prev, row = sample(prev)
                    print(json.dumps(row), file=out)
        finally:
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(4)
                except subprocess.TimeoutExpired:
                    p.kill()
                    p.wait()
            Path('window.json').write_text(json.dumps(dict(start=start,end=time.time(),
                                                           code=p.returncode,cmd=cmd)))
    return p.returncode


if __name__ == '__main__':
    sys.exit(run(*sys.argv[1:]))
