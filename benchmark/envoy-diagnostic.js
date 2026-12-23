import http from 'k6/http';
import { check } from 'k6';

export default function () {
  const res = http.get(__ENV.BASE_URL + '/api');
  const ok = check(res, { 'status is 200': r => r.status === 200 });
  if (!ok || res.error || res.error_code) {
    const body = res.body || '';
    const record = {
      timestamp: new Date().toISOString(), vu: __VU, iteration: __ITER,
      status: res.status, error: res.error || null, error_code: res.error_code || null,
      duration_ms: res.timings.duration, timings: res.timings,
      body: body.slice(0, 1024), truncated: body.length > 1024,
      request_id: res.headers['X-Request-Id'] || null
    };
    console.log('DIAG_EVENT=' + encodeURIComponent(JSON.stringify(record)));
  }
}
