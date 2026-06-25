const fs = require("fs");

function findBrowser() {
  if (process.env.BROWSER) {
    return process.env.BROWSER;
  }

  if (process.platform !== "win32") {
    return undefined;
  }

  const candidates = [
    process.env.EDGE_BROWSER,
    process.env.ProgramFiles && `${process.env.ProgramFiles}\\Microsoft\\Edge\\Application\\msedge.exe`,
    process.env["ProgramFiles(x86)"] && `${process.env["ProgramFiles(x86)"]}\\Microsoft\\Edge\\Application\\msedge.exe`
  ].filter(Boolean);

  return candidates.find((candidate) => fs.existsSync(candidate)) || "microsoft-edge";
}

module.exports = {
  proxy: "http://127.0.0.1:5000",
  files: [
    "templates/**/*.html",
    "static/**/*.css",
    "static/**/*.js"
  ],
  port: 3000,
  open: "local",
  browser: findBrowser(),
  notify: false,
  reloadDelay: 200
};
