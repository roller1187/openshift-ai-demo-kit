# ORNL Demo: OpenShift AI Models-as-a-Service, Token Management & Agentic AI

**One platform, many missions.** A demo for Oak Ridge National Laboratory on **Red Hat OpenShift AI 3.4**: several
nuclear-focused research programs (neutron science at HFIR, nuclear fuels and materials, isotope production) share one
platform and its scarce GPUs, each program pays its own way, and agents may only reach approved destinations. It shows:

1. **Models-as-a-Service (MaaS):** models served once on shared GPUs and published through one gateway, with a catalog and personal API keys for every program.
2. **Token management:** per-tier model access (401/403) and tokens-per-minute budgets (429) enforced at the gateway by Red Hat Connectivity Link (Authorino + Limitador): fair share on scarce GPUs, and chargeback per program cost center.
3. **Agentic AI for developers:** an isotope research assistant built on Llama Stack, an MCP tool server with live public data (IAEA LiveChart of Nuclides, OSTI.gov), RAG over a public ORNL paper on californium-252 production at HFIR, and an OpenShell sandbox that limits the agent's egress to approved sites.

All data is public and unclassified.

**Presenting?** Read [`DEMO-SCRIPT.md`](DEMO-SCRIPT.md) and run `./demo.sh reset` (it ends with a preflight).

## Architecture

```
 Researchers / Engineers / Apps ──(personal API key)──►  maas-default-gateway (Gateway API, openshift-ingress)
                                                         │  Authorino: key → user → group → allowed models     (401/403)
                                                         │  Limitador: tokens/min per subscription per model    (429)
                                                         ▼
                  ┌──────────── KServe LLMInferenceService (vLLM) on GPU nodes ────────────┐
                  │ Granite 3.3 8B │ Granite 4 Tiny │ gpt-oss 20B │ Qwen3 Coder │ Guardian │
                  └─────────────────────────────────────────────────────────────────────────┘
                                                         ▲
 Engineer workbench ──► Llama Stack (agents, RAG, vector store, embeddings) ──► MCP: ornl-data (IAEA nuclear data, OSTI.gov)
 Sandboxed agent (OpenShell) ──► only nds.iaea.org, www.osti.gov (GET, python) + the MaaS gpt-oss endpoint
```

## Repository layout

This pack holds only the ORNL-specific files; `./kit.sh render ornl` merges it with the shared engine and platform
into `build/ornl/`, which has the layout below.

