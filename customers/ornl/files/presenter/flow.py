"""Single source for the presenter materials.

python3 presenter/flow.py  writes
  02-maas/landing/labs.html      lab guide served by the MaaS app at /ornl/labs (what to click and run; no speaker notes)
  presenter/speaker-notes.html   speaker notes, rendered to presenter/speaker-notes.pdf with headless Chrome

DEMO-SCRIPT.md stays the long-form reference. Keep both in step when the flow changes.
Text fields are HTML; use the helpers below for links and inline code.
"""
import html
import urllib.parse
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOMAIN = "apps.aromerot.redhat-openshift.com"
MAAS = f"https://maas.{DOMAIN}"
SITE = MAAS + "/ornl"   # this pack's pages on the shared landing site: SITE + "/" and SITE + "/labs"
CONSOLE = f"https://console-openshift-console.{DOMAIN}"
RHOAI = f"https://rh-ai.{DOMAIN}"
WB = f"{RHOAI}/notebook/ornl-demo-dev/ornl-agent-lab/lab/tree"
USAGE = f"{RHOAI}/observe-and-monitor/dashboard?dashboard=dashboard-3-maas-usage-admin"


def a(href, text):
    return f'<a href="{html.escape(href)}" target="_blank" rel="noopener">{text}</a>'


def c(s):
    return f"<code>{html.escape(s)}</code>"


TABS = [  # tab, what, url, logged in as
    ("A", "MaaS landing page", SITE + "/", "nobody (public)"),
    ("B", "OpenShift console", CONSOLE, "you (admin)"),
    ("C", "OpenShift AI dashboard", RHOAI, "you (admin)"),
    ("D", "OpenShift AI dashboard", RHOAI, "ornl-researcher (login provider demo-users); ornl-engineer only for optional 3f"),
    ("E", "Jupyter Notebooks (ORNL Agent Lab workbench)", f"{WB}/ornl-agent-lab.ipynb", "ornl-engineer"),
]

HEADLINE = "What's the half-life of californium-252, why is HFIR important for producing it, and what has ORNL published on it recently?"

