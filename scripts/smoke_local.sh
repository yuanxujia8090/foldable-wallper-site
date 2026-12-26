#!/usr/bin/env bash
# Exercise the generator in temporary directories and check committed outputs in place.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
python3 -B scripts/build_pages.py --check
python3 -B -m unittest discover -s tests
node --check public/app.js
node --check public/detail.js
node --check public/wallpapers.js
node tests/test_search.js

# real wallpapers.js: img block wins, download name keeps the real extension
node -e '
const fs = require("fs");
const path = require("path");
const root = process.argv[1];
const win = { document: { getElementById: () => null } };
new Function("window", fs.readFileSync(path.join(root, "wallpapers.js"), "utf8"))(win);
const webp = { id: "paper-01", download_filename: "paper-01.webp",
  img: { thumb: "https://img.example/t.webp", strip: "https://img.example/t.webp", full: "https://img.example/w/paper-01/hd-q95.webp" } };
const picsum = { id: "wp-1029", download_filename: "wp-1029.jpg",
  img: { thumb: "https://picsum.photos/id/1029/480/270", strip: "https://picsum.photos/id/1029/480/270", full: "https://picsum.photos/id/1029/1600/900" } };
if (win.T9_src(webp, "full") !== webp.img.full) { console.error("FAIL src full"); process.exit(1); }
if (win.T9_src(picsum, "thumb") !== picsum.img.thumb) { console.error("FAIL src thumb"); process.exit(1); }
if (win.T9_downloadName(webp, webp.img.full) !== "paper-01.webp") { console.error("FAIL downloadName webp"); process.exit(1); }
if (win.T9_downloadName(picsum, picsum.img.full) !== "wp-1029.jpg") { console.error("FAIL downloadName jpg"); process.exit(1); }
console.log("PASS wallpapers.js src() + downloadName()");
' "$ROOT/public"

echo "smoke_local OK"
