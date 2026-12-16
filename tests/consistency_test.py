#!/usr/bin/env python3
"""Every real pack agrees with the platform and its own profile:

- personas: no pack file names a "<id>-<role>" persona for a scaffold-default role (staffer, developer, aicoe) the
  profile doesn't use: after changing roles, guides and notebooks would point at a login that doesn't exist
- models: every "/<ns>-models/" or "-n <ns>-models" a pack file names is the platform's MODELS_NS (or Qwen3's demo-models)
- landing: pack pages live at /<id>/ and /<id>/labs; the old singleton /labs.html is gone
- priority: PRIORITY is one digit and no two packs share it (MaaS refuses subscriptions with a shared priority)
- the shared landing site assembles (./kit.sh landing)
"""
import contextlib, io, os, re, sys, tempfile, shutil

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT)
import render, landing  # noqa: E402

plat = render.load_env(os.path.join(KIT, "platform.env"))
OK_MODELS = {plat["MODELS_NS"], "demo-models"}
errors = []
slots = {}
for cid in sorted(os.listdir(os.path.join(KIT, "customers"))):
    prof_path = os.path.join(KIT, "customers", cid, "profile.env")
    if not os.path.isfile(prof_path):
        continue
    prof = render.load_env(prof_path)
    pr = prof.get("PRIORITY", "")
    if not re.fullmatch(r"\d", pr):
        errors.append(f"{cid}: PRIORITY must be one digit, got {pr!r}")
    elif pr in slots:
        errors.append(f"{cid}: PRIORITY={pr} is already used by {slots[pr]}")
    else:
        slots[pr] = cid
    roles = {prof[k] for k in ("BASIC_ROLE", "STANDARD_ROLE", "PREMIUM_ROLE")}
    stale = {"staffer", "developer", "aicoe"} - roles
    files = os.path.join(KIT, "customers", cid, "files")
    for root, _, fs in os.walk(files):
        for f in fs:
            if f.endswith((".pdf", ".png")):
                continue
            rel = os.path.relpath(os.path.join(root, f), files)
            text = open(os.path.join(root, f), encoding="utf-8", errors="ignore").read()
            for m in set(re.findall(rf"(?<![\w.-]){cid}-([a-z]+)(?![\w-])", text)) & stale:
                errors.append(f"{cid}: {rel} names persona {cid}-{m}; profile roles are {sorted(roles)}")
            for ns in set(re.findall(r"(?:/|-n |namespace: |deployments/)([a-z][a-z0-9-]*-models)\b", text)):
                if ns not in OK_MODELS:
                    errors.append(f"{cid}: {rel} names models namespace {ns}; platform MODELS_NS is {plat['MODELS_NS']}")
            if re.search(r"(?<!landing)/labs\.html", text):   # the file 02-maas/landing/labs.html is fine; a URL isn't
                errors.append(f"{cid}: {rel} links /labs.html; the lab guide is at /{cid}/labs")
out = tempfile.mkdtemp()
try:
    with contextlib.redirect_stdout(io.StringIO()):
        sys.argv = ["landing.py", out]
        landing.main()
except SystemExit as e:
    errors.append(f"landing site doesn't assemble: {e}")
finally:
    shutil.rmtree(out, ignore_errors=True)
print("\n".join(f"FAIL: {e}" for e in errors) if errors else "PASS: packs agree with their profiles and the platform")
sys.exit(1 if errors else 0)
