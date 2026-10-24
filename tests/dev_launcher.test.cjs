const {test} = require('node:test');
const assert = require('node:assert/strict');
const http = require('http');
const path = require('path');
const {spawn} = require('child_process');
const {requireFreePorts} = require('../scripts/dev-port-check');

test('repository browser and Flask ports are distinct', () => {
  const config = require('../bs-config');
<<<<<<< HEAD
  assert.equal(config.port, Number(process.env.BROWSERSYNC_DEV_PORT || 3082));
  assert.equal(config.ui.port, Number(process.env.BROWSERSYNC_UI_PORT || 3083));
  assert.equal(config.proxy, `http://127.0.0.1:${process.env.FLASK_DEV_PORT || 5081}`);
=======
  assert.equal(config.port, Number(process.env.BROWSERSYNC_DEV_PORT || 3080));
  assert.equal(config.ui.port, Number(process.env.BROWSERSYNC_UI_PORT || 3081));
  assert.equal(config.proxy, `http://127.0.0.1:${process.env.FLASK_DEV_PORT || 5080}`);
>>>>>>> dev
});

test('occupied backend fails before starting any application from another cwd', async () => {
  const server = http.createServer((req, res) => res.end('other repository'));
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  try {
    const port = server.address().port;
    await assert.rejects(requireFreePorts([port]), /sudah dipakai/);
    const result = await new Promise((resolve, reject) => {
      const child = spawn(process.execPath, [path.resolve(__dirname, '../scripts/run-dev.js')], {
        cwd: __dirname, env: {...process.env, FLASK_DEV_PORT: String(port)}, windowsHide: true,
      });
      let output = '';
      child.stdout.on('data', data => {output += data;});
      child.stderr.on('data', data => {output += data;});
      child.on('error', reject);
      child.on('exit', code => resolve({code, output}));
    });
    assert.equal(result.code, 1);
    assert.match(result.output, /sudah dipakai/);
    assert.doesNotMatch(result.output, /Generated FLASK_SECRET/);
  } finally { await new Promise(resolve => server.close(resolve)); }
});

test('invalid and duplicate ports are rejected', async () => {
  await assert.rejects(requireFreePorts([5081, 5081]), /berbeda/);
  await assert.rejects(requireFreePorts([NaN]), /tidak valid/);
});

test('BrowserSync proxies the configured backend, not port 5000', async () => {
  const backend = http.createServer((req, res) => res.end('hris-saas-1 fixture'));
  await new Promise(resolve => backend.listen(0, '127.0.0.1', resolve));
  const bs = require('browser-sync').create();
  try {
    const portProbe = http.createServer();
    await new Promise(resolve => portProbe.listen(0, '127.0.0.1', resolve));
    const proxyPort = portProbe.address().port;
    await new Promise(resolve => portProbe.close(resolve));
    await new Promise((resolve, reject) => bs.init({
      ...require('../bs-config'), proxy: `http://127.0.0.1:${backend.address().port}`,
      port: proxyPort, ui: false, open: false, files: false, online: false, logLevel: 'silent',
    }, error => error ? reject(error) : resolve()));
    const response = await fetch(bs.getOption('urls').get('local'));
    assert.equal(response.status, 200);
    assert.equal(await response.text(), 'hris-saas-1 fixture');
  } finally {
    bs.exit();
    await new Promise(resolve => backend.close(resolve));
  }
});