# Each act: id, title, minutes, steps. Each step:
#   id, title, minutes, tab, do (list of HTML), cmds (list of bash), expect (text),
#   say (list of HTML), notes (list of HTML), check (str: what to verify in the dry run), optional (bool)
ACTS = [
    dict(id="prep", title="Before the audience arrives", minutes="T-60", steps=[
        dict(id="reset", title="Reset and health check", tab="Terminal",
             do=["Log in as admin, reset the environment to a never-used state, and wait for " + c("READY FOR DEMO") + "."],
             cmds=["oc login --web https://api.aromerot.redhat-openshift.com:6443\n./demo.sh reset      # ~70 s, ends with preflight\n./demo.sh matrix     # optional: the access table from Act 2"],
             notes=["Your <code>oc</code> login expires about daily: log in again the morning of the demo, or every <code>demo.sh</code> command fails with Unauthorized.",
                    "Reset re-applies the tiers, deletes persona keys, agent responses, vector stores and files, replaces the notebook with the clean copy, restarts the workbench and Llama Stack, logs the personas out, and waits out the token window.",
                    "Run it after every dry run and once more before the customer arrives, <b>then</b> log in the browser tabs. Logging in first just gets you logged out.",
                    "GPU nodes are not guaranteed to come back after scale-down: don't scale down the day before."]),
        dict(id="warm", title="Warm the models", tab="Terminal",
             cmds=['./demo.sh ask ornl-facility gpt-oss-20b "Reply OK"\n./demo.sh ask ornl-facility granite-3-3-8b-instruct "Reply OK"']),
        dict(id="tabs", title="Open the browser tabs", tab="Browser",
             do=["Use three browser profiles (or one normal and two private windows) so the three logins don't collide. The tab table is at the top of this page.",
                 "In tab E open " + a(f"{WB}/ornl-agent-lab.ipynb", c("ornl-agent-lab.ipynb")) + ". After reset it has no outputs and a fresh kernel."],
             cmds=["./demo.sh key ornl-engineer   # optional: an engineer key ready for the notebook prompt"],
             notes=["Persona passwords are in 05-identity/.credentials (local only).",
                    "Terminal: large font, dark theme, repo root. Pre-type nothing secret on screen.",
                    "Creating the engineer's key live in Act 1 is the better story."]),
    ]),
    dict(id="act0", title="Act 0 · Framing", minutes=3, steps=[
        dict(id="frame", cue="Landing page", title="One platform, many missions", tab="A", minutes=3,
             do=["Show the " + a(SITE + "/", "MaaS landing page") + "."],
             say=['"A national lab runs many programs on one budget: neutron science at HFIR, nuclear fuels and materials, isotope production. Every one of them wants GenAI. What we hear from research labs is three concerns: <b>control</b> (where does the data go, and what can an agent reach?), <b>cost</b> (GPUs are scarce; which program pays for what?), and <b>sprawl</b> (every group standing up its own model, keys and rules)."',
                  '"Everything you\'ll see runs on this OpenShift cluster: the models, the gateway, the agent framework, the tools. Nothing calls a public AI API."',
                  '"Three parts: <b>Models-as-a-Service</b> (serve once, share safely across programs), <b>token management</b> (fair, enforced budgets per program, with chargeback), and <b>agentic AI</b> (how research software engineers build on top, inside boundaries)."']),
    ]),
    dict(id="act1", title="Act 1 · Models-as-a-Service", minutes=10, steps=[
        dict(id="1a", cue="GPU nodes in the console, then AI hub → Deployments", title="The platform view", tab="B + C", minutes=3,
             do=["Open " + a(f"{CONSOLE}/k8s/cluster/core~v1~Node?label=nvidia.com%2Fgpu.present%3Dtrue", "Compute → Nodes, filtered to GPU nodes") +
                 ". If the filter isn't applied, switch the filter from <b>Name</b> to <b>Label</b> and enter " + c("nvidia.com/gpu.present=true") + ".",
                 "Click into a node. <b>Labels</b> (Details tab): " + c("nvidia.com/gpu.product") + " and " + c("nvidia.com/gpu.count") + " describe the hardware. <b>Capacity</b> (further down): " + c("nvidia.com/gpu") + " is the schedulable resource, e.g. 4 on the A10G node.",
                 "Show what a model asks for: its pod requests " + c("nvidia.com/gpu: 1") + " in " + c("resources.limits") + " (terminal command below, or any model pod's YAML).",
                 "Open " + a(f"{RHOAI}/ai-hub/models/deployments/ai-demo-models", "AI hub → Deployments → ai-demo-models") + " (tab C)."],
             cmds=["oc get nodes -l nvidia.com/gpu.present=true -L nvidia.com/gpu.product,nvidia.com/gpu.count,node.kubernetes.io/instance-type\noc get pods -n ai-demo-models -o 'custom-columns=MODEL POD:.metadata.name,GPUS REQUESTED:.spec.containers[*].resources.limits.nvidia\\.com/gpu,NODE:.spec.nodeName'\noc get llminferenceservice -n ai-demo-models; oc get llminferenceservice qwen3-coder-next-nvfp4 -n demo-models"],
             say=['"Three GPU servers: an 8× L40S node running a large coding model, and two nodes the computing facility added for this demo, with 1× L40S and 4× A10G. GPUs are the scarcest resource on the platform, and every program wants them."',
                  '"The node advertises its GPUs as a resource, <code>nvidia.com/gpu</code>: four on this one. Each model\'s pod asks for <code>nvidia.com/gpu: 1</code>, and the scheduler places it on a node with a free GPU. No one hand-assigns hardware."',
                  '"Five models: IBM Granite for everyday research work, OpenAI\'s open-weight gpt-oss for agents, a Qwen coding model, and Granite Guardian for guardrails. All served once with vLLM on OpenShift AI, from Red Hat\'s validated model images, and shared by every program."'],
             notes=["Don't mix them up on screen: <code>nvidia.com/gpu.count</code> is a node <b>label</b> (informational), <code>nvidia.com/gpu</code> under <b>Capacity</b> is what the scheduler counts, and <code>nvidia.com/gpu: 1</code> is the <b>pod's request</b>.",
                    "About the label: Node Feature Discovery labels nodes with an NVIDIA PCI device (<code>pci-10de.present</code>; 10de is NVIDIA's vendor ID). The GPU Operator installs the driver stack only there and sets <code>nvidia.com/gpu.present=true</code>. Node names (ip-10-0-…) say nothing about hardware.",
                    "The terminal commands are the fallback."],
             check="Console label filter link applies the filter; Deployments page lists the five models."),
        dict(id="1b", cue="Researcher: AI asset endpoints, then API keys → Create \"demo\"", title="The consumer view", tab="D", minutes=4,
             do=["As <b>ornl-researcher</b>, open " + a(f"{RHOAI}/gen-ai-studio/assets/ornl-demo-researchers", "Gen AI studio → AI asset endpoints") +
                 ". If the <b>Project</b> dropdown is empty, pick <b>ORNL Demo - Researcher Workspace</b>.",
                 "Open " + a(f"{RHOAI}/maas/tokens", "Gen AI studio → API keys") + " → <b>Create</b>. Name it " + c("demo") + " and copy it."],
             cmds=["./demo.sh key ornl-researcher      # fallback"],
             expect="AI asset endpoints → Models: one model, granite-3-3-8b-instruct, Ready.",
             say=['"A materials scientist signs in with their normal lab identity. They see a catalog, not infrastructure. No GPUs, no YAML."',
                  '"And they only see what their program\'s tier allows: <b>one</b> model. The isotope program\'s engineer sees four here; the computing facility sees all five. Same page, filtered by subscription."',
                  '"Every key is <b>personal</b> and bound to the person\'s subscription tier, and through it to their program. When someone leaves, their keys go with them. No shared credentials pasted into scripts."'],
             notes=["AI asset endpoints and Playground are project-scoped; the researcher's project is <code>ornl-demo-researchers</code> (05-identity/20-staff-project.yaml). Without a project the page says \"You must create a project to begin\"."]),
        dict(id="1c", cue="Terminal: demo.sh ask (Granite, HFIR question)", title="It's just an OpenAI-compatible API", tab="Terminal", minutes=3,
             cmds=['./demo.sh ask ornl-researcher granite-3-3-8b-instruct "In two sentences, what is the High Flux Isotope Reactor used for?"'],
             expect="HTTP 200 and a two-sentence answer.",
             after=["Optional, same question in the GUI: the " + a(f"{RHOAI}/gen-ai-studio/playground/ornl-demo-researchers", "Playground") +
                    " in Gen AI studio (Tab D - OpenShift AI (ornl-researcher), Researcher Workspace), model <b>granite-3-3-8b-instruct</b>. Paste this prompt:"],
             prompt="In two sentences, what is the High Flux Isotope Reactor used for?",
             say=['"Standard OpenAI API. Anything that speaks OpenAI (Python SDKs, LangChain, VS Code assistants, commercial tools, your own analysis scripts) points at this URL and works. No code changes, no vendor lock-in."'],
             notes=["The researcher's and engineer's playgrounds are pre-created (<code>./demo.sh playgrounds</code>); reset keeps them and restarts them so chat history is cleared. If the page ever shows <b>Create playground</b>, run <code>./demo.sh playgrounds</code> (~30 s).",
                    "The engineer's playground lives in <b>ORNL Demo - Developer Workspace</b>; in <i>ORNL Demo - Agents</i> engineers only have view rights.",
                    "A general model answers from what it learned in training; the agent in Act 3 answers from live tools and documents, with sources."],
             check="Chat with Granite 8B in the researcher's playground."),
    ]),
    dict(id="act2", title="Act 2 · Token management", minutes=12, steps=[
        dict(id="2a", cue="Landing page → Subscription tiers", title="Tiers", tab="A", minutes=2,
             do=["Scroll the " + a(SITE + "/#tiers", "landing page") + " to <b>Subscription tiers</b>.",
                 "Click <b>Access control</b> (top right of the table): every cell flips from its token budget to what the gateway returns for that persona, ✔ 200 or ✘ 403, the same as " + c("./demo.sh matrix") + ". Click <b>Token budgets</b> to flip back. Direct link: " + a(SITE + "/#access", "landing page, access view") + ".",
                 "Optional (tab C): " + a(f"{RHOAI}/maas/subscriptions/view/ornl-demo-researchers", "Settings → Subscriptions → ornl-demo-researchers") +
                 ", or the " + a(f"{CONSOLE}/k8s/ns/models-as-a-service/maas.opendatahub.io~v1alpha1~MaaSSubscription/ornl-demo-researchers/yaml", "YAML in the console") +
                 ": " + c("tokenRateLimits: limit: 5000, window: 1m") + " and " + c("tokenMetadata.costCenter: nuclear-materials") + "."],
             say=['"The computing facility defines <b>which program can use which model</b> and <b>how many tokens per minute</b>. Tiers map to groups that already exist in the lab\'s identity system, and each tier carries the program\'s cost center."'],
             check="Subscription view page shows the token limits."),
        dict(id="2b", cue="Terminal: demo.sh matrix", title="Access control", tab="Terminal", minutes=3,
             cmds=["./demo.sh matrix"],
             expect=("persona          granite-3-3-  granite-4-0-  gpt-oss-20b   qwen3-coder-  granite-guar\n"
                     "ornl-researcher  ✔ 200         ✘ 403         ✘ 403         ✘ 403         ✘ 403\n"
                     "ornl-engineer    ✔ 200         ✔ 200         ✔ 200         ✔ 200         ✘ 403\n"
                     "ornl-facility    ✔ 200         ✔ 200         ✔ 200         ✔ 200         ✔ 200"),
             say=['"Same endpoints, three identities, three different answers. A 403 means <i>not in your program\'s subscription</i>. It\'s decided at the gateway, before a request ever reaches a GPU."']),
        dict(id="2c", cue="Terminal: demo.sh burst ornl-researcher, then the engineer still gets 200", title="Fair share, enforced live", tab="Terminal", minutes=4,
             cmds=["./demo.sh burst ornl-researcher",
                   './demo.sh ask ornl-engineer granite-3-3-8b-instruct "Reply OK"    # meanwhile, another program is unaffected'],
             expect=("wave 1  t= 13s  6×200   (2250 tokens served so far)\n"
                     "wave 2  t= 25s  6×200   (4500 tokens served so far)\n"
                     "wave 3  t= 37s  6×200   (6750 tokens served so far)\n"
                     "wave 4  t= 38s  0×200  6×429 Too Many Requests\n"
                     "\n"
                     "ornl-engineer → HTTP 200"),
             say=['"This simulates a materials group\'s batch script, or a runaway notebook, hammering the shared model."',
                  '"Look at <b>wave 4: rejected in under a second</b>. The gateway counts <b>tokens</b>, not just requests, and stops the researcher at their program\'s budget."',
                  '"And the isotope program\'s engineer, on the same model and the same GPU, still gets a 200. One noisy neighbor can\'t starve the other missions. That\'s fair share on scarce GPUs, enforced, not negotiated."',
                  '"Budgets reset every minute. Every request is attributed to a person, a tier and a program\'s cost center, which is the basis for showback and chargeback."'],
             notes=["In-flight requests finish, so usage can briefly exceed the limit (6,750 vs 5,000). The <i>next</i> request is blocked.",
                    "Re-running? Wait 60 s for the window to reset. Tier changes take up to ~60 s (authorization cache)."]),
        dict(id="2d", cue="Observe & monitor → Usage, last 1 hour", title="Showback: which program used what", tab="C", minutes=2,
             do=["Open " + a(USAGE, "Observe &amp; monitor → Dashboard → Usage") + " and set <b>Time period</b> to <i>Last 1 hour</i> (or <i>Last 5 minutes</i>).",
                 "Point at <b>Total rate limited</b>: the researcher's burst."],
             say=['"Every token from the last few minutes, attributed: the researcher we just throttled, the engineer, by subscription and model. Filter by user or tier, and export to CSV for showback to each program."'],
             notes=["Technology Preview in OpenShift AI 3.4; position it for showback, not invoices (Prometheus estimates, 14-day retention here).",
                    "Metrics land within ~30–60 s. Empty tables: widen the time period.",
                    "Reset can't erase metrics history, which is why you narrow the time period."]),
        dict(id="2e", cue="Edit ornl-demo-researchers → 20000, re-run burst", title="Change a tier live", tab="C", minutes=1, optional=True,
             do=[a(f"{RHOAI}/maas/subscriptions/edit/ornl-demo-researchers", "Edit ornl-demo-researchers") + " (or the " +
                 a(f"{CONSOLE}/k8s/ns/models-as-a-service/maas.opendatahub.io~v1alpha1~MaaSSubscription/ornl-demo-researchers/yaml", "console YAML") +
                 ") and set " + c("limit: 20000") + ". Wait 60 s and re-run the burst.",
                 "<b>Set it back to 5000 afterwards</b> (" + c("./demo.sh reset") + " also restores it)."],
             cmds=["./demo.sh burst ornl-researcher"],
             say=['"A program bought more capacity, or has a deadline: the computing facility changed its budget in seconds, with no redeploy and no ticket to the model team."'],
             check="Edit form exposes the token limit."),
    ]),
    dict(id="act3", title="Act 3 · Agentic AI for developers", minutes=15, steps=[
        dict(id="3a", cue="Notebook section 1: key prompt, catalog, first chat", title="Connect to Models-as-a-Service", tab="E", minutes=3,
             do=["Switch to Tab E - Jupyter Notebooks: " + a(f"{WB}/ornl-agent-lab.ipynb", "ORNL Agent Lab notebook") + " (" +
                 a(f"{RHOAI}/projects/ornl-demo-dev?section=workbenches", "workbench in project ornl-demo-dev") + ").",
                 "Run the pip cell (packages are preinstalled, ~2 s), paste the engineer's key at the prompt, then run the first chat cell."],
             expect="A catalog of 4 models with ready=True; Granite explains what a research reactor like HFIR is used for, with a usage line.",
             say=['"Now the engineer\'s day: a research software engineer in the isotope program. They\'ve got a workbench in their project, a governed Jupyter environment on the same cluster. They\'ll build an isotope research assistant that answers with <b>live</b> nuclear data and the lab\'s own publications."',
                  '"By the end it will answer: <i>' + HEADLINE + '</i>"',
                  '"The engineer only sees what their tier allows. Same kind of key, same governance as the researcher, different tier."',
                  '"Every token is metered" (point at <code>usage</code>).']),
        dict(id="3b", cue="Notebook section 2: 8× 200 OK", title="Token management in action", tab="E", minutes=1,
             do=["Run section 2."], expect="8× 200 OK.",
             say=['"The isotope program has a bigger budget. This burst runs clean. We saw the materials researchers\' limit earlier."']),
        dict(id="3c", cue="Notebook section 3: agent_client, r1, r2, r3", title="Build an agent (Llama Stack + MCP)", tab="E", minutes=7,
             do=["Run section 3: the " + c("agent_client") + " cell, then " + c("r1") + ", " + c("r2") + ", " + c("r3") + "."],
             expect=("r1  🔧 get_nuclide(Cf-252) + list_isotopes(Cf) → half-life 2.647 y, α 96.9% / SF 3.1%, longer-lived Cf isotopes, citing IAEA\n"
                     "r2  🔧 search_osti(californium-252) → the two newest ORNL reports with authors, dates and OSTI links\n"
                     "r3  🔧 get_nuclide + get_decay_radiation(Co-60, gamma) → half-life ~5.27 y, gammas 1332.5 and 1173.2 keV"),
             say=['On <code>agent_client</code>: "This is <b>Llama Stack</b>, the agent API that ships with OpenShift AI. One API for models, agents, tools, RAG and safety. The engineer\'s <b>own MaaS key</b> travels with every agent call, so agent usage is metered against <i>their</i> tier and billed to <i>their</i> program."',
                  'Before r1: "We gave the agent an <b>MCP server</b>, the open standard for connecting agents to tools. This one exposes public data: the IAEA LiveChart of Nuclides (half-lives, decay modes, radiation lines) and OSTI.gov, DOE\'s database of research reports."',
                  'After r1: "The model <i>decided</i> to call the tool, read live IAEA data, and cited the source. It didn\'t guess the half-life from training data."',
                  'After r2: "Multi-turn, multi-step: it remembered we were talking about californium-252 and searched OSTI for ORNL\'s newest reports on it."',
                  'After r3: "A different isotope, a different tool: decay radiation lines, with units and the source."']),
        dict(id="3d", cue="Notebook section 4: vector store, r4", title="RAG over an ORNL paper", tab="E", minutes=3,
             do=["Run section 4: the vector-store cell (the public ORNL paper <i>Estimating Californium-252 Production at ATR and HFIR Using ORIGEN</i>, OSTI 17430479), then " + c("r4") + "."],
             expect="📄 file_search over the paper + 🔧 get_nuclide → HFIR is the only reactor in the Western world producing recoverable amounts of Cf-252, what the authors found about ATR, the IAEA half-life (2.647 y) and the paper's OSTI link.",
             say=['"Document knowledge <i>and</i> live systems in one answer: the paper says why HFIR matters for the californium-252 supply, the IAEA tool gives the current half-life, OSTI gives the link. That\'s our headline question answered, with sources."',
                  '"Swap the paper for your program\'s procedures, internal reports or instrument documentation, and the documents never leave this cluster."'],
             notes=["The paper is by Grace Power and William (B.J.) Marshall (2026), public at https://www.osti.gov/biblio/17430479. All data in this demo is public and unclassified."]),
        dict(id="3e", cue="Terminal: demo.sh sandbox, then sandbox-logs", title="Sandboxed agent: enforceable boundaries", tab="Terminal", minutes=4, optional=True,
             cmds=["./demo.sh sandbox          # agent asked to read IAEA nuclear data AND google.com",
                   "./demo.sh sandbox-logs     # the OCSF audit trail"],
             expect=("🔧 fetch_url(https://nds.iaea.org/relnsd/v1/data?fields=ground_states&nuclides=252cf) → HTTP 200\n"
                     "🔧 fetch_url(https://www.google.com) → BLOCKED/FAILED: … Permission denied\n"
                     "ALLOWED … python3.12 -> nds.iaea.org:443          [policy: ornl_public_sources]\n"
                     "ALLOWED POST …/gpt-oss-20b/v1/chat/completions    [policy: _provider_ornl_maas]\n"
                     "DENIED  … python3.12 -> www.google.com:443"),
             do=["Optional live change (policies hot-reload):",
                 "Hands-on version: " + a(f"{WB}/openshell-sandbox-lab.ipynb", "OpenShell Sandbox Lab notebook") +
                 " (tab E): the agent tries the Google Search API, is refused, then you open and close it with a policy change."],
             cmds_after=["openshell policy update ornl-agent --add-endpoint www.isotopes.gov:443:read-only:rest:enforce --binary /usr/bin/python3.12 --wait\n"
                         './demo.sh sandbox "Fetch https://www.isotopes.gov and summarize it in one sentence."\n'
                         "openshell policy update ornl-agent --remove-endpoint www.isotopes.gov:443 --wait\n"
                         "openshell policy list ornl-agent"],
             say=['"Agents act on their own, so \'the prompt says don\'t\' isn\'t a control. OpenShell, the open-source agent sandbox from NVIDIA with Red Hat as a founding contributor, enforces it from <i>outside</i> the agent."',
                  '"The policy is <b>default-deny</b>. This agent may read IAEA nuclear data and OSTI.gov and call one model endpoint, and nothing else. Nobody had to write a \'block Google\' rule."',
                  '"The agent never holds the real API key. It sees a placeholder; the sandbox proxy injects the key only on the approved MaaS endpoint."',
                  '"Rules are per <b>binary</b>: even <code>curl</code> inside the same sandbox is denied nds.iaea.org."',
                  '"Every decision, allowed or denied, is an audit event. That\'s evidence your cyber security and data-handling programs can use: an enforced, logged boundary for where agents may send data. It supports your compliance process; it doesn\'t replace it."',
                  '"Still governed: the agent\'s tokens are metered against the engineer\'s tier and show up in the Usage dashboard and the bill."'],
             notes=["OpenShell is a Developer Preview in OpenShift AI 3.5. This cluster runs the midstream build (0.1.7) on 3.4: present it as \"what's coming\".",
                    "Don't claim certifications or compliance for it. Position it as a technical control that supports the customer's own security program."]),
        dict(id="3f", cue="Playground + ornl-data MCP: same agent, no code", title="Same agent, no code: Playground + MCP", tab="E", minutes=3, optional=True,
             do=["In the engineer's browser profile, open " + a(f"{RHOAI}/gen-ai-studio/assets/ornl-demo-dev", "AI asset endpoints → MCP servers") +
                 " (project <b>ORNL Demo - Developer Workspace</b>): <b>ornl-data</b> is listed, status healthy.",
                 "Open the " + a(f"{RHOAI}/gen-ai-studio/playground/ornl-demo-dev", "Playground") + " (same project), pick <b>gpt-oss-20b</b>, and turn on the <b>ornl-data</b> MCP server.",
                 "Ask: <i>What is the half-life of californium-252, and what has ORNL published on it recently?</i> The tool calls show in the chat."],
             expect="Tool calls to get_nuclide and search_osti, then 2.647 years and recent ORNL reports with IAEA and OSTI.gov sources (same tools as r1 and r2 in the notebook).",
             say=['"Same MCP server the engineer used in code, now in the platform\'s catalog. The computing facility curates this list: tools aren\'t self-published to everyone."',
                  '"Any researcher with access can try an agent with live nuclear data tools without writing a line of code. When it works, the notebook shows them the code."'],
             notes=["The catalog is the ConfigMap <code>gen-ai-aa-mcp-servers</code> in <code>redhat-ods-applications</code> (03-agents/30-mcp-dashboard-registry.yaml). The dashboard never discovers MCP servers by itself.",
                    "Use gpt-oss-20b: Granite models don't do MCP tool calls reliably here."],
             check="Playground: enable ornl-data, ask the californium-252 question, confirm the tool calls appear."),
        dict(id="wrap3", cue="Notebook", title="Wrap Act 3", tab="E",
             say=['"About 20 lines of standard OpenAI-style code. No ticket to the computing facility was needed. The engineer got a key, a workbench and an agent API, and governance, metering and chargeback came along automatically."']),
    ]),
    dict(id="act4", title="Act 4 · Chargeback: every program pays its own way", minutes=4, optional=True, steps=[
        dict(id="4a", cue="Terminal: demo.sh chargeback, then the CSV", title="From showback to a bill per program", tab="Terminal", minutes=2, optional=True,
             do=["Print the bill for the demo so far. Pick a window that starts after your reset (reset doesn't erase metrics history).",
                 "Open the CSV that finance would get (Numbers or Excel opens it)."],
             cmds=["./demo.sh chargeback 45m", "open /tmp/ornl-chargeback.csv"],
             expect=("COST CENTER         SUBSCRIPTION           USER             MODEL                    CALLS  429s    TOKENS     COST\n"
                     "computing-facility  ornl-demo-facility     ornl-facility    granite-3-3-8b-instruct      1            64  $0.0000\n"
                     "isotope-program     ornl-demo-engineers    ornl-engineer    gpt-oss-20b                 60        93,624  $0.1123\n"
                     "isotope-program     ornl-demo-engineers    ornl-engineer    granite-3-3-8b-instruct     19         6,384  $0.0038\n"
                     "nuclear-materials   ornl-demo-researchers  ornl-researcher  granite-3-3-8b-instruct     52    12  18,350  $0.0110\n"
                     "                                                                                     TOTAL  118,422  $0.1272"),
             say=['"Showback told us who used what. Chargeback puts a price on it. Every program\'s subscription carries its <b>cost center</b>, and every token the gateway counts is tagged with it. No spreadsheets, no log scraping."',
                  '"Here\'s the bill for this session: nuclear materials, with the researcher we throttled and their 429s; the isotope program\'s agent runs; the computing facility\'s warm-up. By cost center, person and model."',
                  '"Look at the biggest line: the <b>agent</b>. Agents use many times the tokens of a chat, because every tool step is another model call. That\'s exactly why per-program budgets matter before agents go into production."',
                  '"The rate card is yours: GPU amortization, power, support. Change one file and the bill reprices."'],
             notes=["Rates are illustrative (<code>02-maas/rate-card.tsv</code>, USD per 1M tokens). If you know the customer's cost-recovery numbers, put them in before the demo.",
                    "On-cluster tokens are cheap, so the dollar amounts are small. The point is attribution. If asked \"why so cheap?\": owned GPUs, and the rate card is where amortization goes.",
                    "The report reads the gateway's counters directly (Limitador), the billing-grade source mentioned in Q&amp;A, not the Tech Preview dashboard."],
             check="Run it once after the warm-up and Act 3: expect computing-facility (warm-up), isotope-program (notebook) and nuclear-materials (burst) lines."),
        dict(id="4b", cue="Console → Observe → Metrics: the same query", title="It's just metrics, with a cost-center label", tab="B", minutes=2, optional=True,
             do=["Open the " + a(f"{CONSOLE}/monitoring/query-browser?query0=" + urllib.parse.quote('sum by (cost_center, user, model) (increase(authorized_hits{user!=\"\"}[1h]))'), "same query in Observe → Metrics") +
                 " and point at the " + c("cost_center") + " label on every series.",
                 "Where the label comes from: " + c("tokenMetadata.costCenter") + " on the " +
                 a(f"{CONSOLE}/k8s/ns/models-as-a-service/maas.opendatahub.io~v1alpha1~MaaSSubscription/ornl-demo-researchers/yaml", "ornl-demo-researchers subscription") + "."],
             cmds=["# the query behind the bill (any Prometheus-compatible FinOps tool can run it)\n" + 'sum by (cost_center, user, model) (increase(authorized_hits{user!=\"\"}[1h]))'],
             say=['"Nothing proprietary: it\'s Prometheus metrics with the cost center attached at the gateway. Your finance or cost-recovery tooling can pull it straight from the API, on a schedule."',
                  '"And the cost center is set once, by the computing facility, on the subscription. Every new user in that program\'s group is billed correctly from their first token."'],
             check="Console query browser link opens with the query filled in (admin login)."),
    ]),
    dict(id="close", title="Close", minutes=2, steps=[
        dict(id="takeaways", cue="Landing page", title="Four takeaways", tab="A", minutes=2,
             do=["Back to the " + a(SITE + "/", "landing page") + "."],
             say=["<b>One platform, many missions.</b> One GPU pool, a model catalog, personal keys, shared safely by every program.",
                  "<b>Fair and accountable.</b> Per-program model access and token budgets enforced at the gateway, with chargeback per cost center.",
                  "<b>Engineers move fast inside the guardrails.</b> Llama Stack + MCP + RAG on the same platform, with sandboxed agents that only reach approved destinations.",
                  "<b>Your infrastructure, your data.</b> Runs anywhere OpenShift runs, including air-gapped and FIPS environments."]),
    ]),
]

