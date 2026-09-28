const path = require('path');
const { requireFreePorts } = require('./dev-port-check');

process.chdir(path.resolve(__dirname, '..'));
const config = require('../bs-config');

(async () => {
  await requireFreePorts([config.port, config.ui.port]);
  await require('wait-on')({resources: [`tcp:127.0.0.1:${process.env.FLASK_DEV_PORT || 5080}`], timeout: 60000});
  require('browser-sync').create().init(config, error => {
    if (error) { console.error(error.message); process.exit(1); }
  });
})().catch(error => { console.error(error.message); process.exit(1); });
