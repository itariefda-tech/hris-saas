const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync('static/js/project_presence.js', 'utf8');
const template = fs.readFileSync('templates/dashboard/projects/_operational_header.html', 'utf8');
const timers = [];
const present = {textContent: '1'};
const absent = {textContent: '2'};
const header = {dataset: {projectPresenceUrl: '/synthetic'}, isConnected: true,
  querySelector: selector => selector === '[data-project-present]' ? present : selector === '[data-project-not-arrived]' ? absent : null};
vm.runInNewContext(source, {
  document: {hidden: false, querySelectorAll: () => [header]},
  window: {addEventListener() {}},
  AbortController,
  setTimeout: (fn, ms) => {timers.push({fn, ms}); return timers.length;},
  clearTimeout() {},
  fetch: async () => ({ok: true, redirected: false, json: async () => ({present: 3, not_arrived: 4, updated_at: 'synthetic'})}),
});
(async () => {
  let error = null;
  try { await timers[0].fn(); } catch (e) { error = `${e.name}: ${e.message}`; }
  console.log(JSON.stringify({
    operational_template_has_updated_target: template.includes('data-project-presence-updated'),
    successful_fetch_result: {present: present.textContent, not_arrived: absent.textContent},
    uncaught_error: error,
    scheduled_60_second_callbacks: timers.filter(t => t.ms === 60000).length,
  }));
})();