LOGINS = {  # key: (where, as whom)
    "A": ("Tab A", "no login (public page)"),
    "B": ("Tab B", "you (admin)"),
    "C": ("Tab C", "you (admin)"),
    "D": ("Tab D", "ornl-researcher"),
    "E": ("Tab E", "ornl-engineer"),
    "DD": ("Tab D", "ornl-engineer: open it in Tab E's browser profile, or sign Tab D out of ornl-researcher first"),
    "T": ("Terminal", "your admin oc login"),
    "TP": ("Terminal", "your admin oc login; demo.sh signs in as the persona for you, no browser change"),
}
STEP_LOGIN = {  # primary first; the rest are optional extras in the same step
    "reset": ["T"], "warm": ["TP"], "tabs": ["B", "C", "D", "E"],
    "frame": ["A"], "1a": ["B", "C"], "1b": ["D", "TP"], "1c": ["TP", "D"],
    "2a": ["A", "C"], "2b": ["TP"], "2c": ["TP"], "2d": ["C"], "2e": ["C", "TP"],
    "3a": ["E"], "3b": ["E"], "3c": ["E"], "3d": ["E"], "3e": ["T", "E"], "3f": ["DD"], "wrap3": ["E"],
    "4a": ["T"], "4b": ["B"], "takeaways": ["A"],
}


