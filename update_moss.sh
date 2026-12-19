#!/usr/bin/env bash
# Update moss-image-mac: pull the latest code, then fetch any new runtime or model files.
# Put this file in the moss-image-mac folder and run:  bash update_moss.sh
# Your images (outputs/), moss_gui.py and moss_gui_times.json are not touched.
set -euo pipefail
cd "$(dirname "$0")"

say()  { printf '\033[1;34m==>\033[0m %s\n' "$*"; }
die()  { printf '\033[1;31merror:\033[0m %s\n' "$*" >&2; exit 1; }

[[ -d .git ]] || die "This folder isn't a git clone, so it can't be updated with git. Re-clone it instead."
[[ -f setup.sh ]] || die "Run this from the moss-image-mac folder."

# Stop the backend if it's running: the runtime may be replaced.
for pid in $(lsof -ti tcp:"${MOSS_PORT:-18765}" -sTCP:LISTEN 2>/dev/null); do
  if ps -o comm= -p "$pid" | grep -q 'sd-server$'; then
    say "Stopping the running backend (start it again with ./start_server.sh)"
    kill "$pid" || true
    sleep 2
  fi
done

# Refuse to pull over changes made to the repo's own files.
if [[ -n "$(git status --porcelain --untracked-files=no)" ]]; then
  git status --short --untracked-files=no
  die "Files from the repo have been changed (listed above). Nothing was updated."
fi

old_tag=$(grep -m1 '^SDCPP_TAG=' setup.sh | cut -d'"' -f2)
old_rev=$(git rev-parse --short HEAD)

say "Checking GitHub for updates"
git pull --ff-only
new_rev=$(git rev-parse --short HEAD)
new_tag=$(grep -m1 '^SDCPP_TAG=' setup.sh | cut -d'"' -f2)

if [[ "$old_rev" == "$new_rev" ]]; then
  say "Already up to date ($new_rev). Checking files anyway."
else
  say "Updated code: $old_rev -> $new_rev"
  git log --oneline "$old_rev..$new_rev" | head -20
fi

# setup.sh skips the runtime whenever bin/sd-cli exists, so move the old one aside
# when the pinned version changed. Kept as bin.old-* in case you need to go back.
if [[ "$old_tag" != "$new_tag" && -d bin ]]; then
  keep="bin.old-$old_tag"
  say "Renderer version changed: $old_tag -> $new_tag (old copy kept as $keep)"
  rm -rf "$keep"
  mv bin "$keep"
  # the image-to-SVG tool lives in bin too; bring it back so it doesn't need rebuilding
  if [[ -x "$keep/llama-mtmd-cli" ]]; then
    mkdir -p bin && cp "$keep/llama-mtmd-cli" bin/
  fi
fi

args=()
[[ -d models/svg ]] && args+=(--svg)      # keep the SVG option updated if you installed it
say "Running setup.sh ${args[*]:-} (downloads only what's new or missing)"
./setup.sh "${args[@]+"${args[@]}"}"

say "Done. Renderer: $new_tag, code: $new_rev"
