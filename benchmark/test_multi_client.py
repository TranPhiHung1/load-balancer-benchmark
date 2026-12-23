import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import Mock
import multi_client as mc


class MultiTests(unittest.TestCase):
    def test_schedule(self):
        rows=mc.schedule('matrix')
        self.assertEqual(len(rows),36)
        self.assertEqual({r['vus']//2 for r in rows},{5,25,50,100})
        self.assertEqual([r['lb'] for r in rows[::3][:3]],['nginx','haproxy','envoy'])
        self.assertEqual(mc.schedule('pilot'),[dict(lb='nginx',vus=10,repeat=1)])

    def test_weight(self):
        a=dict(requests=100,count=90,avg_ms=10,failed=2,http200=98,non200=2,start=2,end=12)
        b=dict(requests=200,count=180,avg_ms=40,failed=1,http200=199,non200=1,start=3,end=13)
        x=mc.combine(a,b)
        self.assertEqual((x['avg_ms'],x['error_rate'],x['requests']),(30,.01,300))
        self.assertEqual((x['overlap_s'],x['skew_ms'],x['rps']),(9,1000,300/11))
        self.assertNotIn('p95_ms',x)
        self.assertEqual(mc.combine(a,dict(b,start=15,end=25))['overlap_s'],0)
        with self.assertRaises(ValueError):
            mc.combine(a,dict(b,count=0))

    def test_boundaries(self):
        data=[dict(start=a,t=b) for a,b in [(0,2),(1,2),(2,3),(3,4),(2,2)]]+[dict(t=2)]
        self.assertEqual(mc.contained(data,1,3),data[1:3])
        self.assertEqual(mc.schedule('exploratory'),[dict(lb='nginx',vus=100,repeat=1)])

    def test_failures_saved(self):
        a=dict(requests=10,count=10,avg_ms=3,failed=1,http200=9,non200=1,start=0,end=1)
        b=dict(a,failed=0,http200=10,non200=0)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            rows=[dict(mc.combine(a,x),id=str(i),lb='nginx',vus=100,status='FAILED')
                  for i,x in enumerate([b,a])]
            mc.report(root,rows)
            self.assertEqual([x['error_rate'] for x in mc.m.read(root/'runs.json')],[.05,.10])
            g=next(x for x in mc.m.read(root/'groups.json') if x['metric']=='failed')
            self.assertEqual((g['n'],g['mean']),(2,1.5))
            self.assertEqual((root/'runs.csv').read_text(encoding='utf-8-sig').count('FAILED'),2)

    def test_cpu_guard(self):
        from multi_worker import streak
        self.assertEqual(streak(streak(0,100),95),0)
        n=0
        for _ in range(4):
            n=streak(n,98)
        with self.assertRaises(RuntimeError):
            streak(n,99)

    def test_ram_guard(self):
        from unittest.mock import patch
        import multi_worker
        with patch.object(multi_worker,'available',return_value=64):
            with self.assertRaises(MemoryError):
                multi_worker.guard()

    def test_missing(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(FileNotFoundError):
                mc.parse(Path(d),0,[])

    def test_parse(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)
            old=next((mc.B/'results/multi-load/4vcpu').rglob('nginx-rest-100vus-run01.json'))
            raw=mc.m.read(old)
            raw['metrics']['http_req_duration'].update({'count':173044,'p(99)':42,'p(99.9)':58})
            mc.m.save(f/'k6.json',raw)
            mc.m.save(f/'process.json',dict(start=100,end=131,code=0))
            (f/'execution.log').write_text('SCENARIO_MS=100020')
            notes=[]
            a=mc.parse(f,.020,notes)
            self.assertEqual((a['p99_ms'],a['p99_9_ms']),(42,58))
            self.assertEqual(notes,[])
            self.assertAlmostEqual(a['start'],100)
            self.assertAlmostEqual(a['end'],100+173044/5761.953683,places=5)

    def test_stages(self):
        parts=[mc.schedule('matrix',s) for s in 'ABC']
        self.assertEqual(list(map(len,parts)),[18,9,9])
        rows=sum(parts,[])
        self.assertEqual(rows,mc.schedule('plan'))
        self.assertCountEqual([(x['vus'],x['lb'],x['repeat']) for x in rows],
            [(v,l,r) for v in (10,50,100,200) for l in ('nginx','haproxy','envoy') for r in (1,2,3)])

    def test_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            mc.report(root,[dict(id='fixture',lb='nginx',vus=10,status='WARN',
                                 windows_p95_ms=12,ubuntu_p95_ms=15)])
            text=(root/'report.md').read_text(encoding='utf8')
            self.assertIn('Windows P95',text)
            self.assertNotIn('|p95_ms|',text)
            self.assertIn('|12|15|',text)
            self.assertTrue((root/'groups.csv').exists())

    def test_worker_failure(self):
        p=Mock(returncode=7)
        p.poll.return_value=7
        with self.assertRaises(RuntimeError):
            mc.heartbeat([p],time.time()+1)

    def test_eof(self):
        with tempfile.TemporaryDirectory() as tmp:
            code="""from multi_worker import *
supervise([sys.executable,'-c','import time;time.sleep(60)'],time.time(),1,Path(sys.argv[1]))"""
            f=Path(tmp)/'sleep'
            with subprocess.Popen([sys.executable,'-B','-c',code,str(f)],cwd=mc.B,
                     stdin=subprocess.PIPE,stderr=subprocess.PIPE) as p:
                for _ in range(100):
                    if (f/'execution.log').exists():
                        break
                    time.sleep(.02)
                time.sleep(.2)
                p.stdin.close()
                self.assertNotEqual(p.wait(7),0)
                self.assertIn(b'controller disconnected',p.stderr.read())
                self.assertNotEqual(mc.m.read(f/'process.json')['code'],0)


if __name__=='__main__':
    unittest.main()
