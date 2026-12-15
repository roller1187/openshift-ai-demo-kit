#!/usr/bin/env python3
"""Render a fake customer ('acme') on a fake platform ('zzplatform') and fail if ANY rendered file names the Senate
(or its personas, tiers and prompts: staffer, aicoe, committee, cloture...).

Every Senate-specific value comes from customers/senate/ or platform.env. With both swapped for dummies, a
"senate" left anywhere in platform/ or engine/ output is hard-coded and would leak into other customers' demos.
(The real platform is also named senate-demo, so the test must replace it too, or a hard-coded senate-demo-dev
would look like a platform name.)
"""
import contextlib, io, os, re, shutil, sys, tempfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT)
import render  # noqa: E402

FAKE_PLATFORM = {"PLATFORM": "zzplatform", "PLATFORM_DB_USER": "zzplatform_db", "MODELS_NS": "zzplatform-models",
                 "MODELS_DISPLAY": "Zz Models", "LOGIN_PROVIDER": "zzplatform-users"}
# Senate story words that must never be hard-coded in platform/ or engine/ (personas, tiers, prompts)
SENATE = re.compile(r"senate|committee|staffer|aicoe|ai-coe|cloture|bill becomes law", re.I)
missing = set(render.load_env(os.path.join(KIT, "platform.env"))) - set(FAKE_PLATFORM)
assert not missing, f"leak test needs fake values for new platform.env keys: {missing}"
pack = os.path.join(KIT, "customers", "acme")
assert not os.path.exists(pack), "customers/acme exists; the test uses that name for its fixture"
out = tempfile.mkdtemp()
try:
    os.makedirs(pack)
    shutil.copy(os.path.join(KIT, "tests", "fixtures", "acme", "profile.env"), pack)
    with contextlib.redirect_stdout(io.StringIO()):
        render.render("acme", out, overrides=FAKE_PLATFORM)
    bad = []
    for root, _, files in os.walk(out):
        for f in files:
            p = os.path.join(root, f); rel = os.path.relpath(p, out)
            if SENATE.search(rel):
                bad.append(f"{rel}: file name")
            for n, line in enumerate(open(p, encoding="utf-8", errors="ignore").read().splitlines(), 1):
                if SENATE.search(line):
                    bad.append(f"{rel}:{n}: {line.strip()[:140]}")
    print("\n".join(bad) if bad else "PASS: no Senate names anywhere in platform/ or engine/ output")
    sys.exit(1 if bad else 0)
finally:
    shutil.rmtree(pack, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
