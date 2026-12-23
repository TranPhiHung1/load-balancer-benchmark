const fs = require('node:fs/promises');
const path = require('node:path');
const base = path.join(__dirname, '..', 'benchmark', 'results');
const matrix = path.join(base, 'multi-client', 'tong-hop-20261223T090952Z-589e9e8e6b2142649dd623f332e5eeb6');
const run = '20261223T101705Z-39250d5252a545aebd382e4b0be3ef52';
const integrity = path.join(base, 'wrr-integrity', run);
const read = async (dir, file) => JSON.parse(await fs.readFile(path.join(dir, file + '.json'), 'utf8'));
const lbs = ['nginx', 'haproxy', 'envoy'];

async function loadArchive() {
  const [single, multi, comparison, summary, tests] = await Promise.all([
    read(matrix, 'single_runs'), read(matrix, 'multi_runs'),
    read(integrity, 'comparison'), read(integrity, 'summary'),
    fs.readFile(path.join(integrity, 'test.jsonl'), 'utf8')
  ]);
  for (const rows of [single, multi]) {
    const keys = new Set(rows.map(r => [r.lb,r.vus,r.repeat].join('/')));
    if (rows.length !== 36 || !lbs.every(lb => [10,50,100,200].every(v =>
      [1,2,3].every(i => keys.has([lb,v,i].join('/')))))) throw Error('Incomplete matrix');
  }
  const controls = tests.trim().split(/\r?\n/).map(line => JSON.parse(line))
    .filter(t => t.phase.startsWith('backend-'))
    .map(({lb,phase,store,status}) => ({lb,phase,store,status}));
  for (const lb of lbs) {
    const row = comparison.find(x => x.lb === lb);
    const phases = summary.filter(x => x.lb === lb);
    if (!row || phases.length !== 4 || !['write','read','backend-1','backend-2'].every(phase =>
        phases.some(x => x.phase === phase && x.valid === row[phase+'_valid'] && x.valid === row.redis_count)))
      throw Error('Inconsistent integrity data');
  }
  return {single, multi, wrr:{run,comparison,summary,controls}};
}
module.exports = {loadArchive};
