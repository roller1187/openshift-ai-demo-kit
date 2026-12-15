#!/usr/bin/env bash
# Report how the kit's Senate pack differs from the delivered senate-demo repo (default ../senate-demo at c64f4dd,
# the commit that was demoed). Read-only (git archive). Differences are expected once the kit evolves; this shows
# exactly what changed since delivery. The regression guard is the snapshot check (./kit.sh test), not this.
set -euo pipefail
KIT="$(cd "$(dirname "$0")/.." && pwd)"; REPO="${1:-$KIT/../senate-demo}"; REF="${2:-c64f4dd}"
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir "$T/ref"; git -C "$REPO" archive "$REF" | tar -x -C "$T/ref"; rm -f "$T/ref/.gitignore"
python3 "$KIT/render.py" senate "$T/out" >/dev/null
if diff -ru "$T/ref" "$T/out" > "$T/d"; then echo "IDENTICAL to delivered senate-demo $REF"
else echo "Differences from delivered senate-demo $REF:"; sed "s|$T/ref|delivered|; s|$T/out|kit|" "$T/d"; fi