def annotate_logins():
    """Attach login info to every step and flag where the presenter must switch tab / identity."""
    prev = None
    for act in ACTS:
        for st in act["steps"]:
            keys = STEP_LOGIN[st["id"]]
            st["login"] = keys
            st["prep"] = act["id"] == "prep"
            st["switch"] = act["id"] != "prep" and keys[0] != prev
            if act["id"] != "prep":
                prev = keys[0]


TAB_NAMES = {  # short reminder of what each tab is, shown after "Tab X" in every login cue
    "A": "MaaS Landing Page", "B": "OpenShift Console", "C": "OpenShift AI (admin)",
    "D": "OpenShift AI (ornl-researcher)", "DD": "OpenShift AI (ornl-engineer)", "E": "Jupyter Notebooks",
}


def tab_name(key):
    where = LOGINS[key][0]
    return f"{where} - {TAB_NAMES[key]}" if key in TAB_NAMES else where


def login_text(key):
    return f"{tab_name(key)} · {LOGINS[key][1]}"


annotate_logins()

QA = [
    ("Does any data leave the cluster?", "No model calls leave the cluster. The only outbound calls are the MCP tools fetching <i>public</i> IAEA nuclear data and OSTI.gov records, a tool choice, not a platform requirement. Internal MCP servers (data catalogs, facility systems) work the same way, and the OpenShell sandbox lets you enforce which destinations an agent may reach."),
    ("Air-gapped or FIPS?", "Yes. Disconnected installs are supported, models ship as mirrorable OCI images, and OpenShift can run in FIPS mode."),
    ("Does the sandbox make us compliant?", "No product makes you compliant by itself. OpenShell is a technical control: default-deny egress per binary, credentials the agent never sees, and an audit event for every allowed and denied connection. It gives your security and compliance programs an enforced boundary and evidence to work with."),
    ("How do budgets map to chargeback?", "Each subscription carries organizationId and costCenter (one per program); tokens are attributed per user, subscription and model (Usage dashboard, CSV export). Act 4 turns the same gateway counters (Limitador, billing-grade) into a priced bill per cost center with a CSV for finance. The dashboard itself is Tech Preview: showback."),
    ("Commercial models (OpenAI, Anthropic, Azure)?", "Yes: the ExternalModel resource puts external providers behind the same keys, tiers and limits; the platform holds the provider credentials, not the user."),
    ("How are keys managed?", "Self-service in the dashboard, hashed at rest, max 90-day expiry (configurable), revocable. Identity from your IdP (Entra ID, Okta, Keycloak, LDAP)."),
    ("Guardrails?", "Granite Guardian is deployed for harm/risk detection; TrustyAI guardrails and Llama Stack shields put it in front of agents."),
    ("Why several models?", "Right-sizing: small models for everyday research work, larger reasoning models for agents, specialized models for code. Route each program's tier to the right cost/quality point."),
    ('Do we have to train the models on our data? How is that data secured?', 'No training needed. Models stay general-purpose; your documents come in at question time via <b>RAG</b>: the agent searches a vector store and answers from those passages, with citations (Act 3, the californium-252 paper). Vector store, embeddings and models all run on-cluster, inside your security boundary and RBAC, project isolation and network policies: no prompts or documents go to a third party. New knowledge = upload a document, not retrain. Fine-tuning (e.g. InstructLab) is optional and also on-cluster.'),
    ('How do I give one user in a tier a temporary increase to their token limit?', 'A temporary <code>MaaSSubscription</code> owned by just that user (<code>spec.owner.users</code>), with a higher <code>priority</code> than their tier (15 &gt; researchers 10), a bigger budget, and optionally its own cost center (e.g. a project charge code). The tier is unaffected. The user must <b>create a new API key</b>: keys bind to the highest-priority subscription at creation, so older keys stay on the tier budget (tested: old key 429 at ~6.7K tokens, new key past 11K). Delete the subscription when the period ends; Ansible, a GitOps PR with an expiry, or a CronJob automates it with an audit trail.'),
    ("Can a new program join?", "Yes: a group in the identity provider, a subscription with its models, budgets and cost center, and optionally a project. No new model deployments and no new GPUs needed until demand says so."),
    ("What does the engineer install?", "Nothing beyond a standard Python SDK. The workbench is provisioned by the platform."),
]

