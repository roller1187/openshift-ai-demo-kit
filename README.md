# OpenShift AI demo kit

Reusable customer demos for Red Hat OpenShift AI: **Models-as-a-Service, token management and agentic AI**.
One engine, many customer packs. The first pack is the U.S. Senate demo.

The story is the same for every customer: governed shared models, fair metered access per tier, and agents
inside guardrails. A pack only changes names, data sources, documents, prompts and the talk track.

## Layout

```
platform.env            shared cluster layer values (one per cluster)
platform/               shared cluster layer: operators, MaaS gateway, GPU MachineSets, models, MaaS DB, landing site
engine/                 per-customer templates: tiers, personas, projects, Llama Stack, workbench, sandbox, demo.sh
customers/<id>/
  profile.env           the customer's values (@@ID@@, @@DISPLAY@@, ...)
  files/                the customer's story, copied as-is: MCP server, RAG notebook, landing page, guides, talk track
tests/                  leak test and Senate reproduction check
render.py, kit.sh       renderer and wrapper
build/<id>/             rendered demo (gitignored): the same layout the senate-demo repo has
```

`./kit.sh render <id>` merges the three layers into `build/<id>/`. Templates use `@@NAME@@` tokens in file
contents and paths. Pack files are copied verbatim and may override a template at the same path.

## Commands

```bash
./kit.sh list                       # customer packs
./kit.sh new ornl "ORNL"            # scaffold customers/ornl/ from the Senate pack (see its TODO.md)
./kit.sh render senate              # -> build/senate/
./kit.sh senate preflight           # render, then run build/senate/demo.sh preflight
./kit.sh test                       # leak test + snapshot check + scaffold test (CI runs this on every push)
./kit.sh snapshot senate            # record an intended change to the Senate render
./kit.sh compare-delivered          # report: Senate pack vs the delivered senate-demo repo
```

Persona credentials live in `customers/<id>/.credentials` (gitignored, never committed). `render` links them to
`build/<id>/05-identity/.credentials`, where `demo.sh` looks.

## Tokens

| Token | Scope | Senate value | Used for |
|---|---|---|---|
| `@@PLATFORM@@` | platform.env | `senate-demo` | Shared namespaces and labels: models, MaaS DB, landing site, GPU MachineSets, cluster-infra labels |
| `@@PLATFORM_DISPLAY@@` | platform.env | `Senate Demo` | Display name of the shared models project |
| `@@PLATFORM_DB_USER@@` | platform.env | `senate_maas` | MaaS API database user |
| `@@ID@@` | profile.env | `senate` | Personas (`<id>-staffer`), Llama Stack, workbench, sandbox and MCP names |
| `@@IDU@@` | profile.env | `SENATE` | Environment variable prefix (`<IDU>_MCP_URL`) |
| `@@PREFIX@@` | profile.env | `senate-demo` | Customer namespaces (`<prefix>-dev`, `-agents`, `-staff`), groups, labels, identity provider |
| `@@DISPLAY@@` | profile.env | `Senate` | Display names in the dashboard |
| `@@ORG@@` | profile.env | `us-senate-demo` | MaaS `organizationId` (chargeback) |
| `@@SANDBOX_QUESTION@@` | profile.env | senate.gov question | Default question for `demo.sh sandbox` |

The platform names are live on the aromerot cluster, so they keep the `senate-demo` value. Renaming them
means migrating the running models and MaaS database, not editing a file.

## Guarantees (tests)

`./kit.sh test` runs all three; GitHub Actions runs it on every push and pull request (`.github/workflows/test.yml`).
None of them touch a cluster.

- **`tests/leak_test.py`** renders a fake `acme` customer (`tests/fixtures/acme`) and fails if any file
  rendered from `engine/` still names the Senate. Shared-platform names are allowed.
- **`tests/snapshot.py check`** re-renders every pack that has a snapshot (`tests/snapshots/<id>.sha256`: sha256
  and exec bit per file) and fails on any difference. When a change is intended, run `./kit.sh snapshot <id>` and
  commit the snapshot with it, so the change is visible in review.
