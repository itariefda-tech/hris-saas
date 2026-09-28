const net = require('net');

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

module.exports = { requireFreePorts };