TROUBLE = [
    ("000 / no response from demo.sh", "Re-run. Check " + c(f"curl -s {MAAS}/maas-api/health")),
    ("403 for a model that should work", "Tier changed < 60 s ago: wait 60 s."),
    ("Burst never hits 429", "Wait 60 s; " + c("WAVE=10 ./demo.sh burst ornl-researcher")),
    ("Agent cell: 500 … Too Many Requests", "Engineer's gpt-oss budget: wait 60 s, re-run. <i>Budgets apply to agents too.</i>"),
    ("Agent answers without tools", "Keep " + c('AGENT_MODEL = "maas-gpt-oss-20b/gpt-oss-20b"')),
    ("IAEA or OSTI.gov slow / unreachable", "The tools call public sites live: re-run the cell. The RAG step (r4) still works from the vector store."),
    ("A GPU node is gone", c("./demo.sh gpu-up") + " (capacity not guaranteed); " + c("01-gpu/zone-hunt.sh")),
    ("Dry-run leftovers on screen", c("./demo.sh reset") + ", then log the tabs in again."),
    ("Workbench stopped", a(f"{RHOAI}/projects/ornl-demo-dev?section=workbenches", "Start ORNL Agent Lab") + " (~1 min)."),
]

# ---------------------------------------------------------------- lab guide (labs.html)

