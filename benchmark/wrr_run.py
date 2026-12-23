"""Controller on Windows. Start compose.wrr.yaml first."""
import datetime, json, shutil, subprocess as sp, uuid
from pathlib import Path
from rest_matrix import HOST as host, WINDOWS_IP, require_lab

base=Path(__file__).resolve().parent
require_lab()
rid=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ-')+uuid.uuid4().hex
root=base/'results/wrr-integrity'/rid
root.mkdir(parents=True)
print(rid,flush=True)
remote='load-balancer-benchmark/wrr-integrity/'+rid
config=root/'config'
config.mkdir()
for name in ['compose.wrr.yaml','nginx/nginx.conf','haproxy/haproxy.cfg','envoy/envoy.yaml',
             'backend/integrity','backend/backend-1/server.js','backend/backend-2/server.js',
             'benchmark/wrr_client.py','benchmark/wrr_run.py']:
    src=base.parent/name
    dest=config/name
    dest.parent.mkdir(parents=True,exist_ok=True)
    if src.is_dir(): shutil.copytree(src,dest)
    else: shutil.copyfile(src,dest)
def call(*args,stdin=None):
    with (root/'commands.log').open('a',encoding='utf8') as f: print(sp.list2cmdline(args),file=f)
    return sp.check_output(args,input=stdin,encoding='utf8',errors='replace')
def ssh(command,stdin=None):
    return call('ssh','-o','BatchMode=yes',host,command,stdin=stdin)
def redis(*cmd):
    return call('docker','exec','wrr-integrity-redis-1','redis-cli','--raw',*cmd).strip()
def save(name,s):
    with (root/name).open('x',encoding='utf8') as f:f.write(s)
assert redis('PING')=='PONG'
token=call('docker','exec','wrr-integrity-backend-1-1','printenv','WRR_TOKEN').strip()
save('containers.txt',call('docker','ps','--no-trunc','--format','{{.Names}} {{.Image}} {{.Ports}}')+
     call('docker','inspect','-f','{{.Name}} {{.Image}} {{.State.StartedAt}}',*['wrr-integrity-'+n+'-1' for n in ['nginx','haproxy','envoy','backend-1','backend-2','redis']]))
ssh('mkdir -p load-balancer-benchmark/wrr-integrity && mkdir '+remote)
call('scp','-o','BatchMode=yes',str(base/'wrr_client.py'),host+':'+remote+'/')
for mode in ['test','run']:
    ns=rid+'-test' if mode=='test' else rid
    try:
        result=ssh(f'cd {remote} && python3 -B -u wrr_client.py {ns} {mode} {WINDOWS_IP} > {mode}.log 2>&1',token+'\n')
    finally:
        call('scp','-o','BatchMode=yes',host+':'+remote+'/'+mode+'.*',str(root))
        print((root/(mode+'.log')).read_text(encoding='utf8'),flush=True)
    if mode=='run':
        call('scp','-o','BatchMode=yes',host+':'+remote+'/summary.*',str(root))
        checks={}
        for lb in ['nginx','haproxy','envoy']:
            key='wrr:'+rid+':'+lb
            fields=redis('HKEYS',key).splitlines()
            expected={f'{rid}-{lb}-{i:04d}' for i in range(1,1001)}
            checks[lb]=dict(key=key,count=int(redis('HLEN',key)),missing=sorted(expected-set(fields)),
                            extra=sorted(set(fields)-expected),fields=sorted(fields))
        save('redis.json',json.dumps(checks,indent=2))
        for lb,v in checks.items():print(lb,v['count'],len(v['missing']),len(v['extra']))
