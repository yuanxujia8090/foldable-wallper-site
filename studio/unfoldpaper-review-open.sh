#!/bin/bash
set -euo pipefail
store="$HOME/.local/state/unfoldpaper"
cd "$store/runtime/studio"
count=$("$HOME/miniconda3/bin/python3" -E -s -B -c 'import queue_art as q; print(sum(q.status(p) == "pending" for p in q.batches()))')
if (( count > 0 )); then
  /usr/bin/open -a Terminal "$store/审核壁纸.command"
  echo "已请求打开本机审核页，待审 $count 张"
fi
