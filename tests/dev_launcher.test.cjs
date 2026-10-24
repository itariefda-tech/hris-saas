const {test} = require('node:test');
const assert = require('node:assert/strict');
const http = require('http');
const path = require('path');
const {spawn} = require('child_process');
const {
  requireFreePorts,
  resolveDevPorts,
  getSlotPorts,
  getPreferredSlot,
  resolveSessionCookieName,
} = require('../scripts/dev-port-check');

test('repository browser and Flask ports are distinct', () => {
  const config = require('../bs-config');
  assert.equal(config.port, Number(process.env.BROWSERSYNC_DEV_PORT || 3080));
  assert.equal(config.ui.port, Number(process.env.BROWSERSYNC_UI_PORT || 3081));
  assert.equal(config.proxy, `http://127.0.0.1:${process.env.FLASK_DEV_PORT || 5080}`);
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

test('slot derivation and cookie name isolation across repos and worktrees', () => {
  assert.equal(getPreferredSlot('hris-saas-antigravity'), 0);
  assert.equal(getPreferredSlot('hris-saas-1'), 1);
  assert.equal(getPreferredSlot('hris-saas-2'), 2);
  assert.equal(getPreferredSlot('my-worktree_3'), 3);
  assert.equal(getPreferredSlot('other-repo'), 0);

  assert.deepEqual(getSlotPorts(0), { flaskPort: 5080, browserSyncPort: 3080, browserSyncUiPort: 3081 });
  assert.deepEqual(getSlotPorts(1), { flaskPort: 5081, browserSyncPort: 3082, browserSyncUiPort: 3083 });
  assert.deepEqual(getSlotPorts(2), { flaskPort: 5082, browserSyncPort: 3084, browserSyncUiPort: 3085 });

  assert.equal(resolveSessionCookieName('hris-saas-1'), 'hris_saas_1_dev_session');
  assert.equal(resolveSessionCookieName('hris-saas-antigravity'), 'hris_antigravity_dev_session');
  assert.equal(resolveSessionCookieName('hris-worktree-a'), 'hris_hris_worktree_a_dev_session');
  assert.equal(resolveSessionCookieName('hris-saas-1', 'custom_cookie'), 'custom_cookie');
});

test('resolveDevPorts automatically finds free slot when preferred slot is occupied', async () => {
  const dummyServer = http.createServer((req, res) => res.end('occupied'));
  // Listen on slot 0 flask port (5080)
  await new Promise((resolve, reject) => {
    dummyServer.once('error', reject);
    dummyServer.listen(5080, '127.0.0.1', resolve);
  }).catch(() => {
    // If 5080 is already occupied externally (e.g. by another running instance), that's fine too
  });

  try {
    const result = await resolveDevPorts({
      repoRoot: path.resolve(__dirname, 'fixtures/hris-saas-antigravity'),
      flaskOnly: false,
    });
    // Since 5080 is occupied, it should auto-allocate slot 1 or higher, not fail!
    assert.notEqual(result.flaskPort, 5080);
    assert.equal(result.autoAllocated, true);
    assert.equal(result.isExplicit, false);
    assert.equal(result.cookieName, 'hris_antigravity_dev_session');
  } finally {
    await new Promise(resolve => dummyServer.close(() => resolve())).catch(() => {});
  }
});
