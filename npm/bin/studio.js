#!/usr/bin/env node
// Finds Python 3.9+ and runs the studio code shipped in this package.
"use strict";
const { spawn, spawnSync } = require("child_process");
const path = require("path");

const candidates = process.env.STUDIO_PYTHON
  ? [[process.env.STUDIO_PYTHON]]
  : process.platform === "win32" ? [["py", "-3"], ["python"], ["python3"]] : [["python3"], ["python"]];
const python = candidates.find(([cmd, ...pre]) =>
  spawnSync(cmd, [...pre, "-c", "import sys; sys.exit(sys.version_info < (3, 9))"], { stdio: "ignore" }).status === 0);

if (!python) {
  console.error("studio needs Python 3.9 or newer. Install it from https://www.python.org/downloads/ and try again,\n" +
                "or set STUDIO_PYTHON to the Python you want to use.");
  process.exit(1);
}

const [cmd, ...pre] = python;
const child = spawn(cmd, [...pre, path.join(__dirname, "..", "run.py"), ...process.argv.slice(2)], { stdio: "inherit" });
for (const sig of ["SIGINT", "SIGTERM", "SIGHUP"]) process.on(sig, () => child.kill(sig));
child.on("error", (e) => { console.error(e.message); process.exit(1); });
child.on("exit", (code, signal) => process.exit(signal ? 1 : code));
