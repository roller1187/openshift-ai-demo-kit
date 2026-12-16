# OpenShell agent sandbox (Developer Preview / midstream)

An isotope research agent (gpt-oss-20b via MaaS, tools `fetch_url` and `google_search`) running in an OpenShell sandbox
whose default-deny policy allows only public nuclear and research data, nds.iaea.org (IAEA) and www.osti.gov (GET only),
plus the MaaS gpt-oss endpoint, all from `/usr/bin/python3.12`. Everything else, google.com and the Google Search API
included, is refused and audited (OCSF events). It's a technical control that supports a lab's security program:
an enforced, logged boundary for where an agent may send data. It doesn't by itself make anything compliant.
Follows opendatahub-io/agent-ops `guides/getting-started-openshell-openshift.md` (CLI/chart 0.1.7, ODH runtime `v0.1.7-rhaiv.0`).

| File | What |
|---|---|
| `00-agent-sandbox-operator.yaml` | Red Hat build of Agent Sandbox 0.9.0, in **its own namespace** (AllNamespaces-only operator; keeps its InstallPlan out of the Manual-approval upgrades in `openshift-operators`) |
| `10-build.yaml`, `agent/` | Workload image (UBI python-312 + openai/httpx + `agent.py`), built in-cluster into namespace `openshell` |
| `maas-provider-profile.yaml` | Provider profile `ornl-maas`: only POST `/ai-demo-models/gpt-oss-20b/v1/chat/completions`, only from python; the key is injected by the proxy |
| `ornl-agent-policy.yaml` | Base sandbox policy (filesystem + nds.iaea.org/www.osti.gov GET, python only) |
| `20-workbench-access.sh` | Lets the ORNL Agent Lab workbench use the gateway for `04-dev/openshell-sandbox-lab.ipynb`: copies the client cert (role `openshell-user`) into `ornl-demo-dev` and mounts it read-only. No secret material in git |

```bash
oc apply -f 06-sandbox/00-agent-sandbox-operator.yaml                 # wait for the CSV: Succeeded
oc create ns openshell
helm install openshell oci://ghcr.io/nvidia/openshell/helm-chart --version 0.1.7 -n openshell \
  -f <agent-ops>/examples/openshift/values-odh.yaml --set "pkiInitJob.serverDnsNames[0]=openshell-openshell.apps.<domain>" --wait
oc create route passthrough openshell --service=openshell --port=8080 --hostname=openshell-openshell.apps.<domain> -n openshell
# CLI: verified v0.1.7 binary on PATH; `openshell gateway add https://<route> --local --name openshift`, then copy
# secret openshell-client-tls (ca.crt, tls.crt, tls.key) to ~/.config/openshell/gateways/openshift/mtls/ (mode 600)
oc apply -f 06-sandbox/10-build.yaml && oc start-build ornl-sandbox-agent -n openshell --from-dir=06-sandbox/agent --follow
openshell profile import -f 06-sandbox/maas-provider-profile.yaml
MAAS_API_KEY=<ornl-engineer key "ornl-demo-sandbox-agent"> openshell provider create --name ornl-maas --type ornl-maas --credential MAAS_API_KEY
openshell sandbox create --name ornl-agent --from <image ref of ornl-sandbox-agent:latest> --provider ornl-maas \
  --policy 06-sandbox/ornl-agent-policy.yaml --no-auto-providers --detach
./demo.sh sandbox && ./demo.sh sandbox-logs
./06-sandbox/20-workbench-access.sh      # optional: the hands-on lab notebook (restarts the workbench)
```
The agent has two tools, `fetch_url` and `google_search` (Google Custom Search JSON API, never allowed by the base policy).
The lab notebook creates its own sandbox `ornl-lab`; `./demo.sh reset` deletes it.
The agent's MaaS key is kept in `05-identity/.credentials` (`sandbox-agent-maas-key`) and is excluded from `./demo.sh reset`.

Teardown: `openshell sandbox delete ornl-agent; openshell provider delete ornl-maas; openshell profile delete ornl-maas;
helm uninstall openshell -n openshell; oc delete ns openshell; oc delete -f 06-sandbox/00-agent-sandbox-operator.yaml` (then delete the CSV).
