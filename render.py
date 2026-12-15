#!/usr/bin/env python3
"""Render a customer demo: platform/ + engine/ (templates) + customers/<id>/files/ (verbatim) -> build/<id>/.

Templates use @@NAME@@ tokens, in file contents and paths. Values come from platform.env (shared cluster
layer) and customers/<id>/profile.env. Pack files are copied as-is and may override a template at the
same path. Usage: render.py <customer-id> [out-dir]
"""
import os, re, shutil, sys

KIT = os.path.dirname(os.path.abspath(__file__))
TOKEN = re.compile(r"@@([A-Z_]+)@@")


def load_env(path):
    vals = {}
    for line in open(path, encoding="utf-8"):
        line = line.rstrip("\n")
        if line.strip() and not line.lstrip().startswith("#"):
            k, _, v = line.partition("=")
            vals[k.strip()] = v
    return vals


def fill(text, vals, where):
    def sub(m):
        if m.group(1) not in vals:
            sys.exit(f"{where}: no value for @@{m.group(1)}@@")
        return vals[m.group(1)]
    return TOKEN.sub(sub, text)


def render(cid, out, overrides=None):
    pack = os.path.join(KIT, "customers", cid)
    if not os.path.isfile(os.path.join(pack, "profile.env")):
        sys.exit(f"no customer pack: customers/{cid}/profile.env")
    vals = {**load_env(os.path.join(KIT, "platform.env")), **load_env(os.path.join(pack, "profile.env")), **(overrides or {})}
    if os.path.exists(out):
        shutil.rmtree(out)
    written = {}
    for src_root, templated in (("platform", True), ("engine", True), (os.path.join("customers", cid, "files"), False)):
        base = os.path.join(KIT, src_root)
        for root, _, files in os.walk(base):
            for f in files:
                src = os.path.join(root, f)
                rel = fill(os.path.relpath(src, base), vals, src) if templated else os.path.relpath(src, base)
                if rel in written and templated:
                    sys.exit(f"{rel}: produced by both {written[rel]} and {src_root}")
                dst = os.path.join(out, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                if templated and not f.endswith((".pdf", ".png")):
                    open(dst, "w", encoding="utf-8").write(fill(open(src, encoding="utf-8").read(), vals, src))
                    shutil.copymode(src, dst)
                else:
                    shutil.copy2(src, dst)
                written[rel] = src_root
    print(f"rendered customers/{cid} -> {os.path.relpath(out, os.getcwd())} ({len(written)} files)")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    cid = sys.argv[1]
    render(cid, os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else os.path.join(KIT, "build", cid)))
