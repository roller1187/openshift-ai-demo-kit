#!/usr/bin/env python3
"""Assemble the shared MaaS landing site from every pack: ./kit.sh landing [out-dir]

build/_landing/
  Containerfile, nginx-mjs.conf, package.json, prerender.mjs   platform/02-maas/landing/ (platform tokens filled)
  site/index.html                                              platform/02-maas/landing/root/index.html
  site/<id>/index.html, site/<id>/labs.html                    customers/<id>/files/02-maas/landing/
Then: oc start-build maas-landing -n <PLATFORM> --from-dir=build/_landing --follow
"""
import os, shutil, sys
from render import KIT, load_env, fill

RESERVED = {"_landing", "maas-api", "v1", "index.html"}


def main():
    out = os.path.abspath(sys.argv[1] if len(sys.argv) > 1 else os.path.join(KIT, "build", "_landing"))
    vals = load_env(os.path.join(KIT, "platform.env"))
    src = os.path.join(KIT, "platform", "02-maas", "landing")
    if os.path.exists(out):
        shutil.rmtree(out)
    os.makedirs(os.path.join(out, "site"))
    for f in os.listdir(src):
        if os.path.isfile(os.path.join(src, f)):
            open(os.path.join(out, f), "w").write(fill(open(os.path.join(src, f)).read(), vals, f))
    open(os.path.join(out, "site", "index.html"), "w").write(fill(open(os.path.join(src, "root", "index.html")).read(), vals, "root/index.html"))
    packs = []
    for cid in sorted(os.listdir(os.path.join(KIT, "customers"))):
        pages = os.path.join(KIT, "customers", cid, "files", "02-maas", "landing")
        if not os.path.isfile(os.path.join(KIT, "customers", cid, "profile.env")):
            continue
        if cid in RESERVED or cid.endswith("-models"):
            sys.exit(f"pack id {cid!r} collides with a gateway path")
        missing = [p for p in ("index.html", "labs.html") if not os.path.isfile(os.path.join(pages, p))]
        if missing:
            sys.exit(f"customers/{cid}: missing 02-maas/landing/{', '.join(missing)}")
        os.makedirs(os.path.join(out, "site", cid))
        for p in ("index.html", "labs.html"):
            shutil.copy2(os.path.join(pages, p), os.path.join(out, "site", cid, p))
        packs.append(cid)
    # world-readable regardless of the caller's umask: the image build runs as an unprivileged user
    for root, dirs, files in os.walk(out):
        for d in dirs: os.chmod(os.path.join(root, d), 0o755)
        for f in files: os.chmod(os.path.join(root, f), 0o644)
    os.chmod(out, 0o755)
    print(f"landing site -> {os.path.relpath(out, os.getcwd())}: / + " + ", ".join(f"/{c}/ /{c}/labs" for c in packs))
    print(f"build: oc start-build maas-landing -n {vals['PLATFORM']} --from-dir={os.path.relpath(out, os.getcwd())} --follow")


if __name__ == "__main__":
    main()