def code_block(cmd, lang="bash"):
    hl = f'highlighting="client" language="{lang}" ' if lang else ""
    return (f'<rh-code-block {hl}actions="copy">'
            '<span slot="action-label-copy">Copy</span>'
            '<span slot="action-label-copy" hidden data-code-block-state="active">Copied!</span>'
            f'<script type="text/plain">{cmd}</script></rh-code-block>')


def expect_block(text):
    return f'<p class="expect-label">Expected</p><pre class="expect">{html.escape(text)}</pre>'


def lab_step(st):
    keys = st["login"]
    meta = " ".join(dict.fromkeys(f'<rh-tag compact color="{"purple" if k.startswith("T") else "blue"}">{LOGINS[k][0]}</rh-tag>' for k in keys))
    meta += (f' <rh-tag compact>{st["minutes"]} min</rh-tag>' if st.get("minutes") else "") + (' <rh-tag compact color="orange">optional</rh-tag>' if st.get("optional") else "")
    body = [f'<h3 slot="header" id="{st["id"]}">{st["id"] + " · " if st["id"][0].isdigit() else ""}{st["title"]}</h3>', f'<p class="meta">{meta}</p>']
    where, who = LOGINS[keys[0]]
    name = tab_name(keys[0])
    extra = "".join(f"<br><span class=\"also\">Also: {login_text(k)}</span>" for k in keys[1:] if st["id"] != "tabs")
    if st["id"] == "tabs":
        pass
    elif st.get("prep"):
        body.append(f'<p class="login-same">🔑 <b>{name}</b> · {who}{extra}</p>')
    elif st.get("switch"):
        lead = "Uses" if where == "Terminal" else "Signed in as"
        body.append(f'<rh-alert state="warning" class="login"><h4 slot="header">Switch to {"the " if where == "Terminal" else ""}{name}</h4><p>{lead} <b>{who}</b>{extra}</p></rh-alert>')
    else:
        body.append(f'<p class="login-same">🔑 Stay on <b>{name}</b> · {who}{extra}</p>')
    do = st.get("do", [])
    if st["id"] == "3e":  # commands first, then the optional live change
        body += [code_block(x) for x in st.get("cmds", [])]
        if st.get("expect"):
            body.append(expect_block(st["expect"]))
        body.append(f"<p>{do[0]}</p>")
        body += [code_block(x) for x in st.get("cmds_after", [])]
        body += [f"<p>{x}</p>" for x in do[1:]]
    else:
        if do:
            body.append("<ol>" + "".join(f"<li>{x}</li>" for x in do) + "</ol>")
        body += [code_block(x) for x in st.get("cmds", [])]
        if st.get("expect"):
            body.append(expect_block(st["expect"]))
    body += [f"<p>{x}</p>" for x in st.get("after", [])]
    if st.get("prompt"):
        body.append(code_block(html.escape(st["prompt"]), lang=None))
    if not (do or st.get("cmds")):
        return ""
    return "<rh-card>" + "\n".join(body) + "</rh-card>"


