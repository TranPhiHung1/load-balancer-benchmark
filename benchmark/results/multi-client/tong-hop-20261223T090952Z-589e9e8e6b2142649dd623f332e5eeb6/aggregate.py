import json,csv,statistics as st,math,os,runpy,sys
from pathlib import Path
from collections import Counter
out=Path(__file__).resolve().parent
ids=dict(S='20261220T073342Z-be5f02bb383245d38a4316fa5cb5f4c1',A='20261223T083705Z-18288d13a24a4d7c80add1b2ef30d499',B='20261223T085747Z-3ad4659e63d646cca72c3e78971c4d63',C='20261223T090952Z-589e9e8e6b2142649dd623f332e5eeb6')
def read(p): return json.loads(Path(p).read_text(encoding='utf8'))
def eq(x,y): assert math.isclose(x,y,abs_tol=1e-10,rel_tol=1e-10),(x,y)
def save(name,data):
 with (out/(name+'.json')).open('x',encoding='utf8') as f: json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
 with (out/(name+'.csv')).open('x',newline='',encoding='utf-8-sig') as f:
  w=csv.DictWriter(f,list(dict.fromkeys(k for r in data for k in r)))
  w.writeheader();w.writerows(data)
lbs=['nginx','haproxy','envoy']
loads=[10,50,100,200]
single=[]; multi=[]; warm=[]; events=[]; sources=[]
for stage,rid in ids.items():
 sc=stage=='S'
 folder=(out.parent.parent/'rest-matrix' if sc else out.parent)/rid
 os.chdir(folder)
 meta=read('metadata.json')
 assert meta['id']==rid
 rows=read('runs.json')
 groups=read('groups.json')
 if sc:
  for r in rows:
   d=Path(r['id'])
   assert read(d/'status.json')==r
   m=read(d/'k6.json')['metrics']
   n=m['http_reqs']['count']
   assert n==m['iterations']['count']==m['checks']['passes']+m['checks']['fails']
   for k,v in dict(requests=n,http200=m['checks']['passes'],non200=m['checks']['fails'],rps=m['http_reqs']['rate'],avg_ms=m['http_req_duration']['avg'],p95_ms=m['http_req_duration']['p(95)'],error_rate=m['http_req_failed']['passes']/n).items(): eq(r[k],v)
  for g in groups:
   vals=[r[g['metric']] for r in rows if (r['lb'],r['vus'])==(g['lb'],g['vus']) and g['metric'] in r]
   assert len(vals)==g['n']==3
   eq(st.mean(vals),g['mean']);eq(st.stdev(vals),g['sd'])
 else:
  assert meta['stage']==stage and meta['mode']=='matrix'
  data=runpy.run_path(str(out/'verify_multi.py'))
  assert len(rows)==len(meta['plan'])==dict(A=18,B=9,C=9)[stage]
  warm.extend(dict(stage=stage,run_id=rid,**r) for r in data['warm'])
  for r in rows:
   assert r['vus']==2*r['per_client']
   for c in ['windows','ubuntu']:
    lines=(Path(r['id'])/c/'errors.jsonl').read_text(encoding='utf8').splitlines()
    assert len(lines)==r[c+'_non200']
    for line in lines:
     e=json.loads(line)
     events.append(dict(stage=stage,run_id=rid,id=r['id'],client=c,**{k:e[k] for k in ['timestamp','status','error_code','duration_ms','body']}))
 assert all(r['seconds']==30 and r['requests']==r['http200']+r['non200'] for r in rows)
 dest=single if sc else multi
 dest.extend(dict(stage=stage,run_id=rid,**r) for r in rows)
 sources.append(dict(stage=stage,run_id=rid,status=meta['status'],rows=len(rows),groups_verified=len(groups),k6_verified=len(rows)*(1 if sc else 4)))
 print(stage,len(rows),len(groups),Counter(r['status'] for r in rows),sum(r['non200'] for r in rows))
 if stage=='S' and '--single' in sys.argv: quit()
for rows in [single,multi,warm]:
 assert Counter((r['vus'],r['lb'],r['repeat']) for r in rows)==Counter((v,l,i) for v in loads for l in lbs for i in range(1,4))

def total(rs,k): return sum(r[k] for r in rs)
def avg(rs,k): return st.mean(r[k] for r in rs)
def peak(rs,k): return max(r[k] for r in rs)
def count(rs):
 n=total(rs,'requests')
 return dict(runs=len(rs),**{s:sum(r['status']==s for r in rs) for s in ['OK','WARN','FAILED']},requests=n,http200=total(rs,'http200'),non200=total(rs,'non200'),error_pct=100*total(rs,'non200')/n,weighted_avg_ms=sum(r['avg_ms']*r['requests'] for r in rs)/n,overall_rps=n/sum(r.get('span_s',r['requests']/r['rps']) for r in rs))
