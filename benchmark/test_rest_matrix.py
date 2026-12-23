import tempfile
import unittest
from unittest.mock import patch
import rest_matrix as m
import rest_worker as worker


class Tests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = m.Path(tmp.name)

    def test_plan(self):
        p = list(m.plan([10,50,100,200],3,list(m.PORTS)))
        self.assertEqual(len(p),36)
        self.assertEqual({x['lb'] for x in p[:9:3]},set(m.PORTS))

    def test_archive(self):
        path = next((m.BASE/'results/multi-load/4vcpu').rglob('nginx-rest-100vus-run01.json'))
        vals, issues = m.metrics(path)
        self.assertEqual((vals['requests'],issues),(173044,[]))
        data = m.read(path)
        data['metrics']['iterations']['count'] -= 1
        test = self.root/'bad.json'
        m.save(test,data)
        self.assertTrue(m.metrics(test)[1])
        test.write_text('{')
        with self.assertRaises(ValueError):
            m.metrics(test)

    def test_windows(self):
        m.save(self.root/'window.json',dict(start=10,end=16,code=0))
        row = dict(host_start=20,host_end=26,seconds=5)
        (self.root/'ubuntu.jsonl').write_text('\n'.join(
            m.json.dumps(dict(t=t,cpu=c,ram=c)) for t,c in [(9,0),(11,95),(12,75),(16,100)]))
        issues = []
        m.resources(self.root,row,issues)
        self.assertEqual(row['client_cpu_avg'],85)
        self.assertIn('client CPU >=95%',issues)
        self.assertTrue(any('missing' in i for i in issues))

    def test_report(self):
        m.report(self.root,[dict(lb='nginx',vus=10,p95_ms=x,status='FAILED') for x in [1,2,3]])
        g = m.read(self.root/'groups.json')[0]
        self.assertEqual((g['mean'],g['sd'],g['n']),(2,1,3))

    def test_stop(self):
        stop = m.threading.Event()
        errors = []
        path = self.root/'docker.jsonl'
        t = m.threading.Thread(target=m.monitor,args=(path,stop,errors))
        t.start()
        try:
            for _ in range(100):
                if errors or (path.exists() and path.stat().st_size):
                    break
                m.time.sleep(.1)
        finally:
            stop.set()
            t.join(40)
        self.assertFalse(t.is_alive())
        self.assertFalse(errors)
        self.assertEqual({m.json.loads(x)['name'] for x in path.read_text().splitlines()},
                         set(m.NAMES+['windows']))

    def test_disconnect(self):
        old = worker.os.getcwd()
        try:
            with patch.object(worker.subprocess,'Popen') as spawn, patch.object(worker,'cpu'), patch.object(worker.select,'select',return_value=([1],[],[])):
                p = spawn.return_value
                p.poll.return_value = None
                p.returncode = -15
                with self.assertRaises(RuntimeError):
                    worker.run(self.root/'tmp','unused','1','1')
                p.terminate.assert_called_once()
                p.wait.assert_called_once()
        finally:
            worker.os.chdir(old)


if __name__=='__main__':
    unittest.main()
