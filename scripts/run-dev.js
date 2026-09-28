const { spawn } = require("child_process");
const path = require("path");
const { requireFreePorts } = require("./dev-port-check");

const isWindows = process.platform === "win32";
const command = isWindows ? path.join("scripts", "run-dev.cmd") : "sh";
const args = isWindows ? [] : [path.join("scripts", "run-dev.sh")];

async function start() {
  const port = Number(process.env.FLASK_DEV_PORT || 5080);
  await requireFreePorts([port, 3080, 3081]);
  console.log(`Repo: ${path.resolve(__dirname, "..")}`);
  console.log(`Browser: http://localhost:3080 | Flask: http://127.0.0.1:${port}`);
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
