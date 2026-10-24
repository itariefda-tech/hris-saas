const fs = require('fs');
const path = require('path');
const net = require('net');

function loadDotEnv(repoRoot) {
  const result = {};
  for (const filename of ['.env', '.env.local']) {
    const fullPath = path.join(repoRoot, filename);
    if (!fs.existsSync(fullPath)) continue;
    try {
      const content = fs.readFileSync(fullPath, 'utf8');
      for (const line of content.split(/\r?\n/)) {
        const trimmed = line.trim();
        if (!trimmed || trimmed.startsWith('#')) continue;
        const match = trimmed.match(/^([^=]+)=(.*)$/);
        if (!match) continue;
        const key = match[1].trim();
        let val = match[2].trim();
        if ((val.startsWith('"') && val.endsWith('"')) || (val.startsWith("'") && val.endsWith("'"))) {
          val = val.slice(1, -1);
        }
        result[key] = val;
      }
    } catch {
      // ignore read errors
    }
  }
  return result;
}

function checkPortFree(port, host = '127.0.0.1') {
  return new Promise((resolve) => {
    const probe = net.createServer();
    probe.once('error', () => resolve(false));
    probe.listen({ port, host, exclusive: true }, () => probe.close(() => resolve(true)));
  });
}

async function arePortsFree(ports, host = '127.0.0.1') {
  for (const port of ports) {
    const free = await checkPortFree(port, host);
    if (!free) return false;
  }
  return true;
}

async function requireFreePorts(ports) {
  if (new Set(ports).size !== ports.length) throw new Error('Port Flask dan BrowserSync harus berbeda.');
  for (const port of ports) {
    if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error(`Port tidak valid: ${port}`);
    await new Promise((resolve, reject) => {
      const probe = net.createServer();
      probe.once('error', () => reject(new Error(`Port ${port} sudah dipakai. Server tidak dijalankan; periksa terminal/repo pemilik port tersebut.`)));
      probe.listen({port, host: '127.0.0.1', exclusive: true}, () => probe.close(resolve));
    });
  }
}

function getSlotPorts(slot) {
  return {
    flaskPort: 5080 + slot,
    browserSyncPort: 3080 + (slot * 2),
    browserSyncUiPort: 3081 + (slot * 2),
  };
}

function getPreferredSlot(repoName) {
  const match = repoName.match(/[-_](\d+)$/);
  if (match) {
    return parseInt(match[1], 10);
  }
  if (/antigravity/i.test(repoName)) {
    return 0;
  }
  return 0;
}

function resolveSessionCookieName(repoName, customCookie) {
  if (customCookie && customCookie.trim()) return customCookie.trim();
  const clean = repoName.toLowerCase().replace(/[^a-z0-9]+/g, '_').replace(/^_+|_+$/g, '');
  if (clean === 'hris_saas_1') return 'hris_saas_1_dev_session';
  if (clean === 'hris_saas_antigravity') return 'hris_antigravity_dev_session';
  return `hris_${clean}_dev_session`;
}

async function resolveDevPorts({ repoRoot = path.resolve(__dirname, '..'), flaskOnly = false } = {}) {
  const repoName = path.basename(repoRoot);
  const dotEnv = loadDotEnv(repoRoot);

  const envFlask = process.env.FLASK_DEV_PORT || dotEnv.FLASK_DEV_PORT;
  const envBs = process.env.BROWSERSYNC_DEV_PORT || dotEnv.BROWSERSYNC_DEV_PORT;
  const envBsUi = process.env.BROWSERSYNC_UI_PORT || dotEnv.BROWSERSYNC_UI_PORT;
  const cookieName = resolveSessionCookieName(repoName, process.env.HRIS_SESSION_COOKIE_NAME || dotEnv.HRIS_SESSION_COOKIE_NAME);

  const isExplicit = Boolean(envFlask);

  if (isExplicit) {
    const flaskPort = Number(envFlask);
    if (flaskOnly) {
      await requireFreePorts([flaskPort]);
      return { flaskPort, cookieName, isExplicit: true, autoAllocated: false };
    }
    const offset = flaskPort - 5080;
    const browserSyncPort = Number(envBs || (offset >= 0 ? 3080 + (offset * 2) : 3080));
    const browserSyncUiPort = Number(envBsUi || browserSyncPort + 1);
    await requireFreePorts([flaskPort, browserSyncPort, browserSyncUiPort]);
    return {
      flaskPort,
      browserSyncPort,
      browserSyncUiPort,
      cookieName,
      isExplicit: true,
      autoAllocated: false,
    };
  }

  // Auto-slot mode
  const preferredSlot = getPreferredSlot(repoName);
  const preferredPorts = getSlotPorts(preferredSlot);
  const portsToCheck = flaskOnly
    ? [preferredPorts.flaskPort]
    : [preferredPorts.flaskPort, preferredPorts.browserSyncPort, preferredPorts.browserSyncUiPort];

  const preferredFree = await arePortsFree(portsToCheck);
  if (preferredFree) {
    return {
      ...preferredPorts,
      cookieName,
      isExplicit: false,
      autoAllocated: false,
      slot: preferredSlot,
    };
  }

  // Preferred slot is occupied; find next free slot (search up to 20 slots)
  for (let s = 0; s < 20; s++) {
    if (s === preferredSlot) continue;
    const candidate = getSlotPorts(s);
    const candidatePorts = flaskOnly
      ? [candidate.flaskPort]
      : [candidate.flaskPort, candidate.browserSyncPort, candidate.browserSyncUiPort];
    const free = await arePortsFree(candidatePorts);
    if (free) {
      return {
        ...candidate,
        cookieName,
        isExplicit: false,
        autoAllocated: true,
        slot: s,
        preferredSlot,
      };
    }
  }

  throw new Error(`Tidak menemukan slot port dev bebas antara 5080-5100.`);
}

module.exports = {
  loadDotEnv,
  checkPortFree,
  arePortsFree,
  requireFreePorts,
  getSlotPorts,
  getPreferredSlot,
  resolveSessionCookieName,
  resolveDevPorts,
};
