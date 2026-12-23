import exec from 'k6/execution';
import request from './envoy-diagnostic.js';

// Same GET and status check as rest-api.js, with failure-only event logging.
export default function () {
  if (__VU === 1 && __ITER === 0) {
    console.log('SCENARIO_MS=' + exec.scenario.startTime + ' FIRST_MS=' + Date.now());
  }
  request();
}