def stats(rs,keys,p=''):
 d={}
 for k in keys.split():
  vals=[r[p+k] for r in rs]
  d[k+'_mean']=st.mean(vals);d[k+'_sd']=st.stdev(vals)
 return d
summary=[]; clients=[]; resources=[]; comparison=[]
totals=[dict(stage=k,**count(rs)) for k,rs in [('S',single),('ABC',multi)]+[(s,[r for r in multi if r['stage']==s]) for s in 'ABC']]
for v in loads:
 for l in lbs:
  rs,ss=([r for r in a if r['vus']==v and r['lb']==l] for a in [multi,single])
  key=dict(stage=rs[0]['stage'],vus=v,lb=l)
  summary.append(dict(**key,**count(rs),**stats(rs,'requests rps avg_ms error_rate skew_ms first_skew_ms overlap_ratio overlap_s'),skew_ms_max=peak(rs,'skew_ms'),first_ms_max=peak(rs,'first_skew_ms'),overlap_pct_min=100*min(r['overlap_ratio'] for r in rs),swap_max_mib=peak(rs,'ubuntu_swap_max'),load1_max=peak(rs,'load1_max')))
  for c in ['windows','ubuntu']:
   p=c+'_'
   n=total(rs,p+'requests');e=total(rs,p+'non200')
   clients.append(dict(**key,client=c,client_vus=v//2,requests=n,http200=n-e,non200=e,error_pct=100*e/n,**stats(rs,'requests rps avg_ms p95_ms p99_ms p99_9_ms error_rate',p)))
  for c in ['windows','ubuntu','windows_k6','ubuntu_k6','nginx-lb','haproxy-lb','envoy-lb','backend-1','backend-2']:
   p=c+'_'
   free=min(min(r[p+'guard_free_min'],r[p+'available_min']) for r in rs) if c in ['windows','ubuntu'] else None
   resources.append(dict(**key,component=c,**stats(rs,'cpu_avg ram_avg',p),cpu_max=peak(rs,p+'cpu_max'),ram_max_mib=peak(rs,p+'ram_max'),available_min_mib=free))
  comp=dict(**key)
  for name,t in [('single',ss),('multi',rs)]:
   comp.update({name+'_'+k:z for k,z in {**count(t),**stats(t,'rps avg_ms error_rate')}.items()})
  for k in ['rps','avg_ms']: comp[k+'_delta_pct']=100*(avg(rs,k)/avg(ss,k)-1)
  comparison.append(comp)
for t in totals: print(t)
if '--check' in sys.argv: quit()
for name,rows in dict(sources=sources,totals=totals,multi_runs=multi,warmups=warm,single_runs=single,summary=summary,clients=clients,resources=resources,comparison=comparison,http_errors=events).items(): save(name,rows)

lines=[]
def para(x):lines.extend([x,''])
def line(*x): lines.append('| '+' | '.join(str(v) for v in x)+' |')
def table(x):
 line(*x.split('/'));line(*(['---']*len(x.split('/'))))
def pm(r,k,n=2,scale=1):return f"{r[k+'_mean']*scale:.{n}f} ± {r[k+'_sd']*scale:.{n}f}"
def fmt(x): return f'{x:.2f}' if x is not None else '—'
def sts(r): return '/'.join(str(r[k]) for k in ['OK','WARN','FAILED'])
para('# REST GET /api · Ma trận Multi-Client ngày 23/12/2026')
para('## Kết quả chính')
para('ABC là tổng ba giai đoạn. S là Single-Client ngày 20/12/2026, được thống kê riêng. Cột trạng thái theo thứ tự OK, WARN, FAILED. Không tính warm-up vào lượt đo.')
table('Phiên/Lượt/Trạng thái/Request/HTTP 200/Khác 200/Lỗi %/RPS cả phiên/Avg ms')
for t in totals: line(t['stage'],t['runs'],sts(t),t['requests'],t['http200'],t['non200'],f"{t['error_pct']:.7f}",fmt(t['overall_rps']),fmt(t['weighted_avg_ms']))
para('')
para('RPS cả phiên dùng tổng request chia tổng thời gian đo, bỏ thời gian nghỉ. Avg cả phiên có trọng số theo số request. Các bảng ± dùng trung bình và độ lệch chuẩn mẫu qua 3 lần lặp, giữ WARN và FAILED. Tỷ lệ lỗi theo tổng request của nhóm. Trong CSV và JSON, error_rate và overlap_ratio là tỷ lệ 0–1, hậu tố pct là phần trăm.')
para('## Multi-Client theo mức tải')
table('VUs/LB/Trạng thái/N/HTTP 200/Lỗi/Lỗi %/RPS/Avg ms')
for r in summary:line(r['vus'],r['lb'],sts(r),r['requests'],r['http200'],r['non200'],f"{r['error_pct']:.6f}",pm(r,'rps'),pm(r,'avg_ms',3))
para('')
para('## Từng client · latency tính bằng ms')
para('VUs là tổng của hai client chia đều. Các phân vị được tính riêng trên từng client. SD thể hiện biến động giữa các lượt.')
table('VUs/LB/Client/N/RPS/Avg/P95/P99/P99.9/Lỗi %')
for r in clients:line(r['vus'],r['lb'],r['client'],r['requests'],*[pm(r,k) for k in ['rps','avg_ms','p95_ms','p99_ms','p99_9_ms']],f"{r['error_pct']:.6f}")
para('')
para('## Đồng bộ')
table('VUs/LB/Lệch scenario ms/Max ms/FIRST max ms/Giao trên hợp %/Min %/Swap max MiB/Load1 max')
for r in summary:line(r['vus'],r['lb'],pm(r,'skew_ms'),fmt(r['skew_ms_max']),fmt(r['first_ms_max']),pm(r,'overlap_ratio',3,100),round(r['overlap_pct_min'],3),r['swap_max_mib'],fmt(r['load1_max']))
para('')
para('## Đối chiếu Single và Multi cùng tổng VUs')
para('Single chạy trên Ubuntu VMware ngày 20/12. Multi ngày 23/12 chia tải giữa Windows và Ubuntu VMware. Cả hai dùng GET /api, constant-vus, đo 30 giây, nhưng đường mạng và tải nền có thể khác. Windows, VM và Docker dùng chung laptop. Không thể tách riêng tác động của số client hay kết luận giới hạn riêng của LB.')
para('RPS Single lấy từ k6. RPS Multi dùng tổng N chia khoảng từ lúc bắt đầu sớm nhất đến kết thúc muộn nhất, ước tính từ scenario và count/rate. Chênh lệch RPS chỉ mô tả thông lượng quan sát theo hai cách đo gần tương ứng. Avg là http_req_duration. Δ = (Multi / Single − 1) × 100 theo trung bình 3 lượt. Không đối chiếu phân vị gộp, tài nguyên hay đồng bộ giữa hai mô hình. Ghi log lỗi và thời điểm lấy mẫu cũng khác nhau.')
table('VUs/LB/S RPS/M RPS/Δ %/S Avg ms/M Avg ms/Δ %/S lỗi %/M lỗi %')
for r in comparison: line(r['vus'],r['lb'],pm(r,'single_rps'),pm(r,'multi_rps'),fmt(r['rps_delta_pct']),pm(r,'single_avg_ms'),pm(r,'multi_avg_ms'),fmt(r['avg_ms_delta_pct']),*[f"{r[k+'_error_pct']:.6f}" for k in ('single','multi')])
para('')
para('## Kiểm tra tính đầy đủ và sai lệch')
para('Mỗi bộ có 36 khóa duy nhất (LB, VUs, lần lặp), đủ 3 LB × 4 tải × 3 vòng. Đã đối chiếu 144 JSON k6 Multi gồm cả warm-up và 36 JSON k6 Single với các lượt tương ứng. Tính lại n, trung bình và SD của các nhóm gốc. Cả 576 dòng Single đều khớp với n = 3, bao gồm lượt 032 và 034 FAILED trong nhóm Envoy 200 VUs. Dữ liệu Single chỉ xác nhận khác HTTP 200 qua check, không suy đoán mã lỗi.')
table('Phiên/RUN-ID/Trạng thái/Số JSON k6/Dòng nhóm')
for r in sources:line(r['stage'],r['run_id'],r['status'],r['k6_verified'],r['groups_verified'])
para('')
para('## Các lượt cần lưu ý')
table('Phiên/Lượt/Trạng thái/Khác 200/Ghi chú')
for r in single+multi+warm:
 if r['status']!='OK':line(r['stage'],r['id'],r['status'],r['non200'],r['notes'])
para('')
para('## CPU và RAM trong khoảng giao')
para('CPU host theo toàn hệ thống. Với k6 và Docker, 100% tương ứng một CPU logic. RAM tính bằng MiB. Min khả dụng lấy từ cả mẫu worker và hệ thống. Đỉnh chỉ đại diện cho mẫu quan sát. Bảng liệt kê LB đang đo, resources.csv và resources.json có cả các LB còn lại.')
table('VUs/LB/Thành phần/CPU %/Đỉnh %/RAM TB/RAM đỉnh/Khả dụng min')
for r in resources:
 if r['component'].endswith('-lb') and r['component']!=r['lb']+'-lb': continue
 line(r['vus'],r['lb'],r['component'],pm(r,'cpu_avg'),fmt(r['cpu_max']),pm(r,'ram_avg'),fmt(r['ram_max_mib']),fmt(r['available_min_mib']))
with (out/'TONG_HOP.md').open('x',encoding='utf8') as f:f.write('\n'.join(lines)+'\n')
