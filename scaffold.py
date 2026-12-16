#!/usr/bin/env python3
"""Scaffold a new customer pack from the Senate pack:
  ./kit.sh new <id> "<Display name>" [--roles basic,standard,premium]

--roles names the three tier personas (<id>-<role>); default staffer,developer,aicoe like the Senate.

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


SRC_ROLES = ("staffer", "developer", "aicoe")   # Senate personas, basic/standard/premium
SRC_GROUPS = ("staff", "developers", "aicoe")


def rename_names(text, cid, idu, prefix, roles=SRC_ROLES, groups=SRC_GROUPS):
    """Rename identifiers only. Prose ("Senate", senate.gov, senate_public_sources) is left for the human."""
    for old, new in zip(SRC_GROUPS, groups):   # groups/subscriptions first: senate-demo-staff before senate-staffer
        text = re.sub(rf"{SRC_ID}-demo-{old}(?![\w-])", f"{prefix}-{new}", text)
    for old, new in zip(SRC_ROLES, roles):
        text = re.sub(rf"(?<![\w.]){SRC_ID}-{old}(?![\w-])", f"{cid}-{new}", text)
    text = re.sub(rf"/{SRC_ID}(?![\w-])", f"/{cid}", text)              # landing site paths: /senate/, /senate/labs
    text = text.replace(f"{SRC_ID}-demo", prefix)
    text = re.sub(rf"(?<![\w.]){SRC_ID}-(?=[a-z])", f"{cid}-", text)   # senate-staffer, mcp-senate-data, senate-agent-lab
    return text.replace(f"{SRC_ID.upper()}_", f"{idu}_")                  # SENATE_MCP_URL


def main():
    args = sys.argv[1:]
    roles = SRC_ROLES
    if "--roles" in args:
        i = args.index("--roles"); roles = tuple(args[i + 1].split(",")) if i + 1 < len(args) else (); del args[i:i + 2]
        if len(roles) != 3 or not all(re.fullmatch(r"[a-z][a-z0-9]{1,14}", r) for r in roles) or len(set(roles)) != 3:
            sys.exit("--roles needs three different lowercase names: basic,standard,premium (e.g. researcher,engineer,facility)")
    if len(args) != 2:
        sys.exit(__doc__)
    cid, display = args
    groups = SRC_GROUPS if roles == SRC_ROLES else (roles[0] + "s", roles[1] + "s", roles[2])
    if not re.fullmatch(r"[a-z][a-z0-9]{1,14}", cid):
        sys.exit("id must be 2-15 lowercase letters/digits, starting with a letter (it becomes part of namespace names)")
    dst = os.path.join(KIT, "customers", cid)
    if os.path.exists(dst):
        sys.exit(f"customers/{cid} already exists")
    idu, prefix = cid.upper(), f"{cid}-demo"
    used = set()
    for c in os.listdir(os.path.join(KIT, "customers")):
        pe = os.path.join(KIT, "customers", c, "profile.env")
        if os.path.exists(pe):
            used |= set(re.findall(r"(?m)^PRIORITY=(\d)$", open(pe).read()))
    free = [d for d in "0123456789" if d not in used]
    if not free:
        sys.exit("all ten MaaS priority slots (PRIORITY=0..9) are taken by existing packs")
    priority = free[0]
    src = os.path.join(KIT, "customers", SRC_ID, "files")
    left = {}
    for root, _, files in os.walk(src):
        for f in files:
            rel = os.path.relpath(os.path.join(root, f), src)
            new_rel = re.sub(rf"(?<![\w.]){SRC_ID}-", f"{cid}-", rel.replace(f"{SRC_ID}-demo", prefix))
            out = os.path.join(dst, "files", new_rel)
            os.makedirs(os.path.dirname(out), exist_ok=True)
            if f.endswith(TEXT):
                t = rename_names(open(os.path.join(root, f), encoding="utf-8").read(), cid, idu, prefix, roles, groups)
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
# MaaS subscription priority slot (one digit, unique per pack on the cluster): tiers get 1<d>, 2<d>, 3<d>.
PRIORITY={priority}
# Personas, one per tier. Login name <ID>-<ROLE>; OpenShift group and MaaS subscription <PREFIX>-<GROUP>.
# TIER = subscription display name; COST_CENTER = chargeback label; WHO = who the persona stands for. TODO: the story.
BASIC_ROLE={roles[0]}
BASIC_GROUP={groups[0]}
BASIC_TIER={display} {roles[0].title()}s (Basic)
BASIC_COST_CENTER={cid}-{groups[0]}
BASIC_WHO={display} {roles[0]}s
BASIC_WORKSPACE={roles[0].title()} Workspace
STANDARD_ROLE={roles[1]}
STANDARD_GROUP={groups[1]}
STANDARD_TIER={display} {roles[1].title()}s (Standard)
STANDARD_COST_CENTER={cid}-{groups[1]}
STANDARD_WHO={display} {roles[1]}
PREMIUM_ROLE={roles[2]}
PREMIUM_GROUP={groups[2]}
PREMIUM_TIER={display} {roles[2].title()} (Premium)
PREMIUM_COST_CENTER={cid}-{groups[2]}
PREMIUM_WHO={display} {roles[2]}
# Prompt `demo.sh burst` repeats to exhaust a tier budget (needs a long answer). TODO: something on-theme.
BURST_PROMPT=Write a 250-word overview of how a shared GPU platform serves many teams.
""")
    lines = [f"# {display} pack: what's left to write\n",
             f"Scaffolded from the Senate pack. Names are already `{prefix}-*`, `{cid}-{roles[0]}`/`{cid}-{roles[1]}`/`{cid}-{roles[2]}`, `mcp-{cid}-data`, `{idu}_MCP_URL`, `/{cid}/` and `/{cid}/labs`.",
             "Use **public data only**. Remaining Senate mentions per file (prose, sources, prompts) are listed below.\n",
             "- [ ] `profile.env`: ORG, SANDBOX_QUESTION, tier names, cost centers, BURST_PROMPT"]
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
