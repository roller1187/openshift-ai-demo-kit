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
./kit.sh list                  # customer packs
./kit.sh render senate         # -> build/senate/
./kit.sh senate preflight      # render, then run build/senate/demo.sh preflight
./kit.sh test                  # leak test + Senate reproduction check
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

- **`tests/verify_senate.sh`** renders the Senate pack and diffs it against the `senate-demo` repo
  (`git archive HEAD`, read-only). It must be identical: every file, contents and executable bits.
- **`tests/leak_test.py`** renders a fake `acme` customer (`tests/fixtures/acme`) and fails if any file
  rendered from `engine/` still names the Senate. Shared-platform names are allowed.

## Adding a customer (manual for now)

1. `mkdir -p customers/<id>/files` and write `customers/<id>/profile.env` (copy Senate's, change every value).
2. Copy `customers/senate/files/` as the starting point and rewrite the story:
   - `03-agents/mcp-<id>-data/` and its manifests: an MCP server over the customer's **public** data
   - `04-dev/build_notebook.py` / `.ipynb`: RAG document and agent questions
   - `06-sandbox/agent/agent.py`, `06-sandbox/<id>-agent-policy.yaml`: the allowed egress hosts
   - `02-maas/landing/index.html`, `02-maas/rate-card.tsv`
   - `presenter/flow.py` (generates the lab guide and speaker notes), `DEMO-SCRIPT.md`, `README.md`
3. Pack file names must match the engine's names for that customer (e.g. `mcp-<id>-data`, `<id>-agent-lab.ipynb`).
4. `./kit.sh render <id>`, then `grep -ri senate build/<id>` to find leftovers, then a dry run on the cluster.

## Known limits: several packs on one cluster

Packs get their own namespaces, personas, tiers, Llama Stack, workbench and sandbox, and share the models and GPUs.
Two things are still cluster-wide singletons:

- **The MaaS landing site** (`maas.apps.<cluster>/`) serves one pack's `index.html`/`labs.html` at a time.
- **The dashboard MCP catalog** (`gen-ai-aa-mcp-servers` in `redhat-ods-applications`): each pack's
  `30-mcp-dashboard-registry.yaml` applies the whole ConfigMap, so the last pack applied wins. Merge entries
  (e.g. `oc patch`) before running two packs side by side.

`demo.sh reset` only touches its own pack's namespaces, personas, API keys and tiers (subscription and access-policy
names carry the pack's prefix).

## Relationship to senate-demo

The `senate-demo` repo is frozen as the record of the delivered demo and stays the source of truth for now.
The kit's Senate pack is generated from it and verified against it; nothing here deploys or changes the cluster
unless you run `demo.sh` from `build/<id>/` yourself.