def build_labs():
    index = open(os.path.join(ROOT, "02-maas/landing/index.html")).read()
    head = index[: index.index("</head>")]
    head = head.replace("<title>Models-as-a-Service · Red Hat OpenShift AI</title>", "<title>Labs · Models-as-a-Service · Red Hat OpenShift AI</title>")
    head = head.replace("import '@rhds/elements/rh-footer/rh-footer-universal.js';",
                        "import '@rhds/elements/rh-footer/rh-footer-universal.js';\n    import '@rhds/elements/rh-jump-links/rh-jump-links.js';")
    head = head.replace("  </style>", """    .layout { display: grid; grid-template-columns: 240px 1fr; gap: var(--rh-space-3xl); align-items: start; }
    .layout aside { position: sticky; top: var(--rh-space-xl); padding-block-start: var(--rh-space-3xl); }
    .layout aside h2 { font-size: var(--rh-font-size-body-text-md); margin-block: 0 var(--rh-space-md); }
    @media (max-width: 900px) { .layout { grid-template-columns: 1fr; } .layout aside { position: static; } }
    .act { display: grid; gap: var(--rh-space-xl); }
    .act-head { display: flex; align-items: baseline; gap: var(--rh-space-md); }
    rh-card h3 { margin: 0; font-size: var(--rh-font-size-heading-xs); }
    p.meta { margin-block: 0 var(--rh-space-md); display: flex; gap: var(--rh-space-xs); flex-wrap: wrap; }
    rh-card ol { padding-inline-start: 1.25em; } rh-card li { margin-block-end: var(--rh-space-sm); }
    rh-code-block { margin-block: var(--rh-space-md); }
    rh-alert.login { margin-block: 0 var(--rh-space-lg); } rh-alert.login h4 { margin: 0; }
    p.login-same { margin-block: 0 var(--rh-space-md); font-size: var(--rh-font-size-body-text-sm); color: var(--rh-color-text-secondary); }
    .also { font-size: var(--rh-font-size-body-text-sm); color: var(--rh-color-text-secondary); }
    .expect-label { margin-block: var(--rh-space-md) var(--rh-space-xs); font-size: var(--rh-font-size-body-text-sm); text-transform: uppercase; letter-spacing: .06em; color: var(--rh-color-text-secondary); }
    pre.expect { margin: 0; padding: var(--rh-space-md) var(--rh-space-lg); background: var(--rh-color-surface-lighter); border-inline-start: var(--rh-border-width-lg) solid var(--rh-color-status-success); border-radius: var(--rh-border-radius-default); font-family: var(--rh-font-family-code); font-size: var(--rh-font-size-code-sm); overflow-x: auto; white-space: pre; }
  </style>""")
    nav = ['<rh-jump-links aria-labelledby="jl">', '<rh-jump-link href="#tabs">Browser tabs</rh-jump-link>']
    nav += [f'<rh-jump-link href="#{act["id"]}">{act["title"]}</rh-jump-link>' for act in ACTS]
    nav.append("</rh-jump-links>")
    rows = "".join(f'<tr><td><rh-tag compact color="blue">{t}</rh-tag></td><td>{a(u, w)}</td><td>{who}</td></tr>' for t, w, u, who in TABS)
    sections = [f"""<section aria-labelledby="tabs"><h2 id="tabs">Browser tabs</h2>
      <rh-table><table><thead><tr><th scope="col">Tab</th><th scope="col">Open</th><th scope="col">Logged in as</th></tr></thead><tbody>{rows}</tbody></table></rh-table>
    </section>"""]
    for act in ACTS:
        mins = f'<rh-tag compact>{act["minutes"]} min</rh-tag>' if isinstance(act["minutes"], int) else f'<rh-tag compact>{act["minutes"]}</rh-tag>'
        cards = "\n".join(filter(None, (lab_step(st) for st in act["steps"])))
        sections.append(f'<section aria-labelledby="{act["id"]}"><div class="act-head"><h2 id="{act["id"]}">{act["title"]}</h2>{mins}</div><div class="act">{cards}</div></section>')
    page = f"""{head}</head>
<body>
  <rh-surface color-palette="darkest">
    <header class="masthead">
      <div class="container">
        <nav class="nav" aria-label="Site"><a href="/">MaaS home</a><a href="/ornl/">Overview</a><a href="/ornl/labs" aria-current="page">Labs</a></nav>
        <p class="eyebrow">Red Hat OpenShift AI · ORNL demo environment</p>
        <h1>Labs</h1>
        <p class="lede">Step-by-step guide to the demo: what to open, what to run and what you should see. About 42 minutes end to end, plus an optional chargeback lab. A yellow <b>Switch to…</b> box means change tab or login before that step.</p>
        <div class="ctas">
          <rh-cta variant="primary"><a href="{RHOAI}" target="_blank" rel="noopener">Open the OpenShift AI dashboard</a></rh-cta>
          <rh-cta><a href="{CONSOLE}" target="_blank" rel="noopener">Open the OpenShift console</a></rh-cta>
        </div>
      </div>
    </header>
  </rh-surface>
  <div class="container layout">
    <aside><h2 id="jl">On this page</h2>{"".join(nav)}</aside>
    <main>{"".join(sections)}</main>
  </div>
  <rh-footer-universal>
    <h3 slot="links-primary" hidden>Red Hat legal and privacy links</h3>
    <ul slot="links-primary">
      <li><a href="https://www.redhat.com/en/technologies/cloud-computing/openshift/openshift-ai">Red Hat OpenShift AI</a></li>
      <li><a href="https://docs.redhat.com/en/documentation/red_hat_openshift_ai_self-managed">Documentation</a></li>
      <li><a href="https://ux.redhat.com/">Red Hat Design System</a></li>
    </ul>
    <rh-footer-copyright slot="links-secondary"></rh-footer-copyright>
  </rh-footer-universal>
</body>
</html>
"""
    out = os.path.join(ROOT, "02-maas/landing/labs.html")
    open(out, "w").write(page)
    print("wrote", os.path.relpath(out, ROOT))

# ---------------------------------------------------------------- speaker notes (PDF)

