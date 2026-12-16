# OpenShift AI demo kit

Reusable customer demos for Red Hat OpenShift AI: **Models-as-a-Service, token management and agentic AI**.
One engine, many customer packs. The first pack is the U.S. Senate demo.

The story is the same for every customer: governed shared models, fair metered access per tier, and agents
inside guardrails. A pack only changes names, data sources, documents, prompts and the talk track.

## Layout

```
platform.env            shared cluster layer values (one per cluster)
platform/               shared cluster layer: operators, MaaS gateway, GPU MachineSets, models, MaaS DB, landing site
                        (with the shared MaaS page at "/"), login provider
engine/                 per-customer templates: tiers, personas, projects, Llama Stack, workbench, sandbox, demo.sh
customers/<id>/
  profile.env           the customer's values (@@ID@@, @@DISPLAY@@, ...)
  files/                the customer's story, copied as-is: MCP server, RAG notebook, landing page, guides, talk track
tests/                  leak test and Senate reproduction check
render.py, kit.sh       renderer and wrapper
landing.py              assembles the shared landing site from every pack (build/_landing/)
build/<id>/             rendered demo (gitignored): the same layout the senate-demo repo has
```

`./kit.sh render <id>` merges the three layers into `build/<id>/`. Templates use `@@NAME@@` tokens in file
contents and paths. Pack files are copied verbatim and may override a template at the same path.

## Commands

```bash
./kit.sh list                       # customer packs
./kit.sh new ornl "ORNL" --roles researcher,engineer,facility
                                    # scaffold customers/ornl/ from the Senate pack (see its TODO.md)
./kit.sh render senate              # -> build/senate/
./kit.sh senate preflight           # render, then run build/senate/demo.sh preflight
./kit.sh landing                    # one landing-site image for all packs: /, /<id>/, /<id>/labs
./kit.sh test                       # leak, consistency, snapshot and scaffold tests (CI runs this on every push)
./kit.sh snapshot senate            # record an intended change to the Senate render
./kit.sh compare-delivered          # report: Senate pack vs the delivered senate-demo repo
```

Persona credentials live in `customers/<id>/.credentials` (gitignored, never committed). `render` links them to
`build/<id>/05-identity/.credentials`, where `demo.sh` looks.

## Tokens

| Token | Scope | Senate value | Used for |
|---|---|---|---|
| `@@PLATFORM@@` | platform.env | `senate-demo` | GPU MachineSets and node labels, MaaS DB and landing-site namespace, cluster-infra labels (never customer-visible) |
| `@@PLATFORM_DB_USER@@` | platform.env | `senate_maas` | MaaS API database user |
| `@@MODELS_NS@@` | platform.env | `ai-demo-models` | Shared models namespace: in every endpoint URL |
| `@@MODELS_DISPLAY@@` | platform.env | `AI Demo - Shared Models` | Display name of the models project |
| `@@LOGIN_PROVIDER@@` | platform.env | `demo-users` | The one OpenShift login provider holding every pack's personas |
| `@@ID@@` | profile.env | `senate` | Persona prefix, Llama Stack, workbench, sandbox and MCP names, landing path `/<id>/` |
| `@@IDU@@` | profile.env | `SENATE` | Environment variable prefix (`<IDU>_MCP_URL`) |
| `@@PREFIX@@` | profile.env | `senate-demo` | Customer namespaces (`<prefix>-dev`, `-agents`), groups, subscriptions, labels |
| `@@DISPLAY@@` | profile.env | `Senate` | Display names in the dashboard |
| `@@ORG@@` | profile.env | `us-senate-demo` | MaaS `organizationId` (chargeback) |
| `@@SANDBOX_QUESTION@@` | profile.env | senate.gov question | Default question for `demo.sh sandbox` |
| `@@PRIORITY@@` | profile.env | `0` | MaaS subscription priority slot: tiers get `1<d>`, `2<d>`, `3<d>`. Unique per pack (MaaS rejects a shared priority); scaffold picks the next free one |
| `@@BURST_PROMPT@@` | profile.env | "how a bill becomes law" | Prompt `demo.sh burst` repeats |
| `@@{BASIC,STANDARD,PREMIUM}_ROLE@@` | profile.env | `staffer`, `developer`, `aicoe` | Persona logins `<id>-<role>`, one per tier |
| `@@{BASIC,STANDARD,PREMIUM}_GROUP@@` | profile.env | `staff`, `developers`, `aicoe` | Group and subscription `<prefix>-<group>` (the basic group also names the `<prefix>-<group>` project) |
| `@@{BASIC,STANDARD,PREMIUM}_TIER@@` | profile.env | `Senate Staff (Basic)`, ... | Subscription display names |
| `@@{BASIC,STANDARD,PREMIUM}_COST_CENTER@@` | profile.env | `senate-staff`, `committee-dev`, `ai-coe` | Chargeback cost centers |
| `@@{BASIC,STANDARD,PREMIUM}_WHO@@`, `@@BASIC_WORKSPACE@@` | profile.env | `Senate staffers`, `Staff Workspace` | Descriptions and the basic project's title |

