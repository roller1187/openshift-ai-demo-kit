#!/usr/bin/env python3
"""Scaffold a new customer pack from the Senate pack: ./kit.sh new <id> "<Display name>"

Creates customers/<id>/ with:
  profile.env   values for the engine templates (edit ORG and SANDBOX_QUESTION)
  files/        a copy of the Senate story files with the *names* already renamed (paths, namespaces,
                personas, MCP server, env vars), so the pack renders and deploys consistently
  TODO.md       what is still Senate-specific: the prose, data sources, prompts and documents to rewrite
Nothing is deployed and nothing outside customers/<id>/ changes.
"""
import os, re, shutil, sys

KIT = os.path.dirname(os.path.abspath(__file__))
SRC_ID = "senate"
TEXT = (".py", ".md", ".yaml", ".yml", ".json", ".ipynb", ".html", ".tsv", ".txt", ".sh", ".toml", ".cfg", "Containerfile")

# Story files, grouped for the checklist (pack-relative path prefixes, after renaming)
CHECKLIST = [
    ("MCP server: tools over the customer's PUBLIC data", ["03-agents/mcp-{id}-data/", "03-agents/20-mcp-{id}-data.yaml", "03-agents/30-mcp-dashboard-registry.yaml"]),
    ("Agent notebook: RAG document, agent questions, tool names", ["04-dev/build_notebook.py", "04-dev/{id}-agent-lab.ipynb"]),
    ("OpenShell lab and sandbox agent: allowed egress hosts, questions", ["04-dev/build_openshell_lab.py", "04-dev/openshell-sandbox-lab.ipynb",
                                                                          "06-sandbox/agent/agent.py", "06-sandbox/{id}-agent-policy.yaml", "06-sandbox/README.md"]),
    ("Landing page and rate card", ["02-maas/landing/index.html", "02-maas/rate-card.tsv"]),
    ("Talk track and guides (flow.py regenerates labs.html and the speaker notes)", ["presenter/flow.py", "DEMO-SCRIPT.md", "README.md"]),
]


def rename_names(text, cid, idu, prefix):
    """Rename identifiers only. Prose ("Senate", senate.gov, senate_public_sources) is left for the human."""
    text = text.replace(f"{SRC_ID}-demo", prefix)
    text = re.sub(rf"(?<![\w.]){SRC_ID}-(?=[a-z])", f"{cid}-", text)   # senate-staffer, mcp-senate-data, senate-agent-lab
    return text.replace(f"{SRC_ID.upper()}_", f"{idu}_")                  # SENATE_MCP_URL


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    cid, display = sys.argv[1], sys.argv[2]
    if not re.fullmatch(r"[a-z][a-z0-9]{1,14}", cid):
        sys.exit("id must be 2-15 lowercase letters/digits, starting with a letter (it becomes part of namespace names)")
    dst = os.path.join(KIT, "customers", cid)
    if os.path.exists(dst):
        sys.exit(f"customers/{cid} already exists")
    idu, prefix = cid.upper(), f"{cid}-demo"
    src = os.path.join(KIT, "customers", SRC_ID, "files")
    left = {}
    for root, _, files in os.walk(src):
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), src)
            new_rel = re.sub(rf"(?<![\w.]){SRC_ID}-", f"{cid}-", rel.replace(f"{SRC_ID}-demo", prefix))
            out = os.path.join(dst, "files", new_rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            if f.endswith(TEXT):
                t = rename_names(open(os.path.join(root, f), encoding="utf-8").read(), cid, idu, prefix)
                open(out, "w", encoding="utf-8").write(t)
                shutil.copymode(os.path.join(root, f), out)
                n = len(re.findall(SRC_ID, t, re.I))
                if n:
                    left[new_rel] = n
            else:
                shutil.copy2(os.path.join(root, f), out)
    open(os.path.join(dst, "profile.env"), "w").write(f"""# Customer pack: {display}. Values substituted into engine/ templates (@@NAME@@).
ID={cid}
IDU={idu}
PREFIX={prefix}
# Short name for dashboard project titles ("<DISPLAY> Demo - Developer Workspace"); prefer e.g. ORNL over a long name
DISPLAY={display}
# MaaS organizationId (shows in chargeback). TODO: pick one.
ORG={prefix}
# Default question for `demo.sh sandbox`. TODO: one allowed site of theirs + google.com (blocked).
SANDBOX_QUESTION=Fetch https://www.example.gov and https://www.google.com and tell me in two sentences what you could read from each.
""")
    lines = [f"# {display} pack: what's left to write\n",
             f"Scaffolded from the Senate pack. Names are already `{prefix}-*`, `{cid}-staffer`, `mcp-{cid}-data`, `{idu}_MCP_URL`.",
             "Use **public data only**. Remaining Senate mentions per file (prose, sources, prompts) are listed below.\n",
             "- [ ] `profile.env`: ORG and SANDBOX_QUESTION"]
    for title, paths in CHECKLIST:
        lines.append(f"\n## {title}")
        for p in (p.format(id=cid) for p in paths):
            hits = sorted((r, n) for r, n in left.items() if r == p or r.startswith(p))
            for r, n in hits or [(p, 0)]:
                lines.append(f"- [ ] `{r}`" + (f" ({n} Senate mentions)" if n else ""))
    other = sorted(r for r in left if not any(r == p.format(id=cid) or r.startswith(p.format(id=cid)) for _, ps in CHECKLIST for p in ps))
    if other:
        lines.append("\n## Other files still mentioning the Senate")
        lines += [f"- [ ] `{r}` ({left[r]})" for r in other]
    lines += ["\n## Then",
              f"- [ ] `cd customers/{cid}/files && python3 presenter/flow.py` to regenerate the lab guide and speaker notes",
              f"- [ ] `./kit.sh render {cid}` and `grep -rni senate build/{cid}`; anything left outside shared-platform names is yours to rewrite",
              f"- [ ] `customers/{cid}/.credentials` (gitignored) with the three persona passwords",
              f"- [ ] `./kit.sh snapshot {cid}` once the pack is final, so `./kit.sh test` guards it",
              "- [ ] Dry run on the cluster"]
    open(os.path.join(dst, "TODO.md"), "w").write("\n".join(lines) + "\n")
    print(f"created customers/{cid}/ ({sum(1 for _ in os.walk(dst))} dirs); next: customers/{cid}/TODO.md")


if __name__ == "__main__":
    main()
