import json
import subprocess
import time
import unittest
import envoy_diagnostic as d


class Diagnostic(unittest.TestCase):
    def test_isolated(self):
        image=d.check_config()
        cid=d.m.command('docker','run','-d','--rm','--network','none',
            '-v',str(d.D)+':/etc/envoy/envoy.yaml:ro',
            '-v',str(d.B.parent/'certs')+':/etc/lb-certs:ro',image)
        try:
            time.sleep(2)
            before=d.counters(cid)
            raw=subprocess.check_output(['docker','exec','-i',cid,'bash','-ec',
                'exec 3<>/dev/tcp/127.0.0.1/80; cat >&3; cat <&3'],
                input=b'GET /api HTTP/1.1\r\nHost: localhost\r\nConnection: close\r\n\r\n',timeout=10)
            self.assertIn(b'503',raw.splitlines()[0])
            changes=d.delta(before,d.counters(cid))
            self.assertEqual(changes['http.ingress_http.downstream_rq_5xx'],1)
            time.sleep(2)
            self.assertGreater(d.size(cid),0)
            event=json.loads(d.m.command('docker','exec',cid,'cat',d.LOG))
            self.assertEqual(str(event['status']),'503')
            for key in ['flags','details','upstream','transport_failure']:
                self.assertIn(key,event)
        finally:
            d.m.command('docker','stop','-t','1',cid)

    def test_k6_local_fixture(self):
        # A single synthetic response in the JS runtime, no HTTP call.
        code=d.JS.read_text(encoding='utf-8-sig').replace(
            "http.get(__ENV.BASE_URL + '/api')",
            """({status:503,error:'fixture',error_code:1503,timings:{duration:2},
                 headers:{},body:'x'.repeat(1100)})""")
        p=subprocess.run(['ssh',*d.m.SSH,d.m.HOST,'k6 run --quiet --no-usage-report --iterations 1 --vus 1 -'],
                         input=code.encode(),capture_output=True,timeout=20,check=True)
        event,=d.events((p.stdout+p.stderr).decode())
        self.assertEqual(len(event['body']),1024)
        self.assertTrue(event['truncated'])
        self.assertEqual(event['error_code'],1503)


if __name__=='__main__':
    unittest.main()