Pack files are copied verbatim (no tokens), so they spell platform values out (`ai-demo-models`, `demo-users`,
`/senate/labs`); `tests/consistency_test.py` fails if they drift from `platform.env` or the pack's roles.

## Guarantees (tests)

`./kit.sh test` runs all four; GitHub Actions runs it on every push and pull request (`.github/workflows/test.yml`).
None of them touch a cluster.

- **`tests/leak_test.py`** renders a fake `acme` customer on a fake platform and fails if any rendered file still
  names the Senate or its story (staffer, aicoe, committee, cloture...).
- **`tests/consistency_test.py`** checks every real pack against `platform.env` and its own roles (models namespace,
  persona names, `/<id>/labs` links) and that the shared landing site assembles.
- **`tests/snapshot.py check`** re-renders every pack that has a snapshot (`tests/snapshots/<id>.sha256`: sha256
  and exec bit per file) and fails on any difference. When a change is intended, run `./kit.sh snapshot <id>` and
  commit the snapshot with it, so the change is visible in review.
- **`tests/scaffold_test.py`** scaffolds a throwaway pack, renders it, and checks the engine and the pack agree on
  names (notebook, MCP server and catalog key, sandbox policy, `<ID>_MCP_URL`).

`./kit.sh compare-delivered` is a report, not a test: how the Senate pack differs from the delivered `senate-demo`
(commit `c64f4dd`). At the kit's first commit it was identical.

## Adding a customer

`./kit.sh new <id> "<Display>" [--roles basic,standard,premium]` copies the Senate pack to `customers/<id>/` with
all *names* already renamed (`<id>-demo-*` namespaces, personas `<id>-<role>`, groups, `mcp-<id>-data`,
`<ID>_MCP_URL`, landing paths `/<id>/`, file names) and writes
`customers/<id>/TODO.md`: every file that still mentions the Senate, grouped by what to rewrite:

- `03-agents/mcp-<id>-data/` and its manifests: an MCP server over the customer's **public** data
- `04-dev/build_notebook.py` / `.ipynb`: RAG document and agent questions
- `06-sandbox/agent/agent.py`, `06-sandbox/<id>-agent-policy.yaml`: the allowed egress hosts
- `02-maas/landing/index.html`, `02-maas/rate-card.tsv`
- `presenter/flow.py` (generates the lab guide and speaker notes), `DEMO-SCRIPT.md`, `README.md`

Then `./kit.sh render <id>`, `grep -rni senate build/<id>` for leftovers, `./kit.sh snapshot <id>`, and a dry run.

## Several packs on one cluster

Packs get their own namespaces, personas, tiers, Llama Stack, workbench, sandbox and landing pages, and share the
models, GPUs, login provider and landing site.
- **Landing site:** `maas.apps.<cluster>/` is a neutral MaaS page (no pack names). Each pack is at `/<id>/` with its
  lab guide at `/<id>/labs`, through its own HTTPRoute (`engine/02-maas/65-landing-route.yaml`). The nginx image
  holds every pack's pages: after changing any pack's `index.html`/`labs.html`, run `./kit.sh landing` and rebuild.
- **Login provider:** one HTPasswd provider, `demo-users` (`platform/05-identity/oauth-idp-patch.md`). Each pack's
  `bootstrap-secrets.sh` adds only its own users to `demo-users-htpasswd`; personas stay per pack (a shared
  persona would see every pack's projects and get keys bound to another pack's tier).
