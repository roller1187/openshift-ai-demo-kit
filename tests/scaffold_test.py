#!/usr/bin/env python3
"""Scaffold a throwaway pack (./kit.sh new), render it, and check the engine and pack agree on names:
the files demo.sh and the manifests reference exist under the new names, and the MCP catalog key, the
MCP service and the notebook's env var all use the new id. Removes the pack afterwards.
"""
import json, os, re, shutil, subprocess, sys, tempfile

KIT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, KIT)
import render  # noqa: E402

CID = "zzscaffold"
pack, out = os.path.join(KIT, "customers", CID), tempfile.mkdtemp()
assert not os.path.exists(pack), f"customers/{CID} exists"
errors = []
try:
    subprocess.run([sys.executable, os.path.join(KIT, "scaffold.py"), CID, "Scaffold Test", "--roles", "reader,maker,boss"],
                   check=True, stdout=subprocess.DEVNULL)
    import contextlib, io
    with contextlib.redirect_stdout(io.StringIO()):
        render.render(CID, out)
    need = ["03-agents/30-mcp-dashboard-registry.yaml", f"03-agents/20-mcp-{CID}-data.yaml", f"03-agents/mcp-{CID}-data/server.py",
            f"04-dev/{CID}-agent-lab.ipynb", "04-dev/openshell-sandbox-lab.ipynb", f"06-sandbox/{CID}-agent-policy.yaml",
            "06-sandbox/agent/agent.py", "02-maas/landing/index.html", "02-maas/rate-card.tsv", "presenter/flow.py", "demo.sh"]
    errors += [f"missing {p}" for p in need if not os.path.exists(os.path.join(out, p))]
    reg = open(os.path.join(out, "03-agents/30-mcp-dashboard-registry.yaml")).read()
    if f"  {CID}-data: |" not in reg or f"mcp-{CID}-data.{CID}-demo-agents.svc" not in reg:
        errors.append("MCP catalog entry doesn't use the new id (demo.sh preflight looks for <id>-data)")
    wb = open(os.path.join(out, "04-dev/10-workbench.yaml")).read()
    nb = json.dumps(json.load(open(os.path.join(out, f"04-dev/{CID}-agent-lab.ipynb"))))
    env = f"{CID.upper()}_MCP_URL"
    if env not in wb or env not in nb:
        errors.append(f"workbench and notebook disagree on {env}")
    for p in need:
        f = os.path.join(out, p)
        if os.path.exists(f) and re.search(r"senate-demo-(dev|agents|staff)|senate-(staffer|developer|aicoe|agent-lab|llama-stack)\b|/senate/", open(f, errors="ignore").read()):
            errors.append(f"{p} still names Senate resources")
    # custom roles reach the engine (logins, groups) and the pack's own guides; landing paths use the new id
    demo = open(os.path.join(out, "demo.sh")).read()
    if f"{CID}-reader {CID}-maker {CID}-boss" not in demo or f"{CID}-demo-readers" not in demo:
        errors.append("demo.sh doesn't use the --roles personas/groups")
    flow = open(os.path.join(out, "presenter/flow.py")).read()
    if f"{CID}-reader" not in flow or re.search(rf"{CID}-(staffer|developer|aicoe)\b", flow):
        errors.append("flow.py personas weren't renamed to the --roles names")
    if f'SITE = MAAS + "/{CID}"' not in flow or f'href="/{CID}/labs"' not in open(os.path.join(out, "02-maas/landing/index.html")).read():
        errors.append("landing paths weren't renamed to /<id>/")
    if not os.path.exists(os.path.join(pack, "TODO.md")):
        errors.append("no TODO.md")
    print("\n".join(f"FAIL: {e}" for e in errors) if errors else "PASS: scaffolded pack renders with consistent names")
finally:
    shutil.rmtree(pack, ignore_errors=True)
    shutil.rmtree(out, ignore_errors=True)
sys.exit(1 if errors else 0)
