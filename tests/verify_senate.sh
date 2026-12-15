#!/usr/bin/env bash
# Render the Senate pack and compare it with a senate-demo checkout (default: ../senate-demo at HEAD).
# Proves the kit reproduces the delivered demo exactly. Read-only: uses `git archive`, never modifies the repo.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"; REPO="${1:-$KIT/../senate-demo}"; REF="${2:-HEAD}"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir "$T/ref"; git -C "$REPO" archive "$REF" | tar -x -C "$T/ref"; rm -f "$T/ref/.gitignore"
python3 "$KIT/render.py" senate "$T/out" >/dev/null
(cd "$T/ref" && find . -type f -perm -u+x | sort) > "$T/x1"; (cd "$T/out" && find . -type f -perm -u+x | sort) > "$T/x2"
if diff -r "$T/ref" "$T/out" && diff "$T/x1" "$T/x2"; then
  echo "PASS: Senate pack == senate-demo $(git -C "$REPO" rev-parse --short "$REF") ($(find "$T/ref" -type f | wc -l | tr -d ' ') files, contents and exec bits)"
else echo "FAIL: differences above"; exit 1; fi
