// Copies the Python package, README and licence into this folder before npm packs it.
"use strict";
const fs = require("fs");
const path = require("path");
const root = path.join(__dirname, "..");

fs.rmSync(path.join(__dirname, "studio"), { recursive: true, force: true });
fs.cpSync(path.join(root, "studio"), path.join(__dirname, "studio"), {
  recursive: true,
  filter: (src) => !/(__pycache__|[\\/]tests$|\.pyc$|\.DS_Store$)/.test(src),
});
for (const f of ["README.md", "LICENSE"]) fs.copyFileSync(path.join(root, f), path.join(__dirname, f));
