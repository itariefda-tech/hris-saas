const http = require("http");
const { spawn } = require("child_process");

const url = process.argv[2] || (process.env.FLASK_DEV_PORT ? `http://127.0.0.1:${process.env.FLASK_DEV_PORT}` : "http://127.0.0.1:5080");
const timeoutMs = 60_000;
const retryMs = 250;
const startedAt = Date.now();

function openBrowser() {
  if (process.platform === "win32") {
    const child = spawn("cmd.exe", ["/d", "/s", "/c", "start", "", `microsoft-edge:${url}`], {
      detached: true,
      stdio: "ignore",
      windowsHide: true,
    });
    child.unref();
    return;
  }

  const command = process.platform === "darwin" ? "open" : "xdg-open";
  const child = spawn(command, [url], { detached: true, stdio: "ignore" });
  child.unref();
}

function probe() {
  const request = http.get(url, { timeout: 1_500 }, (response) => {
    response.resume();
    if (response.statusCode >= 200 && response.statusCode < 400) {
      openBrowser();
      process.exit(0);
    }
    retry();
  });

  request.on("timeout", () => request.destroy());
  request.on("error", retry);
}

function retry() {
  if (Date.now() - startedAt >= timeoutMs) {
    console.error(`Flask did not become ready within ${timeoutMs / 1000}s: ${url}`);
    process.exit(1);
  }
  setTimeout(probe, retryMs);
}

probe();
