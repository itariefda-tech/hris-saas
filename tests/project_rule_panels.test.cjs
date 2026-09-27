// Execute the real inline panel code against a tiny synthetic DOM.
// This verifies JS wiring/reset/submit, not browser layout or visual acceptance.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

function element(value = '') {
  return {value, disabled: false, dataset: {}, style: {}, listeners: {},
    addEventListener(event, handler) { this.listeners[event] = handler; },
    closest() { return {style: {}}; }, scrollIntoView() {}};
}

async function panel(kind, projectSiteId) {
  const fields = Object.fromEntries([
    'id', 'scope_type', 'site_id', 'client_id', 'employee_id', 'shift_id', 'name',
    'status', 'break_type', 'break_paid', 'break_minutes', 'break_min_minutes',
    'break_max_minutes', 'break_start', 'break_end', 'effective_from', 'effective_to',
    'holiday_date', 'recurrence_type', 'pay_status', 'holiday_type',
  ].map(name => [name, element()]));
  fields.scope_type.value = projectSiteId ? 'SITE' : (kind === 'break' ? 'CLIENT' : 'TENANT');
  fields.site_id.options = [
    {value: '', dataset: {}},
    {value: '901', dataset: {clientId: '901'}},
    {value: '904', dataset: {clientId: '901'}},
  ];
  Object.defineProperty(fields.site_id, 'selectedOptions', {get() {
    return this.options.filter(option => option.value === this.value);
  }});
  fields.employee_id.options = [{value: '', dataset: {}, style: {}},
    {value: '901', dataset: {siteId: '901'}, style: {}}];
  fields.employee_id.selectedIndex = 0;
  const form = {...element(), elements: fields, reset() {
    fields.scope_type.value = projectSiteId ? 'SITE' : (kind === 'break' ? 'CLIENT' : 'TENANT');
    fields.site_id.value = projectSiteId;
  }};
  const nodes = new Map([[ '[data-' + kind + '-form]', form ]]);
  const root = {...element(), dataset: {projectSiteId}, querySelector(selector) {
    if (!nodes.has(selector)) nodes.set(selector, element());
    return nodes.get(selector);
  }, querySelectorAll() { return []; }};
  const projectFilter = element('904'); // A sibling/global filter must not override the path.
  const calls = [];
  let fail = false;
  class FakeFormData {
    constructor(form) { this.form = form; }
    entries() { return Object.entries(this.form.elements)
      .filter(([, node]) => !node.disabled).map(([name, node]) => [name, node.value]); }
  }
  const sandbox = {URL, URLSearchParams, FormData: FakeFormData,
    document: {querySelector(selector) {
      if (selector === '[data-' + kind + '-root]') return root;
      if (selector === 'meta[name="csrf-token"]') return {content: 'test-csrf'};
      if (selector === '[data-project-filter]') return projectFilter;
      return null;
    }, querySelectorAll() { return []; }},
    window: {location: {search: '?site_id=904', href: 'http://localhost/?site_id=904', origin: 'http://localhost'},
      history: {replaceState() {}}},
    fetch: async (url, options) => {
      calls.push({url, options});
      return {ok: !fail, status: fail ? 403 : 200,
        json: async () => fail ? {ok: false, message: 'Scope denied'} : {ok: true, data: []}};
    },
  };
  const filename = path.join(__dirname, '..', 'templates', 'dashboard',
    kind === 'break' ? '_break_management_panel.html' : '_holiday_calendar_panel.html');
  const source = fs.readFileSync(filename, 'utf8').match(/<script>([\s\S]*?)<\/script>/)[1];
  const exposed = source.replace(/\}\)\(\);\s*$/, 'globalThis.panelApi = {api, load, resetForm, syncScope};\n})();');
  vm.runInNewContext(exposed, sandbox, {filename});
  await sandbox.panelApi.load();
  return {fields, form, nodes, calls, api: sandbox.panelApi, deny() { fail = true; }};
}

for (const kind of ['break', 'holiday']) {
  test(kind + ': Project path survives load, scope tampering, reset and submit', async () => {
    const p = await panel(kind, '901');
    const resource = kind === 'break' ? 'break-schedules' : 'holidays';
    assert.equal(p.fields.site_id.value, '901');
    assert.equal(p.fields.scope_type.value, 'SITE');
    assert.ok(p.calls.every(call => call.url.startsWith('/api/projects/901/' + resource)));
    assert.ok(p.calls.every(call => !call.url.includes('site_id=904')));
    p.fields.site_id.value = '904';
    p.fields.scope_type.value = 'TENANT';
    p.api.syncScope();
    assert.equal(p.fields.site_id.value, '901');
    assert.equal(p.fields.scope_type.value, 'SITE');
    p.fields.id.value = '77';
    p.api.resetForm();
    assert.equal(p.fields.id.value, '');
    assert.equal(p.fields.site_id.value, '901');
    assert.equal(p.fields.scope_type.value, 'SITE');
    p.fields.name.value = 'Synthetic';
    p.fields.site_id.value = '904';
    await p.form.listeners.submit({preventDefault() {}});
    const write = p.calls.findLast(call => call.options.method === 'POST');
    assert.equal(write.url, '/api/projects/901/' + resource);
    assert.equal(JSON.parse(write.options.body).site_id, 901);
    assert.equal(write.options.headers['X-CSRF-Token'], 'test-csrf');
    await p.api.api('/api/' + resource + '/77/archive', {method: 'POST', body: '{}'});
    assert.equal(p.calls.at(-1).url, '/api/projects/901/' + resource + '/77/archive');
    p.deny();
    await p.api.load();
    assert.equal(p.nodes.get('[data-' + kind + '-status]').textContent, 'Scope denied');
  });

  test(kind + ': global panel keeps global API', async () => {
    const p = await panel(kind, '');
    assert.ok(p.calls.every(call => !call.url.startsWith('/api/projects/')));
    const resource = kind === 'break' ? 'break-schedules' : 'holidays';
    await p.api.api('/api/' + resource + '/77', {method: 'PUT', body: '{}'});
    assert.equal(p.calls.at(-1).url, '/api/' + resource + '/77');
  });
}
