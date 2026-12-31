#!/bin/bash
# Install the local Hermes scripts. No schedule changes.
set -euo pipefail
umask 077
unset PYTHONPATH PYTHONHOME VIRTUAL_ENV
export PATH="$HOME/.hermes/node/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin"
cd "$(dirname "$0")/.."
store="$HOME/.local/state/unfoldpaper"
runtime="$store/runtime"
scripts="$HOME/.hermes/scripts"
python="$HOME/miniconda3/bin/python3"
"$python" -E -s -B -c 'import numpy, PIL.Image, PIL._webp'
for cmd in node git gh cwebp; do command -v "$cmd" >/dev/null; done
test -d "$scripts"
mkdir -p "$store"
backup="$(mktemp -d "$store/before-sync.XXXXXXXX")"
if [[ -d "$runtime" ]]; then cp -Rp "$runtime" "$backup/runtime"; fi
for file in "$scripts/unfoldpaper-draw.sh" "$scripts/unfoldpaper-release.sh" "$scripts/unfoldpaper-review-open.sh" "$store/审核壁纸.command"; do
  if [[ -f "$file" ]]; then cp -p "$file" "$backup/"; fi
done
echo "Backup $backup"
mkdir -p "$runtime/studio" "$runtime/public/config"
for file in studio/{art,briefs,comfy,daily,queue_art,release,review}.py studio/review.html public/config/devices.json; do
  install -m 600 "$file" "$runtime/$file"
done
install -m 700 studio/unfoldpaper-review-open.sh "$scripts/unfoldpaper-review-open.sh"
cd "$runtime"
"$python" -E -s -B studio/daily.py --help >/dev/null
"$python" -E -s -B studio/release.py --help >/dev/null
"$python" -E -s -B studio/review.py --help >/dev/null
write_entry() {
    local file="$1"
    local action="$2"
    {
        printf '%s\n' '#!/bin/bash' 'set -euo pipefail' 'umask 077' \
          'unset PYTHONPATH PYTHONHOME VIRTUAL_ENV' \
          'export PATH="$HOME/.hermes/node/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin"' \
          'export GIT_TERMINAL_PROMPT=0 GH_PROMPT_DISABLED=1' \
          'cd "$HOME/.local/state/unfoldpaper/runtime"'
        printf 'exec "$HOME/miniconda3/bin/python3" -E -s -B %s\n' "$action"
    } > "$file.tmp"
    chmod 700 "$file.tmp"
    mv "$file.tmp" "$file"
}
write_entry "$scripts/unfoldpaper-draw.sh" "studio/daily.py"
write_entry "$scripts/unfoldpaper-release.sh" "studio/release.py --submit --auto"
write_entry "$store/审核壁纸.command" 'studio/review.py --open 2>>"$HOME/.local/state/unfoldpaper/review.log"'
echo "Review $store/审核壁纸.command"
