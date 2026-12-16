# ORNL pack: what's left to write

Scaffolded from the Senate pack. Names are already `ornl-demo-*`, `ornl-researcher`/`ornl-engineer`/`ornl-facility`, `mcp-ornl-data`, `ORNL_MCP_URL`, `/ornl/` and `/ornl/labs`.
Use **public data only**. Remaining Senate mentions per file (prose, sources, prompts) are listed below.

- [ ] `profile.env`: ORG, SANDBOX_QUESTION, tier names, cost centers, BURST_PROMPT

## MCP server: tools over the customer's PUBLIC data
- [ ] `03-agents/mcp-ornl-data/server.py` (15 Senate mentions)
- [ ] `03-agents/20-mcp-ornl-data.yaml`
- [ ] `03-agents/30-mcp-dashboard-registry.yaml` (2 Senate mentions)

## Agent notebook: RAG document, agent questions, tool names
- [ ] `04-dev/build_notebook.py` (11 Senate mentions)
- [ ] `04-dev/ornl-agent-lab.ipynb` (11 Senate mentions)

## OpenShell lab and sandbox agent: allowed egress hosts, questions
- [ ] `04-dev/build_openshell_lab.py` (9 Senate mentions)
- [ ] `04-dev/openshell-sandbox-lab.ipynb` (9 Senate mentions)
- [ ] `06-sandbox/agent/agent.py` (3 Senate mentions)
- [ ] `06-sandbox/ornl-agent-policy.yaml` (3 Senate mentions)
- [ ] `06-sandbox/README.md` (4 Senate mentions)

## Landing page and rate card
- [ ] `02-maas/landing/index.html` (5 Senate mentions)
- [ ] `02-maas/rate-card.tsv`

## Talk track and guides (flow.py regenerates labs.html and the speaker notes)
- [ ] `presenter/flow.py` (31 Senate mentions)
- [ ] `DEMO-SCRIPT.md` (32 Senate mentions)
- [ ] `README.md` (5 Senate mentions)

## Other files still mentioning the Senate
- [ ] `02-maas/landing/labs.html` (15)
- [ ] `presenter/speaker-notes.html` (17)

## Then
- [ ] `cd customers/ornl/files && python3 presenter/flow.py` to regenerate the lab guide and speaker notes
- [ ] `./kit.sh render ornl` and `grep -rni senate build/ornl`; anything left outside shared-platform names is yours to rewrite
- [ ] `customers/ornl/.credentials` (gitignored) with the three persona passwords
- [ ] `./kit.sh snapshot ornl` once the pack is final, so `./kit.sh test` guards it
- [ ] Dry run on the cluster
