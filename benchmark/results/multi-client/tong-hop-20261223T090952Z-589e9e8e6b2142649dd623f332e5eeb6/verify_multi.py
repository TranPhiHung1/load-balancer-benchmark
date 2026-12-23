import json, statistics as st, math, re, collections
from pathlib import Path
def read(p): return json.loads(Path(p).read_text(encoding='utf8'))
runs=read('runs.json')
meta=read('metadata.json')
groups=read('groups.json')
assert [r['id'] for r in runs]==[r['id'] for r in meta['plan']][:len(runs)]
warm=[read('warm-'+r['id']+'/status.json') for r in runs]
def eq(x,y): assert math.isclose(x,y,abs_tol=1e-8,rel_tol=1e-10),(x,y)
clients=['windows','ubuntu']
for r in runs+warm:
 d=Path(r['id'])
 assert r==read(d/'status.json')
 shift=min(read(d/'clock.json')['ubuntu'])[1]
 eq(shift*1000,r['offset_ms'])
 a=[]; b=[]; f=[]
 N=F=M=0
 for c,s in zip(clients,[0,shift]):
  q=d/c
  m=read(q/'k6.json')['metrics']
  t=m['http_req_duration']
  n=m['http_reqs']['count']
  rate=m['http_reqs']['rate']
  fail=m['http_req_failed']['passes']
  assert n==t['count']==m['iterations']['count']==m['checks']['passes']+m['checks']['fails']
  log=(q/'execution.log').read_text(encoding='utf8',errors='replace')
  def ts(k): return int(re.search(k+r'_MS=(\d+)',log)[1])/1000-s
  a.append(ts('SCENARIO')); b.append(a[-1]+n/rate); f.append(ts('FIRST'))
  N+=n; F+=fail; M+=n*t['avg']
  for k,v in dict(requests=n,rps=rate,avg_ms=t['avg'],p95_ms=t['p(95)'],p99_ms=t['p(99)'],p99_9_ms=t['p(99.9)'],error_rate=fail/n,http200=m['checks']['passes'],non200=m['checks']['fails']).items(): eq(r[c+'_'+k],v)
 span=max(b)-min(a)
 over=min(b)-max(a)
 for k,v in dict(requests=N,failed=F,error_rate=F/N,avg_ms=M/N,rps=N/span,skew_ms=1000*(max(a)-min(a)),first_skew_ms=1000*(max(f)-min(f)),overlap_ratio=over/span,overlap_s=over).items(): eq(r[k],v)
for g in groups:
 vals=[r[g['metric']] for r in runs if r['lb']==g['lb'] and r['vus']==g['vus'] and g['metric'] in r]
 assert len(vals)==g['n']
 mean=sum(vals)/len(vals)
 eq(mean,g['mean'])
 if len(vals)>1: eq(math.sqrt(sum((v-mean)**2 for v in vals)/(len(vals)-1)),g['sd'])