- **`tests/scaffold_test.py`** scaffolds a throwaway pack, renders it, and checks the engine and the pack agree on
  names (notebook, MCP server and catalog key, sandbox policy, `<ID>_MCP_URL`).

`./kit.sh compare-delivered` is a report, not a test: how the Senate pack differs from the delivered `senate-demo`
(commit `c64f4dd`). At the kit's first commit it was identical.

## Adding a customer

`./kit.sh new <id> "<Display>"` copies the Senate pack to `customers/<id>/` with all *names* already renamed
(`<id>-demo-*` namespaces, `<id>-staffer`, `mcp-<id>-data`, `<ID>_MCP_URL`, file names) and writes
`customers/<id>/TODO.md`: every file that still mentions the Senate, grouped by what to rewrite:

- `03-agents/mcp-<id>-data/` and its manifests: an MCP server over the customer's **public** data
- `04-dev/build_notebook.py` / `.ipynb`: RAG document and agent questions
- `06-sandbox/agent/agent.py`, `06-sandbox/<id>-agent-policy.yaml`: the allowed egress hosts
- `02-maas/landing/index.html`, `02-maas/rate-card.tsv`
- `presenter/flow.py` (generates the lab guide and speaker notes), `DEMO-SCRIPT.md`, `README.md`

Then `./kit.sh render <id>`, `grep -rni senate build/<id>` for leftovers, `./kit.sh snapshot <id>`, and a dry run.

## Known limits: several packs on one cluster

Packs get their own namespaces, personas, tiers, Llama Stack, workbench and sandbox, and share the models and GPUs.
- **The MaaS landing site** (`maas.apps.<cluster>/`) is still a singleton: it serves one pack's
  `index.html`/`labs.html` at a time.
- **The dashboard MCP catalog** (`gen-ai-aa-mcp-servers` in `redhat-ods-applications`) is shared safely:
  `./demo.sh register-mcp` uses server-side apply with a per-pack field manager, so each pack owns only its own
  entry (`<id>-data`), and `unregister-mcp` removes only that entry. Never `oc apply -f` the registry file
  client-side or delete the ConfigMap: a client-side apply from one pack can drop another pack's entry.

`demo.sh reset` only touches its own pack's namespaces, personas, API keys and tiers (subscription and access-policy
names carry the pack's prefix).

## Planned: neutral models namespace (do with the first non-Senate pack, ORNL)

Customers see the models namespace in endpoint URLs (`maas.apps.../senate-demo-models/<model>/v1`), the dashboard
("Senate Demo - Models") and Act 1a. Before the first non-Senate demo:

1. Split `platform.env`: a models-namespace token (new value `ai-demo-models`; not `demo-models`, which belongs to
   Qwen3 and is off limits) separate from the GPU MachineSet prefix (stays `senate-demo`).
2. Redeploy the senate-demo models into `ai-demo-models` on the **same GPU nodes** (~20-30 min), update everything
   that references them (MaaS model refs, tiers and access policies, Llama Stack config, landing page, notebooks,
   demo.sh) by re-rendering, then preflight and a dry run. Between demos only.
3. **Leave the GPU MachineSets and EC2 instances alone.** Their names aren't customer-visible, and OpenShift can't
   rename a MachineSet: new names mean new instances, and L40S capacity is scarce.

Side effect: the Senate demo's URLs change too (slides or screenshots showing `/senate-demo-models/` need updating).

## Source of truth

**Make changes here, in the kit.** The `senate-demo` repo is frozen at `c64f4dd` as the record of what was demoed;
don't change it. The kit's Senate pack started as an exact copy of it (`./kit.sh compare-delivered` shows what has
changed since). Persona credentials: the copy in `customers/senate/.credentials` is the one to maintain.

Nothing in the kit deploys or changes a cluster unless you run `demo.sh` from `build/<id>/` (or `./kit.sh <id> ...`).
