const { createClient } = require('redis');
const { createHash } = require('node:crypto');

module.exports = (app, express, backend) => {
  const db = createClient({ url: 'redis://redis:6379', disableOfflineQueue: true });
  db.on('error', err => console.error(err.message));
  db.connect().catch(err => console.error(err.message));
  const local = new Map();
  const json = express.json({ limit: '16kb' });
  app.all('/api', (req, res, next) => {
    if (!('integrity' in req.query)) return next('route');
    res.set('Cache-Control', 'no-store');
    if (req.get('X-WRR-Token') !== process.env.WRR_TOKEN) return res.sendStatus(403);
    json(req, res, next);
  }, async (req, res) => {
    const { integrity, run, lb, id } = req.query;
    const valid = x => typeof x === 'string' && /^[A-Za-z0-9_-]{1,96}$/.test(x);
    if (!valid(run) || !valid(id) || !['nginx','haproxy','envoy'].includes(lb)
        || !['shared','local'].includes(integrity)) return res.sendStatus(400);
    const key = 'wrr:' + run + ':' + lb;
    const field = key + ':' + id;
    const shared = integrity === 'shared';
    if (shared && !db.isReady) return res.sendStatus(503);
    if (req.method === 'POST') {
      const payload = req.body?.payload;
      if (typeof payload !== 'string' || !payload.length) return res.sendStatus(400);
      const sha256 = createHash('sha256').update(payload, 'utf8').digest('hex');
      const record = { run, lb, id, payload, sha256, writer: backend };
      const value = JSON.stringify(record);
      const created = shared ? await db.hSetNX(key, id, value) : !local.has(field);
      if (!created) return res.status(409).json({ id, backend });
      if (!shared) local.set(field, value);
      return res.status(201).json(record);
    }
    if (req.method !== 'GET') return res.sendStatus(405);
    const value = shared ? await db.hGet(key, id) : local.get(field);
    if (!value) return res.status(404).json({ id, reader: backend });
    res.json({ ...JSON.parse(value), reader: backend });
  });
};
