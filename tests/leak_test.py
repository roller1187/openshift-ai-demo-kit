#!/usr/bin/env python3
"""Render the fake 'acme' customer and fail if any per-customer file still names the Senate.

Shared-platform names (platform.env values, e.g. the senate-demo models namespace) are allowed: every
pack on the cluster uses the same platform. Everything rendered from engine/ must be customer-neutral.
"""
import os, re, shutil, subprocess, sys, tempfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT)
import render  # noqa: E402

plat = render.load_env(os.path.join(KIT, "platform.env"))
pack = os.path.join(KIT, "customers", "acme")
assert not os.path.exists(pack), "customers/acme exists; the test uses that name for its fixture"
out = tempfile.mkdtemp()
try:
    os.makedirs(pack)
    shutil.copy(os.path.join(KIT, "tests", "fixtures", "acme", "profile.env"), pack)
    acme = {**plat, **render.load_env(os.path.join(pack, "profile.env"))}
    render.render("acme", out)
    bad = []
    for root, _, files in os.walk(os.path.join(KIT, "engine")):
        for f in files:
            rel = render.fill(os.path.relpath(os.path.join(root, f), os.path.join(KIT, "engine")), acme, f)
            text = open(os.path.join(out, rel), encoding="utf-8").read()
            for v in sorted(plat.values(), key=len, reverse=True):
                text = text.replace(v, "")
            for n, line in enumerate(text.splitlines(), 1):
                if re.search("senate", line, re.I):
                    bad.append(f"{rel}:{n}: {line.strip()[:140]}")
    print("\n".join(bad) if bad else "PASS: acme's customer files carry no Senate names")
    sys.exit(1 if bad else 0)
finally:
    shutil.rmtree(pack, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
