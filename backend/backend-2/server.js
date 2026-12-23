const express = require("express");
const path = require('node:path');
const shared = require('node:fs').existsSync(path.join(__dirname, 'shared')) ? './shared' : '../shared';
require(`${shared}/grpc-server`)(require('@grpc/grpc-js'), require('@grpc/proto-loader'), 'backend-2');

const app = express();
if (process.env.WRR_TOKEN) require('./integrity')(app, express, 'backend-2');

const PORT = Number(process.env.REST_PORT || 3002);

app.get('/api', (req, res) => {
    res.json({
        message: 'Hello from Backend 2',
        port: 3002
    });
});

app.listen(PORT, '0.0.0.0', () => {
    console.log(`Backend 2 is running on port ${PORT}`);
});