| Path | What |
|---|---|
| `00-cluster/` | Cluster-wide prerequisites: cert-manager, Red Hat Connectivity Link, Kuadrant, `openshift-default` GatewayClass + `maas-default-gateway`, Authorino TLS, and notes on shared-object patches (DataScienceCluster, dashboard flags, controller resources) |
| `01-gpu/` | GPU MachineSets (cloned from the cluster's existing GPU MachineSet) and `zone-hunt.sh`, which rotates instance types × AZs until EC2 grants capacity |
| `02-maas/` | MaaS PostgreSQL, model deployments (`LLMInferenceService` + `MaaSModelRef`), access policies and subscription tiers, and the landing page (Red Hat Design System, assets self-hosted in the image, so no CDN is needed and it works air-gapped) |
| `03-agents/` | Llama Stack (multi-model MaaS config) with its PostgreSQL, and the `mcp-ornl-data` MCP server (IAEA + OSTI.gov tools: source + build) |
| `04-dev/` | Engineer workbench, the `ornl-agent-lab.ipynb` notebook (`build_notebook.py`) and the `openshell-sandbox-lab.ipynb` OpenShell lab (`build_openshell_lab.py`) |
| `02-maas/chargeback.py`, `rate-card.tsv` | `./demo.sh chargeback [window]`: priced bill per cost center / user / model from the gateway's token counters, plus a CSV (optional Act 4) |
| `05-identity/20-staff-project.yaml` | Project `ornl-demo-researchers` for ornl-researcher (Gen AI studio pages are project-scoped) |
| `03-agents/30-mcp-dashboard-registry.yaml` | Registers the ornl-data MCP server in the OpenShift AI MCP catalog (AI asset endpoints, Playground). Cluster-level ConfigMap in `redhat-ods-applications`, shared by all packs: apply with `./demo.sh register-mcp` (server-side, owns only this entry) |
| `presenter/` | `flow.py` generates the lab guide (`02-maas/landing/labs.html`, served at `/ornl/labs`) and `speaker-notes.pdf` |
| `05-identity/` | Persona groups and the htpasswd identity provider patch |
| `06-sandbox/` | OpenShell agent sandbox (Developer Preview): isotope research agent on MaaS, default-deny egress (only IAEA and OSTI.gov; google.com blocked), audit log |
| `bootstrap-secrets.sh` | Generates every Secret (nothing secret is in git) |
| `demo.sh` | Presenter helper: `sandbox`/`sandbox-logs`, `reset` (back to a never-used state, then preflight), `preflight`, `matrix`, `burst`, `ask`, `key`, `gpu-down`/`gpu-up` |

## Personas and tiers

| Persona (login provider `demo-users`) | Stands for | Group | Tier | Cost center | Models (tokens/min) |
|---|---|---|---|---|---|
| `ornl-researcher` | materials scientist | `ornl-demo-researchers` | Nuclear Materials Researchers (Basic) | `nuclear-materials` | Granite 3.3 8B (5K) |
| `ornl-engineer` | research software engineer, isotope program | `ornl-demo-engineers` | Isotope Program Engineers (Standard) | `isotope-program` | Granite 8B (50K), Granite 4 Tiny (50K), gpt-oss 20B (250K), Qwen3 Coder (20K) |
| `ornl-facility` | computing facility (AI platform team) | `ornl-demo-facility` | Computing Facility (Premium) | `computing-facility` | all five (500K each) |

Passwords are generated by `bootstrap-secrets.sh` into `05-identity/.credentials` (git-ignored; kept in `customers/ornl/.credentials` in the kit).

## Deploying from scratch

Prerequisites: OpenShift 4.22 on AWS, OpenShift AI 3.4 with `kserve.modelsAsService: Managed`, the NVIDIA GPU Operator + NFD, and cluster-admin.
Run everything from the rendered demo: `./kit.sh render ornl && cd build/ornl`.

Steps 1, 2 and 4 (models only) and the MaaS database in step 3 are the **shared platform**: skip them if another pack
already runs on this cluster. `<PLATFORM>` is the platform namespace from the kit's `platform.env`.

```bash
# 1. platform prerequisites (shared; skip if present)
oc apply -f 00-cluster/10-cert-manager-operator.yaml -f 00-cluster/20-rhcl-operator.yaml
oc apply -f 00-cluster/30-kuadrant.yaml -f 00-cluster/40-maas-gateway.yaml   # after the RHCL CSV succeeds
./00-cluster/60-authorino-tls.sh
#    then apply the shared-object patches listed in 00-cluster/50-dsc-llamastack-patch.md

# 2. GPUs (shared; capacity permitting)
oc apply -f 01-gpu/<the platform's machineset-*.json files>
#    or: ./01-gpu/zone-hunt.sh

# 3. identity, databases, secrets (02-maas/10-maas-postgres.yaml is shared)
oc apply -f 02-maas/10-maas-postgres.yaml -f 03-agents/00-namespaces.yaml -f 03-agents/05-llama-stack-postgres.yaml -f 05-identity/groups.yaml
oc apply -f 05-identity/20-staff-project.yaml   # the researcher's project
./bootstrap-secrets.sh                      # ornl persona logins (added to demo-users) + DB secrets (re-run after MaaS is healthy for the Llama Stack key)
#    the demo-users identity provider is shared: see 05-identity/oauth-idp-patch.md if the cluster doesn't have it yet

# 4. models (shared) + this pack's MaaS policies and landing pages
oc apply -f 02-maas/40-ai-demo-models.yaml
./02-maas/20-qwen3-attach.sh && oc apply -f 02-maas/30-maas-qwen3.yaml   # only if reusing the existing Qwen3 deployment
oc apply -f 02-maas/50-maas-tiers.yaml
oc apply -f 02-maas/65-landing-route.yaml     # /ornl/ and /ornl/labs on the shared landing site
(cd <kit> && ./kit.sh landing) && oc start-build maas-landing -n <PLATFORM> --from-dir=<kit>/build/_landing --follow

# 5. agents + developer workspace
oc create configmap ornl-llama-stack-config -n ornl-demo-agents --from-file=config.yaml=03-agents/llama-stack-config.yaml
oc apply -f 03-agents/10-llama-stack.yaml -f 03-agents/20-mcp-ornl-data.yaml
oc start-build mcp-ornl-data -n ornl-demo-agents --from-dir=03-agents/mcp-ornl-data --follow
./demo.sh register-mcp                      # ornl-data in the dashboard's MCP catalog (server-side apply, this entry only)
oc apply -f 04-dev/10-workbench.yaml
(cd 04-dev && python3 build_notebook.py) && oc cp 04-dev/ornl-agent-lab.ipynb ornl-demo-dev/ornl-agent-lab-0:/opt/app-root/src/ -c ornl-agent-lab

./demo.sh playgrounds                       # the researcher's and engineer's Gen AI studio playgrounds
./demo.sh preflight
```

Optional: the OpenShell sandbox (Act 3e), see [`06-sandbox/README.md`](06-sandbox/README.md).

## Lessons learned on this cluster (a large shared cluster, platform shared by several packs)

- `kuadrant-operator` (300Mi) and `maas-controller` (512Mi/500m) were starved by cluster-wide informers, so their resources were raised (Subscription `config`, Deployment resources).
- MaaS needs a PostgreSQL `maas-db-config` Secret, Authorino listener TLS, and `maas.opendatahub.io/gateway-access=true` on `redhat-ods-applications`.
- After installing RHCL, restart `llmisvc-controller-manager`; it caches "AuthPolicy CRD not available".
- The MaaS Tenant controller doesn't watch Gateways; annotate the Tenant to re-trigger it after creating the gateway.
- Tool calling: use **gpt-oss-20b** (`--tool-call-parser=openai`) for agents. Qwen3-Coder needs `qwen3_coder` (not `hermes`); the Granite models here didn't emit parseable MCP tool calls.
- Agents use roughly 10K input tokens per step (tool schemas + results), so size engineer token budgets accordingly.
- The MCP tools call public sites live (IAEA, OSTI.gov): keep their answers small and always return the `source` URL, so the model cites instead of guessing; the agent instructions forbid facts that aren't in tool results.
- Llama Stack's operator-managed NetworkPolicy only admits its own namespace; add workbench namespaces via `spec.network.allowedFrom`.
- The MaaS Usage dashboard needs Kuadrant observability, Tenant telemetry, the OpenShift AI observability stack and a dashboard flag, plus two 3.4.6 workarounds. See [`00-cluster/75-maas-observability.md`](00-cluster/75-maas-observability.md), and install it only on a control plane with headroom.

## Cleanup

Everything this pack created is labeled `app.kubernetes.io/part-of=ornl-demo`; removing it leaves the shared platform and other packs running. See the teardown section of [`DEMO-SCRIPT.md`](DEMO-SCRIPT.md#after-the-demo-cost--teardown).
