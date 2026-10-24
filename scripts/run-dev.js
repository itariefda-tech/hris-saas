const { spawn } = require("child_process");
const path = require("path");
const { resolveDevPorts } = require("./dev-port-check");

const isWindows = process.platform === "win32";
const command = isWindows ? path.join("scripts", "run-dev.cmd") : "sh";
const args = isWindows ? [] : [path.join("scripts", "run-dev.sh")];

async function start() {
  const repoRoot = path.resolve(__dirname, "..");
  const devEnv = await resolveDevPorts({ repoRoot, flaskOnly: false });

  process.env.FLASK_DEV_PORT = String(devEnv.flaskPort);
  process.env.BROWSERSYNC_DEV_PORT = String(devEnv.browserSyncPort);
  process.env.BROWSERSYNC_UI_PORT = String(devEnv.browserSyncUiPort);
  process.env.HRIS_SESSION_COOKIE_NAME = devEnv.cookieName;

  if (devEnv.autoAllocated) {
    console.log(`[Multi-Instance] Port default slot ${devEnv.preferredSlot} (Flask: ${5080 + devEnv.preferredSlot}) sedang dipakai oleh repo/proses lain.`);
    console.log(`[Multi-Instance] Otomatis menggunakan slot port bebas ${devEnv.slot} (Flask: ${devEnv.flaskPort}, BrowserSync: ${devEnv.browserSyncPort}, UI: ${devEnv.browserSyncUiPort}).`);
  }

  console.log(`Repo: ${repoRoot}`);
  console.log(`Browser: http://localhost:${devEnv.browserSyncPort} | Flask: http://127.0.0.1:${devEnv.flaskPort} | BrowserSync UI: http://localhost:${devEnv.browserSyncUiPort}`);
  console.log(`Session cookie: ${devEnv.cookieName}`);

  const child = spawn(command, args, {
    cwd: repoRoot,
    stdio: "inherit",
    shell: isWindows,
    env: process.env,
  });

  child.on("exit", (code, signal) => {
    if (signal) {
      process.kill(process.pid, signal);
      return;
    }
    process.exit(code ?? 0);
  });
}
start().catch(error => { console.error(error.message); process.exitCode = 1; });
