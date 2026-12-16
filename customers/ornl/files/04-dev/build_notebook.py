"""Generate ornl-agent-lab.ipynb (run: python3 build_notebook.py)."""
import json

cells = []


def md(s):
    cells.append({"cell_type": "markdown", "metadata": {}, "source": s.strip("\n")})


def code(s):
    cells.append({"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [], "source": s.strip("\n")})


md("""
# ORNL Agent Lab: build an isotope research assistant on OpenShift AI

In this notebook a **research software engineer** in the isotope program goes from an API key to a working agent
that uses live, public nuclear data (IAEA) and DOE research reports (OSTI.gov).

| Step | What you'll see |
|---|---|
| 1 | Models-as-a-Service is a standard OpenAI-compatible API, secured with **your** API key |
| 2 | Token management: your tier decides which models you can use and how fast |
| 3 | An agent with tools: Llama Stack + an MCP server for IAEA nuclear data and OSTI.gov reports |
| 4 | Retrieval-augmented generation (RAG) over an ORNL report, combined with live tools |

Everything runs on OpenShift AI. Models are served on the cluster's own GPUs; prompts and data never leave it.
All data used here is public and unclassified.
""")

code("""
%pip install -q "openai>=1.60" "llama-stack-client>=0.7,<0.8"
""")

md("""
## 1. Connect to Models-as-a-Service with your API key

Create a key in the OpenShift AI dashboard (**Gen AI studio → API keys**) and paste it below.
The key is tied to *you* and to your subscription tier. The platform team never hands out shared credentials.
""")

code("""
import os, json, getpass
from openai import OpenAI

MAAS_URL = os.environ.get("MAAS_URL", "https://maas.apps.aromerot.redhat-openshift.com")
MAAS_API_KEY = os.environ.get("MAAS_API_KEY") or getpass.getpass("MaaS API key (sk-oai-...): ")

import httpx
catalog = httpx.get(f"{MAAS_URL}/v1/models", headers={"Authorization": f"Bearer {MAAS_API_KEY}"}).json()
for m in catalog["data"]:
    print(f"{m['id']:28} ready={m.get('ready')}  {m['url']}")
""")

md("""
Every model has its own OpenAI-compatible endpoint, so any OpenAI SDK, LangChain, LlamaIndex or IDE assistant works unchanged:
""")

code("""
def maas_client(model_id: str) -> OpenAI:
    url = next(m["url"] for m in catalog["data"] if m["id"] == model_id)
    return OpenAI(base_url=f"{url}/v1", api_key=MAAS_API_KEY)

resp = maas_client("granite-3-3-8b-instruct").chat.completions.create(
    model="granite-3-3-8b-instruct",
    messages=[{"role": "user", "content": "In two sentences, explain what a research reactor like HFIR is used for."}],
    max_tokens=120,
)
print(resp.choices[0].message.content)
print("\\nusage:", resp.usage)
""")

md("""
## 2. Token management in action

Your subscription sets a **tokens-per-minute budget per model**, and the gateway enforces it before a request reaches a GPU.
As an *Isotope Program Engineer* you have 50K tokens/min on Granite, so this burst runs clean. Paste a **Nuclear Materials Researcher** key (5K/min) to watch the gateway return `429 Too Many Requests` after a few calls, while every other program keeps working.
""")

code("""
from openai import RateLimitError, PermissionDeniedError

def burst(model_id, n=8, max_tokens=300, api_key=None):
    c = maas_client(model_id) if api_key is None else OpenAI(base_url=maas_client(model_id).base_url, api_key=api_key)
    for i in range(n):
        try:
            r = c.chat.completions.create(model=model_id, max_tokens=max_tokens,
                messages=[{"role": "user", "content": "Write a 250-word overview of how research reactors produce medical and industrial isotopes."}])
            print(f"#{i+1}: 200 OK  ({r.usage.total_tokens} tokens)")
        except RateLimitError:
            print(f"#{i+1}: 429 rate limited by your tier"); break
        except PermissionDeniedError:
            print(f"#{i+1}: 403 your tier does not include {model_id}"); break

burst("granite-3-3-8b-instruct")
""")

md("""
## 3. Build an agent: Llama Stack + MCP tools

**Llama Stack** gives developers one API for agents, tools, RAG, safety and evaluation, running in our own namespace.
We give the agent a **Model Context Protocol (MCP)** server with live, public data:

| Tool | Data |
|---|---|
| `get_nuclide` | IAEA LiveChart of Nuclides: half-life, decay modes, spin/parity, abundance |
| `get_decay_radiation` | IAEA: strongest gamma, alpha or beta lines (keV, %) |
| `list_isotopes` | IAEA: every known isotope of an element |
| `search_osti`, `get_osti_record` | OSTI.gov: DOE research reports, ORNL by default |

Your MaaS key travels with every request (`X-LlamaStack-Provider-Data`), so agent usage counts against **your** tier and is attributed to you.
""")

code("""
LLAMA_STACK_URL = os.environ.get("LLAMA_STACK_URL", "http://ornl-llama-stack-service.ornl-demo-agents.svc.cluster.local:8321")
ORNL_MCP_URL = os.environ.get("ORNL_MCP_URL", "http://mcp-ornl-data.ornl-demo-agents.svc.cluster.local:8000/mcp")

agent_client = OpenAI(
    base_url=f"{LLAMA_STACK_URL}/v1",
    api_key="not-used",  # Llama Stack auth is handled by the platform; MaaS key below
    default_headers={"X-LlamaStack-Provider-Data": json.dumps({"vllm_api_token": MAAS_API_KEY})},
)
print([m.id for m in agent_client.models.list().data])
""")

code("""
AGENT_MODEL = "maas-gpt-oss-20b/gpt-oss-20b"
ORNL_TOOLS = [{"type": "mcp", "server_label": "ornl", "server_url": ORNL_MCP_URL, "require_approval": "never"}]
INSTRUCTIONS = ("You are an isotope research assistant for Oak Ridge National Laboratory staff. "
                "Use file_search for anything about the content of the uploaded documents. "
                "Use the ornl tools for nuclear data (half-lives, decay, radiation, isotopes) and to find ORNL or DOE publications. "
                "Only state facts that appear in tool results; if a detail is not in the results, say it is not available. "
                "Be concise, use bullet points, and cite only the exact 'source' URLs returned by the tools, written as plain URLs. "
                "Never write tool names or markup such as <|...|> or 【】 in the answer.")

def ask(question, previous_response_id=None, tools=ORNL_TOOLS, model=AGENT_MODEL):
    for attempt in (1, 2):  # small models occasionally end a tool-heavy turn without any text; retry once
        r = agent_client.responses.create(model=model, instructions=INSTRUCTIONS, input=question,
                                          tools=tools, previous_response_id=previous_response_id,
                                          max_output_tokens=2000)
        if r.output_text.strip() or attempt == 2:
            break
        print("(empty answer from the model, asking again)")
    for item in r.output:
        if item.type == "mcp_call":
            print(f"🔧 {item.name}({item.arguments})")
        elif item.type == "file_search_call":
            print(f"📄 file_search({item.queries})")
    print("\\n" + r.output_text)
    return r

r1 = ask("What is the half-life of californium-252 and how does it decay? Which other californium isotopes last longer than a day?")
""")

md("Multi-turn conversations: the agent keeps context across turns and chains tool calls on its own.")

code("""
r2 = ask("What has ORNL published recently about californium-252? Give the two newest reports with authors, dates and links.",
         previous_response_id=r1.id)
""")

code("""
r3 = ask("Cobalt-60 is used for sterilization and radiotherapy. What are its half-life and its two strongest gamma lines?")
""")

md("""
## 4. RAG: ground the agent in documents

Labs hold documents the model has never seen. Upload a public ORNL paper, *Estimating Californium-252 Production at ATR
and HFIR Using ORIGEN* (OSTI 17430479), into a **vector store** that Llama Stack manages, then let the agent combine
document search with live tools.
""")

code("""
%pip install -q pypdf
""")

code("""
import io
from pypdf import PdfReader
pdf = httpx.get("https://www.osti.gov/servlets/purl/17430479", follow_redirects=True, timeout=60).content
paper = ("Source: https://www.osti.gov/biblio/17430479 (OSTI ID 17430479)\\n\\n"
         + "\\n".join(page.extract_text() or "" for page in PdfReader(io.BytesIO(pdf)).pages))
print(f"{len(paper.split())} words")
f = agent_client.files.create(file=("cf252-production-atr-hfir.txt", io.BytesIO(paper.encode())), purpose="assistants")
vs = agent_client.vector_stores.create(
    name="ornl-isotope-reports", file_ids=[f.id],
    extra_body={"embedding_model": "sentence-transformers/ibm-granite/granite-embedding-125m-english",
                "embedding_dimension": 768},
)
print("vector store:", vs.id, "| file:", f.id)
""")

code("""
RAG_TOOLS = ORNL_TOOLS + [{"type": "file_search", "vector_store_ids": [vs.id]}]
r4 = ask("Search the uploaded paper on californium-252 production: why does HFIR matter for the californium-252 supply, "
         "and what did the authors find about producing it at ATR? Then give the current half-life from IAEA "
         "and the paper's OSTI link.", tools=RAG_TOOLS)
""")

md("""
## What you just did
* Used **your own** API key against governed, on-cluster models (Models-as-a-Service)
* Saw **token budgets per tier** enforced at the gateway
* Built a **tool-using, multi-turn agent** with Llama Stack + MCP in about 20 lines of standard OpenAI-style code
* Grounded it in **documents (RAG)** while staying inside the OpenShift AI security boundary

Next steps: swap `AGENT_MODEL` for another model in your tier, add your own MCP servers (internal data catalogs,
instrument and facility systems, document repositories), and deploy the agent as a container on OpenShift.
""")

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3.12", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
json.dump(nb, open("ornl-agent-lab.ipynb", "w"), indent=1)
print("wrote ornl-agent-lab.ipynb with", len(cells), "cells")
