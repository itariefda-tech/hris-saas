const { spawn } = require("child_process");
const path = require("path");
const { requireFreePorts } = require("./dev-port-check");

const isWindows = process.platform === "win32";
const command = isWindows ? path.join("scripts", "run-dev.cmd") : "sh";
const args = isWindows ? [] : [path.join("scripts", "run-dev.sh")];

async function start() {
<<<<<<< HEAD
  const flaskPort = Number(process.env.FLASK_DEV_PORT || 5081);
  const browserSyncPort = Number(process.env.BROWSERSYNC_DEV_PORT || 3082);
  const browserSyncUiPort = Number(process.env.BROWSERSYNC_UI_PORT || 3083);
  await requireFreePorts([flaskPort, browserSyncPort, browserSyncUiPort]);
  console.log(`Repo: ${path.resolve(__dirname, "..")}`);
  console.log(`Browser: http://localhost:${browserSyncPort} | Flask: http://127.0.0.1:${flaskPort} | BrowserSync UI: http://localhost:${browserSyncUiPort}`);
=======
  const flaskPort = Number(process.env.FLASK_DEV_PORT || 5080);
  const browserSyncPort = Number(process.env.BROWSERSYNC_DEV_PORT || 3080);
  const browserSyncUiPort = Number(process.env.BROWSERSYNC_UI_PORT || 3081);
  await requireFreePorts([flaskPort, browserSyncPort, browserSyncUiPort]);
  console.log(`Repo: ${path.resolve(__dirname, "..")}`);
  console.log(`Browser: http://localhost:${browserSyncPort} | Flask: http://127.0.0.1:${flaskPort}`);
>>>>>>> dev
  const child = spawn(command, args, {
    cwd: path.resolve(__dirname, ".."),
    stdio: "inherit",
    shell: isWindows,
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
