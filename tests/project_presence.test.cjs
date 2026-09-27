// Deterministic execution of the real poller. No browser, network, or real timers.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../static/js/project_presence.js'), 'utf8');
const ok = (present, not_arrived = 2) => ({
  ok: true, redirected: false,
  json: async () => ({present, not_arrived, updated_at: '28-09-2026 10:00'}),
});

function harness({status = true, counters = true, headers = true} = {}) {
  const nodes = {
    '[data-project-present]': counters ? {textContent: '1'} : null,
    '[data-project-not-arrived]': counters ? {textContent: '2'} : null,
    '[data-project-presence-updated]': status ? {textContent: 'Initial'} : null,
  };
  const header = {isConnected: true, dataset: {projectPresenceUrl: '/dashboard/admin/projects/901/presence'},
    querySelector: selector => nodes[selector]};
  let id = 0;
  const timers = new Map(), events = {}, responses = [], calls = [];
  const document = {hidden: false, querySelectorAll: () => headers ? [header] : []};
  const sandbox = {
    document, AbortController,
    window: {addEventListener(name, handler) { (events[name] ??= []).push(handler); }},
    setTimeout(fn, ms) { timers.set(++id, {fn, ms}); return id; },
    clearTimeout(key) { timers.delete(key); },
    fetch: async (url, options) => {
      calls.push({url, options});
      const next = responses.shift();
      if (next instanceof Error) throw next;
      return typeof next === 'function' ? next(options.signal) : next;
    },
  };
  const context = vm.createContext(sandbox);
  const execute = () => vm.runInContext(source, context);
  execute();
  const count = ms => [...timers.values()].filter(timer => timer.ms === ms).length;
  function fire(ms) {
    const entry = [...timers].find(([, timer]) => timer.ms === ms);
    assert.ok(entry, 'Expected timer ' + ms);
    timers.delete(entry[0]);
    return entry[1].fn();
  }
  const emit = (name, event = {}) => events[name]?.forEach(handler => handler(event));
  return {nodes, header, document, responses, calls, count, fire, emit, execute};
}

test('two successful 60-second refreshes keep scheduling and exact Site URL', async () => {
  const h = harness();
  for (const value of [3, 4]) {
    h.responses.push(ok(value));
    await h.fire(60000);
    assert.equal(String(h.nodes['[data-project-present]'].textContent), String(value));
    assert.match(h.nodes['[data-project-presence-updated]'].textContent, /Diperbarui/);
    assert.equal(h.count(60000), 1);
    assert.equal(h.count(15000), 0);
  }
  assert.equal(h.calls.length, 2);
  assert.ok(h.calls.every(call => call.url === '/dashboard/admin/projects/901/presence'
    && call.options.cache === 'no-store' && call.options.credentials === 'same-origin'));
});

test('missing optional status node cannot break success, failure, or retry', async () => {
  const h = harness({status: false});
  h.responses.push(ok(3), new Error('offline'), ok(5));
  for (const expected of ['3', '—', '5']) {
    await h.fire(60000);
    assert.equal(String(h.nodes['[data-project-present]'].textContent), expected);
    assert.equal(h.count(60000), 1);
  }
});

test('HTTP, redirect, malformed payload, and network errors recover without false zero', async () => {
  const h = harness();
  for (const response of [
    {ok: false}, {ok: true, redirected: true},
    {ok: true, json: async () => ({present: -1, not_arrived: 2, updated_at: 'x'})},
    {ok: true, json: async () => { throw new SyntaxError('invalid JSON'); }},
    new Error('offline'),
  ]) {
    h.responses.push(response, ok(6));
    await h.fire(60000);
    assert.equal(h.nodes['[data-project-present]'].textContent, '—');
    assert.equal(h.nodes['[data-project-not-arrived]'].textContent, '—');
    assert.match(h.nodes['[data-project-presence-updated]'].textContent, /mencoba lagi/);
    assert.equal(h.count(60000), 1);
    await h.fire(60000);
    assert.equal(String(h.nodes['[data-project-present]'].textContent), '6');
  }
});

test('15-second request timeout aborts and next refresh recovers', async () => {
  const h = harness();
  h.responses.push(signal => new Promise((resolve, reject) => {
    signal.addEventListener('abort', () => reject(new Error('timeout')));
  }));
  const pending = h.fire(60000);
  assert.equal(h.count(15000), 1);
  h.fire(15000);
  await pending;
  assert.equal(h.calls[0].options.signal.aborted, true);
  assert.equal(h.nodes['[data-project-present]'].textContent, '—');
  h.responses.push(ok(7));
  await h.fire(60000);
  assert.equal(String(h.nodes['[data-project-present]'].textContent), '7');
});

test('hidden tab skips fetch; detached header stops; duplicate initialization is ignored', async () => {
  const h = harness();
  h.execute();
  assert.equal(h.count(60000), 1);
  h.document.hidden = true;
  await h.fire(60000);
  assert.equal(h.calls.length, 0);
  assert.equal(h.count(60000), 1);
  h.document.hidden = false;
  h.responses.push(ok(8));
  await h.fire(60000);
  h.header.isConnected = false;
  await h.fire(60000);
  assert.equal(h.calls.length, 1);
  assert.equal(h.count(60000), 0);
});

test('absent permission binding or required counter nodes does not start polling', () => {
  assert.equal(harness({headers: false}).count(60000), 0);
  assert.equal(harness({counters: false}).count(60000), 0);
});

test('pagehide cancels polling and persisted pageshow resumes once', async () => {
  const h = harness();
  h.emit('pagehide');
  assert.equal(h.count(60000), 0);
  h.responses.push(ok(9));
  h.emit('pageshow', {persisted: true});
  await new Promise(resolve => setImmediate(resolve));
  assert.equal(String(h.nodes['[data-project-present]'].textContent), '9');
  assert.equal(h.count(60000), 1);
  h.emit('pageshow', {persisted: true});
  assert.equal(h.calls.length, 1);
});

test('late response from before pagehide cannot overwrite resumed page or duplicate timers', async () => {
  const h = harness();
  let resolveOld;
  h.responses.push(() => new Promise(resolve => { resolveOld = resolve; }));
  const pending = h.fire(60000);
  h.emit('pagehide');
  h.responses.push(ok(10));
  h.emit('pageshow', {persisted: true});
  await new Promise(resolve => setImmediate(resolve));
  resolveOld(ok(1));
  await pending;
  assert.equal(String(h.nodes['[data-project-present]'].textContent), '10');
  assert.equal(h.count(60000), 1);
  assert.equal(h.count(15000), 0);
});