NOTES_CSS = """
@page { size: Letter; margin: 0.55in 0.6in; }
body { font-family: "Red Hat Text", "Helvetica Neue", Arial, sans-serif; font-size: 13.5pt; line-height: 1.38; color: #151515; }
h1 { font-family: "Red Hat Display", sans-serif; font-size: 24pt; margin: 0 0 4pt; }
h2 { font-family: "Red Hat Display", sans-serif; font-size: 19pt; margin: 0 0 8pt; padding-bottom: 4pt; border-bottom: 3pt solid #ee0000; display: flex; justify-content: space-between; }
h2 .min { font-size: 13pt; color: #6a6e73; font-weight: 400; }
h3 { font-size: 14.5pt; margin: 14pt 0 3pt; display: flex; justify-content: space-between; break-after: avoid; }
h3 .meta { font-size: 11pt; font-weight: 400; color: #6a6e73; }
.act { break-before: page; }
.screen { font-size: 11pt; color: #4d4d4d; margin: 0 0 4pt; }
ul.say { margin: 2pt 0 4pt; padding-left: 16pt; } ul.say li { margin-bottom: 4pt; }
.notes { font-size: 11pt; background: #f2f2f2; border-left: 3pt solid #8a8d90; padding: 4pt 8pt; margin: 4pt 0; }
.check { font-size: 11pt; background: #fdf7e7; border-left: 3pt solid #f0ab00; padding: 4pt 8pt; margin: 4pt 0; }
.step { break-inside: avoid; margin-top: 12pt; }
.switch { background: #151515; color: #fff; font-size: 12pt; padding: 5pt 9pt; border-left: 6pt solid #ee0000; margin: 0; }
.same { font-size: 10.5pt; color: #6a6e73; margin: 0; }
.also { display: block; font-size: 10pt; font-weight: 400; opacity: .8; }
.logins td:first-child { font-weight: 600; white-space: nowrap; }
code { font-family: "Red Hat Mono", Menlo, monospace; font-size: 0.9em; }
a { color: inherit; text-decoration: none; }
.cover p { margin: 2pt 0; } .story { font-size: 15pt; margin: 14pt 0; padding: 10pt 12pt; border-left: 4pt solid #ee0000; background: #fafafa; }
table { border-collapse: collapse; width: 100%; font-size: 11pt; } td, th { border-bottom: 1px solid #d2d2d2; padding: 4pt 6pt; text-align: left; vertical-align: top; }
dl dt { font-weight: 600; margin-top: 7pt; } dl dd { margin: 1pt 0 0 0; font-size: 12pt; }
"""


def screen_cue(st):
    """One plain line: what's on screen (links reduced to their text)."""
    import re
    bits = [re.sub(r"<[^>]+>", "", x) for x in st.get("do", [])[:2]]
    if st.get("cmds"):
        bits.append(st["cmds"][0].splitlines()[0].split("#")[0].strip())
    return " · ".join(b for b in bits if b)


def build_notes():
    run = sum(x["minutes"] for x in ACTS if isinstance(x["minutes"], int) and not x.get("optional"))
    parts = [f"""<div class="cover"><h1>ORNL demo · speaker notes</h1>
<p>OpenShift AI: Models-as-a-Service, Token Management, and Agentic AI · ~{run} min + Q&amp;A</p>
<p>Lab guide (second screen): <b>{SITE}/labs</b></p>
<div class="story"><i>One governed platform where the AI team serves models once, every program gets fair, metered access with their own keys and pays its own way, and engineers build tool-using agents that only reach approved destinations, all on infrastructure the lab controls. One platform, many missions.</i></div>
<h3>Who is logged in where</h3><table class="logins">""" + "".join(f"<tr><td>Tab {t}</td><td>{w}</td><td>{who}</td></tr>" for t, w, u, who in TABS) +
        """<tr><td>Terminal</td><td>repo root</td><td>your admin <code>oc</code> login (re-run <code>oc login --web</code> the morning of: it expires daily). <code>demo.sh</code> signs in as personas itself.</td></tr></table>
<p style="font-size:11pt">A black <b>SWITCH →</b> bar means change tab or login before that step.</p></div>"""]
    for i, act in enumerate(ACTS):
        if act["id"] == "prep":
            continue
        mins = f'{act["minutes"]} min' + (" · optional" if act.get("optional") else "")
        steps = []
        for st in act["steps"]:
            meta = " · ".join(filter(None, [f'{st["minutes"]} min' if st.get("minutes") else "", "optional" if st.get("optional") else ""]))
            s = []
            where, who = tab_name(st["login"][0]), LOGINS[st["login"][0]][1]
            also = "".join(f'<span class="also">also {login_text(k)}</span>' for k in st["login"][1:])
            if st.get("switch"):
                s.append(f'<div class="switch">SWITCH → <b>{where}</b> · {who}{also}</div>')
            else:
                s.append(f'<div class="same">Stay: {where} · {who}{also}</div>')
            s.append(f'<h3><span>{st["id"] + " · " if st["id"][0].isdigit() else ""}{st["title"]}</span><span class="meta">{meta}</span></h3>')
            cue = st.get("cue") or screen_cue(st)
            if cue:
                s.append(f'<p class="screen">On screen: {html.escape(cue)}</p>')
            if st.get("say"):
                s.append('<ul class="say">' + "".join(f"<li>{x}</li>" for x in st["say"]) + "</ul>")
            for n in st.get("notes", []):
                s.append(f'<div class="notes">{n}</div>')
            if st.get("check"):
                s.append(f'<div class="check">Check in dry run: {st["check"]}</div>')
            steps.append('<div class="step">' + "".join(s) + "</div>")
        parts.append(f'<div class="act{" first" if i == 1 else ""}"><h2><span>{act["title"]}</span><span class="min">{mins}</span></h2>{"".join(steps)}</div>')
    prep = next(x for x in ACTS if x["id"] == "prep")
    prep_notes = "".join(f"<li>{n}</li>" for st in prep["steps"] for n in st.get("notes", []))
    parts.append(f'<div class="act"><h2><span>If something breaks</span></h2><table>' +
                 "".join(f"<tr><td>{s}</td><td>{f}</td></tr>" for s, f in TROUBLE) + f'</table><h3>Before you start</h3><ul class="say">{prep_notes}</ul></div>')
    parts.append('<div class="act"><h2><span>Likely questions</span></h2><dl>' + "".join(f"<dt>{q}</dt><dd>{a_}</dd>" for q, a_ in QA) + "</dl></div>")
    doc = f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>ORNL demo speaker notes</title><style>{NOTES_CSS}</style></head><body>{"".join(parts)}</body></html>'
    out_html = os.path.join(ROOT, "presenter/speaker-notes.html")
    open(out_html, "w").write(doc)
    print("wrote", os.path.relpath(out_html, ROOT))
    chrome = next((p for p in ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", shutil.which("chromium"), shutil.which("google-chrome")] if p and os.path.exists(p)), None)
    if not chrome:
        print("no Chrome/Chromium found; open speaker-notes.html and print to PDF")
        return
    out_pdf = os.path.join(ROOT, "presenter/speaker-notes.pdf")
    subprocess.run([chrome, "--headless", "--disable-gpu", "--no-pdf-header-footer", f"--print-to-pdf={out_pdf}", "file://" + out_html],
                   check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("wrote", os.path.relpath(out_pdf, ROOT))


if __name__ == "__main__":
    build_labs()
    build_notes()
