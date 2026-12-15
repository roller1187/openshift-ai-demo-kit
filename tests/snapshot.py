#!/usr/bin/env python3
"""Snapshot of a rendered customer pack: sha256 + exec bit of every file.

  snapshot.py write <id>   record the current render as tests/snapshots/<id>.sha256 (an intended change)
  snapshot.py check        re-render every pack that has a snapshot; fail on any difference

A failing check means a change to platform/, engine/ or the pack altered that customer's demo. If the change
is intended, run `./kit.sh snapshot <id>` and commit the updated snapshot with it.
"""
import hashlib, os, shutil, sys, tempfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SNAPS = os.path.join(KIT, "tests", "snapshots")
sys.path.insert(0, KIT)
import render  # noqa: E402


def manifest(cid):
    out = tempfile.mkdtemp()
    try:
        import contextlib, io
        with contextlib.redirect_stdout(io.StringIO()):
            render.render(cid, out)
        rows = {}
        for root, _, files in os.walk(out):
            for f in files:
                p = os.path.join(root, f)
                rows[os.path.relpath(p, out)] = (hashlib.sha256(open(p, "rb").read()).hexdigest(), "x" if os.access(p, os.X_OK) else "-")
        return rows
    finally:
        shutil.rmtree(out, ignore_errors=True)


def read(cid):
    rows = {}
    for line in open(os.path.join(SNAPS, f"{cid}.sha256")):
        h, x, p = line.rstrip("\n").split(" ", 2)
        rows[p] = (h, x)
    return rows


def write(cid):
    os.makedirs(SNAPS, exist_ok=True)
    rows = manifest(cid)
    with open(os.path.join(SNAPS, f"{cid}.sha256"), "w") as f:
        f.writelines(f"{h} {x} {p}\n" for p, (h, x) in sorted(rows.items()))
    print(f"snapshot written: tests/snapshots/{cid}.sha256 ({len(rows)} files)")


def check():
    fail = False
    cids = sorted(f[:-7] for f in os.listdir(SNAPS) if f.endswith(".sha256")) if os.path.isdir(SNAPS) else []
    if not cids:
        sys.exit("no snapshots in tests/snapshots (./kit.sh snapshot <id>)")
    for cid in cids:
        old, new = read(cid), manifest(cid)
        diffs = [f"  changed  {p}" for p in sorted(old.keys() & new.keys()) if old[p] != new[p]]
        diffs += [f"  added    {p}" for p in sorted(new.keys() - old.keys())]
        diffs += [f"  removed  {p}" for p in sorted(old.keys() - new.keys())]
        if diffs:
            fail = True
            print(f"FAIL: {cid} render differs from its snapshot (intended? ./kit.sh snapshot {cid}):\n" + "\n".join(diffs))
        else:
            print(f"PASS: {cid} render matches its snapshot ({len(new)} files)")
    sys.exit(1 if fail else 0)


if __name__ == "__main__":
    if sys.argv[1:2] == ["write"] and len(sys.argv) == 3:
        write(sys.argv[2])
    elif sys.argv[1:] == ["check"]:
        check()
    else:
        sys.exit(__doc__)
