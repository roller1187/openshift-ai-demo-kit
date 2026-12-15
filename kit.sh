#!/usr/bin/env bash
# OpenShift AI demo kit.
#   ./kit.sh list                       customer packs
#   ./kit.sh new <id> "<Display>" [--roles basic,standard,premium]
#                                       scaffold customers/<id>/ from the Senate pack (names renamed; see its TODO.md)
#   ./kit.sh render <customer>          render build/<customer>/ (platform + engine + pack)
#   ./kit.sh <customer> <command...>    render, then run build/<customer>/demo.sh <command...>  (e.g. senate preflight)
#   ./kit.sh landing                    assemble the shared MaaS landing site from every pack (build/_landing/)
#   ./kit.sh test                       leak, consistency, snapshot and scaffold tests (what CI runs)
#   ./kit.sh snapshot <customer>        record the current render as intended (commit tests/snapshots/<id>.sha256)
#   ./kit.sh compare-delivered          diff the Senate pack against the delivered senate-demo repo (report only)
# Persona credentials: customers/<customer>/.credentials (gitignored, never committed); render links them to
# build/<customer>/05-identity/.credentials, where demo.sh expects them.
set -euo pipefail
KIT="$(cd "$(dirname "$0")" && pwd)"
render() {
  python3 "$KIT/render.py" "$1" "$KIT/build/$1"
  if [ -f "$KIT/customers/$1/.credentials" ]; then ln -sf "$KIT/customers/$1/.credentials" "$KIT/build/$1/05-identity/.credentials"
  else echo "note: no customers/$1/.credentials; demo.sh persona commands need it" >&2; fi
}
case "${1:-}" in
  ""|-h|--help) sed -n '2,14p' "$0" ;;
  list) for d in "$KIT"/customers/*/; do n=$(basename "$d"); printf "%-12s %s\n" "$n" "$(awk -F= '$1=="DISPLAY"{print $2}' "$d/profile.env")"; done ;;
  new) python3 "$KIT/scaffold.py" "${@:2}" ;;
  landing) python3 "$KIT/landing.py" "${@:2}" ;;
  render) render "${2:?customer}" ;;
  test) python3 "$KIT/tests/leak_test.py" && python3 "$KIT/tests/consistency_test.py" && python3 "$KIT/tests/snapshot.py" check \
          && python3 "$KIT/tests/scaffold_test.py" ;;
  snapshot) python3 "$KIT/tests/snapshot.py" write "${2:?customer}" ;;
  compare-delivered) "$KIT/tests/compare_delivered.sh" "${@:2}" ;;
  *) [ -f "$KIT/customers/$1/profile.env" ] || { echo "unknown customer or command: $1 (try ./kit.sh --help)"; exit 1; }
     c=$1; shift; render "$c" >/dev/null; exec "$KIT/build/$c/demo.sh" "$@" ;;
esac
