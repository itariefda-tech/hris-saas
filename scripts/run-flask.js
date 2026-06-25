const { spawn } = require("child_process");
const path = require("path");

const isWindows = process.platform === "win32";
const command = isWindows ? path.join("scripts", "run-flask.cmd") : "sh";
const args = isWindows ? [] : [path.join("scripts", "run-flask.sh")];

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