- **Dashboard MCP catalog** (`gen-ai-aa-mcp-servers` in `redhat-ods-applications`): `./demo.sh register-mcp` merge-patches
  only its own entry (`<id>-data`), and `unregister-mcp` removes only that entry. Never `oc apply` the registry
  file (client-side or `--server-side`) or delete the ConfigMap: either can drop another pack's entry.

`demo.sh reset` only touches its own pack's namespaces, personas, API keys and tiers (subscription and access-policy
names carry the pack's prefix).

## Cluster window: move a cluster from the delivered Senate layout (done on aromerot 2026-12-15)

For reference: what moved aromerot from the delivered layout (models in `senate-demo-models`, login provider
`senate-demo`, landing page at `/`) to this one. Senate was down ~30 min; GPU MachineSets and EC2 instances untouched.
Pin the cluster first (`export KUBECONFIG=<file from oc config view --minify --flatten --context=...>`):
`demo.sh` uses plain `oc`, and a context switch in another terminal would send the rest elsewhere.

```bash
./kit.sh render senate && cd build/senate
# 1. Models -> ai-demo-models (old ones first: the new pods need the same GPUs)
oc delete llminferenceservice,maasmodelref --all -n senate-demo-models
oc apply -f 02-maas/40-ai-demo-models.yaml          # wait: oc get llminferenceservice -n ai-demo-models (Ready, ~15 min)
oc apply -f 02-maas/50-maas-tiers.yaml
oc create configmap senate-llama-stack-config -n senate-demo-agents --from-file=config.yaml=03-agents/llama-stack-config.yaml \
  --dry-run=client -o yaml | oc label --local -f - app.kubernetes.io/part-of=senate-demo -o yaml | oc apply -f -
oc rollout restart deploy/senate-llama-stack -n senate-demo-agents
oc delete llamastackdistribution lsd-genai-playground -n senate-demo-staff; oc delete llamastackdistribution lsd-genai-playground -n senate-demo-dev
./demo.sh playgrounds
#    sandbox: oc start-build senate-sandbox-agent -n openshell --from-dir=06-sandbox/agent --wait; then
#    `openshell profile export senate-maas`, change the path, `openshell profile update -f <file> senate-maas`
#    (update needs the exported resource_version); delete and recreate senate-agent from the new image digest
oc delete ns senate-demo-models
# 2. Login provider -> demo-users (passwords unchanged)
#    platform step: 05-identity/oauth-idp-patch.md, then
./bootstrap-secrets.sh                               # adds the senate personas to demo-users-htpasswd; the rest is skipped
oc get co authentication -w                          # until Progressing=False
./demo.sh migrate-login                              # removes the senate-demo provider and the old identities
# 3. Landing site: / shared, /senate/ and /senate/labs
oc apply -f 02-maas/60-maas-landing.yaml -f 02-maas/65-landing-route.yaml
(cd ../.. && ./kit.sh landing) && oc start-build maas-landing -n senate-demo --from-dir=../_landing --wait
oc rollout restart deploy/maas-landing -n senate-demo   # the deployment doesn't roll on a new build by itself
G=https://maas.apps.aromerot.redhat-openshift.com; for u in / /senate /senate/ /senate/labs /ai-demo-models/gpt-oss-20b/v1/models; do
  curl -s -o /dev/null -w "%{http_code} $u\n" $G$u; done      # expect 200 301 200 200 401
# 4. Verify
./demo.sh reset -y                                   # ends with preflight: READY FOR DEMO; then a dry run
```
Rollback: `senate-demo` repo at `c64f4dd` holds the old manifests (models, provider patch, landing).

## Source of truth

**Make changes here, in the kit.** The `senate-demo` repo is frozen at `c64f4dd` as the record of what was demoed;
don't change it. The kit's Senate pack started as an exact copy of it (`./kit.sh compare-delivered` shows what has
changed since). Persona credentials: the copy in `customers/senate/.credentials` is the one to maintain.

Nothing in the kit deploys or changes a cluster unless you run `demo.sh` from `build/<id>/` (or `./kit.sh <id> ...`).
