#!/usr/bin/env bash
# @@DISPLAY@@ demo helper. Run from anywhere; uses your current `oc` login for admin actions
# and a throwaway kubeconfig when acting as a persona (your own login is never touched).
#
#   ./demo.sh preflight                  health check of every demo component
#   ./demo.sh key <persona>              mint a 4h MaaS API key as a persona (prints it)
#   ./demo.sh burst <persona> [model]    rapid-fire requests until the tier's token limit -> 429
#   ./demo.sh matrix                     who-can-call-what table (200 / 403) for all personas
#   ./demo.sh ask <persona> <model> "q"  one chat completion through MaaS
#   ./demo.sh gpu-down | gpu-up          scale the @@PLATFORM@@ GPU MachineSets to 0 / 1
#   ./demo.sh reset [-y]                 wipe every trace of earlier runs, then run preflight (see below)
#   ./demo.sh sandbox ["question"]       run the @@ID@@ agent inside the OpenShell sandbox (google.com is blocked)
#   ./demo.sh sandbox-logs               the sandbox's OCSF audit events (ALLOWED / DENIED decisions)
#   ./demo.sh playgrounds                create the Gen AI studio playgrounds for @@ID@@-@@BASIC_ROLE@@ and @@ID@@-@@STANDARD_ROLE@@ if missing
#   ./demo.sh chargeback [window]        bill per cost center / user / model from the gateway's token counters (default 1h)
#   ./demo.sh register-mcp               add this pack's MCP server to the dashboard catalog (other packs' entries stay)
#   ./demo.sh unregister-mcp             remove only this pack's entry from the dashboard catalog
#   ./demo.sh migrate-login              one-time: move the personas from an old per-pack login provider to @@LOGIN_PROVIDER@@
#
# Helper commands (preflight/ask/burst/matrix) clean up after themselves: their throwaway API keys and
# persona logins are deleted on exit. Only `key` leaves a key behind, because you asked for one.
#
# personas: @@ID@@-@@BASIC_ROLE@@ | @@ID@@-@@STANDARD_ROLE@@ | @@ID@@-@@PREMIUM_ROLE@@
set -uo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
API=https://api.aromerot.redhat-openshift.com:6443
G=https://maas.apps.aromerot.redhat-openshift.com
CREDS="$DIR/05-identity/.credentials"
MODELS="granite-3-3-8b-instruct granite-4-0-h-tiny gpt-oss-20b qwen3-coder-next-nvfp4 granite-guardian-3-2-5b"
mpath() { case "$1" in qwen3-coder-next-nvfp4) echo demo-models/$1 ;; *) echo @@MODELS_NS@@/$1 ;; esac; }

# Everything a helper command creates as a persona is recorded here and deleted on exit.
TMP=$(mktemp -d -t @@PREFIX@@); LAST=$TMP/last; : > "$TMP/tokens"; : > "$TMP/keys"
psql_maas() { oc exec -i -n @@PLATFORM@@ deploy/maas-postgres -- bash -c 'psql -qtA -v ON_ERROR_STOP=1 -U "$POSTGRESQL_USER" -d "$POSTGRESQL_DATABASE"'; }
psql_lls()  { oc exec -i -n @@PREFIX@@-agents deploy/llama-stack-postgres -- bash -c 'psql -qtA -v ON_ERROR_STOP=1 -U "$POSTGRESQL_USER" -d "$POSTGRESQL_DATABASE"'; }
token_name() { printf %s "${1#sha256~}" | openssl dgst -sha256 -binary | openssl base64 -A | tr '+/' '-_' | tr -d '=' | sed 's/^/sha256~/'; }
cleanup() {
  local ids names
  ids=$(sed "s/.*/'&'/" "$TMP/keys" | paste -sd, -)
  [ -n "$ids" ] && echo "DELETE FROM api_keys WHERE id IN ($ids);" | psql_maas >/dev/null 2>&1
  names=$(while read -r t; do [ -n "$t" ] && token_name "$t"; done < "$TMP/tokens")
  [ -n "$names" ] && oc delete oauthaccesstoken $names --ignore-not-found >/dev/null 2>&1
  rm -rf "$TMP"
}
trap cleanup EXIT

persona_token() { # persona -> OpenShift token (throwaway kubeconfig; the token is revoked on exit)
  local u=$1 p kc t; p=$(awk -v u="$u" '$1==u{print $2}' "$CREDS")
  [ -z "$p" ] && { echo "unknown persona $u" >&2; return 1; }
  kc=$(mktemp); KUBECONFIG=$kc oc login "$API" -u "$u" -p "$p" >/dev/null 2>&1 || { rm -f "$kc"; echo "login failed for $u" >&2; return 1; }
  t=$(KUBECONFIG=$kc oc whoami -t); rm -f "$kc"; echo "$t" >> "$TMP/tokens"; echo "$t"
}

mint_key() { # persona [hours] [keep]  -> key. Without "keep" the key is ephemeral and deleted on exit.
  local t r eph=true; [ "${3:-}" = keep ] && eph=false
  t=$(persona_token "$1") || return 1
  r=$(curl -s -m 30 -X POST "$G/maas-api/v1/api-keys" -H "Authorization: Bearer $t" -H 'Content-Type: application/json' \
    -d "{\"name\":\"demo-$1-$(date +%H%M)\",\"expiresIn\":\"${2:-4}h\",\"ephemeral\":$eph}")
  [ $eph = true ] && echo "$r" | jq -r '.id // empty' >> "$TMP/keys"
  echo "$r" | jq -r .key
}
chat() { # key model prompt max_tokens -> writes body to $LAST, prints http code (000 = no response / timeout)
  : > "$LAST"
  curl -s --connect-timeout 10 -m "${CHAT_TIMEOUT:-90}" -o "$LAST" -w "%{http_code}" "$G/$(mpath "$2")/v1/chat/completions" \
    -H "Authorization: Bearer $1" -H 'Content-Type: application/json' \
    -d "$(jq -nc --arg m "$2" --arg p "$3" --argjson n "${4:-200}" '{model:$m,max_tokens:$n,messages:[{role:"user",content:$p}]}')"
}

case "${1:-}" in
  preflight)
    ok(){ printf "  \e[32m✔\e[0m %s\n" "$1"; }; bad(){ printf "  \e[31m✘\e[0m %s\n" "$1"; FAIL=1; }; FAIL=0
    echo "Cluster: $(oc whoami --show-server 2>/dev/null) as $(oc whoami 2>/dev/null)"
    echo "GPU nodes:"; oc get nodes -l 'nvidia.com/gpu.present=true' -L node.kubernetes.io/instance-type,nvidia.com/gpu.product,nvidia.com/gpu.count --no-headers | sed 's/^/  /'
    echo "Models:"
    for m in $MODELS; do ns=$(mpath "$m"); ns=${ns%%/*}
      r=$(oc get llminferenceservice "$m" -n "$ns" -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null)
      [ "$r" = True ] && ok "$m" || bad "$m (Ready=$r)"; done
    echo "Platform:"
    # RHOAI 3.4 calls the condition ModelsAsServiceReady; 3.5 renamed it ModelsAsAServiceReady
    oc get datasciencecluster default-dsc -o json | jq -e '[.status.conditions[] | select(.type=="ModelsAsServiceReady" or .type=="ModelsAsAServiceReady") | .status] | index("True")' >/dev/null \
      && ok "MaaS ready" || bad "MaaS not ready"
    [ "$(curl -s -o /dev/null -w %{http_code} $G/maas-api/health)" = 200 ] && ok "MaaS gateway https://maas.apps…" || bad "MaaS gateway unreachable"
    for s in maas-subscription:@@PREFIX@@-@@BASIC_GROUP@@ maas-subscription:@@PREFIX@@-@@STANDARD_GROUP@@ maas-subscription:@@PREFIX@@-@@PREMIUM_GROUP@@; do n=${s#*:}
      ph=$(oc get maassubscription "$n" -n models-as-a-service -o jsonpath='{.status.phase}'); [ "$ph" = Active ] && ok "subscription $n" || bad "subscription $n ($ph)"; done
    [ "$(oc get llamastackdistribution @@ID@@-llama-stack -n @@PREFIX@@-agents -o jsonpath='{.status.phase}')" = Ready ] && ok "Llama Stack" || bad "Llama Stack"
    oc get deploy mcp-@@ID@@-data -n @@PREFIX@@-agents -o jsonpath='{.status.readyReplicas}' | grep -q 1 && ok "MCP @@ID@@-data" || bad "MCP @@ID@@-data"
    oc get pod @@ID@@-agent-lab-0 -n @@PREFIX@@-dev -o jsonpath='{.status.containerStatuses[*].ready}' | grep -qv false && ok "Workbench @@ID@@-agent-lab" || bad "Workbench (start it from the dashboard)"
    for ns in @@PREFIX@@-@@BASIC_GROUP@@ @@PREFIX@@-dev; do
      [ "$(oc get llamastackdistribution lsd-genai-playground -n $ns -o jsonpath='{.status.phase}' 2>/dev/null)" = Ready ] && ok "Playground in $ns" || bad "Playground in $ns (./demo.sh playgrounds)"
    done
    oc get configmap gen-ai-aa-mcp-servers -n redhat-ods-applications -o jsonpath='{.data.@@ID@@-data}' 2>/dev/null | grep -q mcp-@@ID@@-data \
      && ok "MCP catalog lists @@ID@@-data" || bad "MCP catalog entry missing (./demo.sh register-mcp)"
    exp=$(oc get secret router-certs -n openshift-ingress -o jsonpath='{.data.tls\.crt}' | base64 -d | openssl x509 -noout -enddate | cut -d= -f2); echo "  ℹ wildcard TLS cert expires: $exp"
    echo "Smoke test (developer → gpt-oss-20b):"; k=$(mint_key @@ID@@-@@STANDARD_ROLE@@ 1); c=$(chat "$k" gpt-oss-20b "Reply with OK" 20)
    [ "$c" = 200 ] && ok "inference 200" || bad "inference $c: $(head -c 200 $LAST)"
    [ $FAIL = 0 ] && echo -e "\n\e[32mREADY FOR DEMO\e[0m" || echo -e "\n\e[31mFIX THE ITEMS ABOVE\e[0m"
    ;;
  key) mint_key "${2:?persona}" "${3:-4}" keep ;;
  ask)
    k=$(mint_key "${2:?persona}" 1); c=$(chat "$k" "${3:?model}" "${4:?question}" 400)
    echo "HTTP $c"; jq -r '.choices[0].message.content // .error // .' $LAST 2>/dev/null || cat $LAST ;;
  burst)
    # Concurrent waves (like several users / an agent at once) so the per-minute budget is actually exceeded.
    who=${2:?persona}; m=${3:-granite-3-3-8b-instruct}; W=${WAVE:-6}; k=$(mint_key "$who" 1)
    echo "Persona $who → $m: waves of $W parallel requests (300-token answers) until the tier budget is exhausted"
    used=0; t0=$SECONDS; d=$(mktemp -d)
    for wave in $(seq 1 10); do
      for j in $(seq 1 $W); do
        ( curl -s --connect-timeout 10 -m 120 -o "$d/$j.json" -w "%{http_code}" "$G/$(mpath "$m")/v1/chat/completions" \
            -H "Authorization: Bearer $k" -H 'Content-Type: application/json' \
            -d "$(jq -nc --arg m "$m" '{model:$m,max_tokens:300,messages:[{role:"user",content:"@@BURST_PROMPT@@"}]}')" > "$d/$j.code" ) &
      done; wait
      ok=0; lim=0; other=""
      for j in $(seq 1 $W); do c=$(cat "$d/$j.code")
        case "$c" in 200) ok=$((ok+1)); used=$((used+$(jq -r '.usage.total_tokens // 0' "$d/$j.json"))) ;; 429) lim=$((lim+1)) ;; *) other="$other $c" ;; esac; done
      printf "  wave %-2s t=%3ss  \e[32m%s×200\e[0m" "$wave" "$((SECONDS-t0))" "$ok"
      [ $lim -gt 0 ] && printf "  \e[31m%s×429 Too Many Requests\e[0m" "$lim"; [ -n "$other" ] && printf "  other:%s" "$other"
      printf "   (%s tokens served so far)\n" "$used"
      [ $lim -gt 0 ] && { echo "  → $who's tier budget for $m is exhausted; the gateway rejects calls before they reach the GPU."; break; }
    done; rm -rf "$d" ;;
  matrix)
    printf "%-17s" persona; for m in $MODELS; do printf "%-14s" "${m:0:12}"; done; echo
    for u in @@ID@@-@@BASIC_ROLE@@ @@ID@@-@@STANDARD_ROLE@@ @@ID@@-@@PREMIUM_ROLE@@; do k=$(mint_key $u 1); printf "%-17s" $u
      for m in $MODELS; do c=$(chat "$k" "$m" hi 5); [ "$c" = 200 ] && printf "\e[32m%-14s\e[0m" "✔ 200" || printf "\e[31m%-14s\e[0m" "✘ $c"; done; echo; done ;;
  gpu-down|gpu-up)
    n=$([ "$1" = gpu-up ] && echo 1 || echo 0)
    for ms in $(oc get machinesets.machine.openshift.io -n openshift-machine-api -l app.kubernetes.io/part-of=@@PLATFORM@@ -o name); do
      oc scale "$ms" -n openshift-machine-api --replicas=$n; done
    [ $n = 1 ] && echo "Nodes take ~5 min + ~10 min GPU driver + model load. Capacity is NOT guaranteed (see 01-gpu/zone-hunt.sh)." ;;
  reset)
    # Return the environment to a never-used state, then run preflight. Safe to re-run.
    # Keeps: models, tiers (re-applied from git), personas, the Llama Stack service key, all infrastructure.
    if [ "${2:-}" != -y ]; then
      echo "This deletes all persona API keys, agent history, vector stores and uploaded files, resets the notebook,"
      echo "and logs the personas out of every browser session. Re-log the browser tabs afterwards."
      printf "Type 'reset' to continue: "; read -r a; [ "$a" = reset ] || { echo aborted; exit 1; }
    fi
    step(){ printf "\n\e[1m▸ %s\e[0m\n" "$1"; }; t0=$SECONDS
    oc whoami >/dev/null 2>&1 || { echo "not logged in: oc login --web $API"; exit 1; }

    step "Subscription tiers (undo live edits, e.g. Act 2e)"
    if oc diff -f "$DIR/02-maas/50-maas-tiers.yaml" >/dev/null 2>&1; then echo "  unchanged"
    else oc apply -f "$DIR/02-maas/50-maas-tiers.yaml" | sed 's/^/  /'; fi

    step "API keys (everything except the Llama Stack and sandbox-agent service keys)"
    echo "DELETE FROM api_keys WHERE username IN ('@@ID@@-@@BASIC_ROLE@@','@@ID@@-@@STANDARD_ROLE@@','@@ID@@-@@PREMIUM_ROLE@@') AND name NOT IN ('@@PREFIX@@-llama-stack','@@PREFIX@@-sandbox-agent') RETURNING username;" \
      | psql_maas | sort | uniq -c | awk '{printf "  deleted %d key(s) of %s\n", $1, $2} END {if (!NR) print "  none"}'
    other=$(echo "SELECT count(*) FROM api_keys WHERE username NOT IN ('@@ID@@-@@BASIC_ROLE@@','@@ID@@-@@STANDARD_ROLE@@','@@ID@@-@@PREMIUM_ROLE@@');" | psql_maas)
    [ "${other:-0}" -gt 0 ] && echo "  note: $other key(s) belong to non-persona users and were left alone"
    t_keys=$SECONDS

    step "Llama Stack (vector stores, files, agent responses, conversations, inference log)"
    lls=$(oc get pod -n @@PREFIX@@-agents -l app.kubernetes.io/instance=@@ID@@-llama-stack -o name 2>/dev/null | head -1)
    [ -z "$lls" ] && lls=$(oc get pod -n @@PREFIX@@-agents -o name | grep '/@@ID@@-llama-stack-' | head -1)
    oc exec -n @@PREFIX@@-agents "$lls" -- python3 -c '
import json, urllib.request as u
B = "http://localhost:8321/v1"
def call(m, p):
    return json.load(u.urlopen(u.Request(B + p, method=m)))
for kind in ("vector_stores", "files"):
    items = call("GET", "/%s?limit=100" % kind).get("data", [])
    for i in items: call("DELETE", "/%s/%s" % (kind, i["id"]))
    print("  deleted %d %s" % (len(items), kind.replace("_", " ")))
'
    echo "TRUNCATE agents_responses, conversation_items, conversation_messages, openai_conversations, inference_store;" | psql_lls \
      && echo "  cleared agent responses, conversations and inference log"
    lls_uid=$(oc get "$lls" -n @@PREFIX@@-agents -o jsonpath='{.metadata.uid}')
    oc delete "$lls" -n @@PREFIX@@-agents --wait=false | sed 's/^/  restarting /'

    step "Workbench (fresh notebooks, no checkpoints, kernels or saved layout)"
    if [ "$(oc get notebook @@ID@@-agent-lab -n @@PREFIX@@-dev -o jsonpath='{.metadata.annotations.kubeflow-resource-stopped}')" != "" ]; then
      oc annotate notebook @@ID@@-agent-lab -n @@PREFIX@@-dev kubeflow-resource-stopped- >/dev/null; echo "  was stopped; starting"
      oc wait --for=condition=Ready pod/@@ID@@-agent-lab-0 -n @@PREFIX@@-dev --timeout=300s >/dev/null 2>&1
    fi
    oc exec -n @@PREFIX@@-dev @@ID@@-agent-lab-0 -c @@ID@@-agent-lab -- bash -c 'cd /opt/app-root/src && rm -rf .ipynb_checkpoints .virtual_documents .jupyter/lab/workspaces .local/share/jupyter/runtime/* .ipython/profile_default/history.sqlite .local/share/Trash *.html *.txt openshell-lab 2>/dev/null; true'
    for nb in @@ID@@-agent-lab openshell-sandbox-lab; do
      oc cp "$DIR/04-dev/$nb.ipynb" @@PREFIX@@-dev/@@ID@@-agent-lab-0:/opt/app-root/src/$nb.ipynb -c @@ID@@-agent-lab \
        && echo "  $nb.ipynb replaced with the clean copy from git"
    done
    rm -f /tmp/@@ID@@-chargeback.csv
    for ns in @@PREFIX@@-@@BASIC_GROUP@@ @@PREFIX@@-dev; do  # playgrounds stay; a restart wipes their chat state (emptyDir)
      oc delete pod -n $ns -l app.kubernetes.io/instance=lsd-genai-playground --wait=false 2>/dev/null | grep -q deleted && echo "  restarted the playground in $ns (chat history cleared)"
    done
    if command -v openshell >/dev/null && openshell sandbox list 2>/dev/null | awk '$1=="@@ID@@-lab"{f=1} END{exit !f}'; then
      openshell sandbox delete @@ID@@-lab >/dev/null && echo "  deleted the OpenShell lab sandbox @@ID@@-lab"
    fi
    wb_uid=$(oc get pod @@ID@@-agent-lab-0 -n @@PREFIX@@-dev -o jsonpath='{.metadata.uid}')
    oc delete pod @@ID@@-agent-lab-0 -n @@PREFIX@@-dev --wait=false | sed 's/^/  restarting /'

    step "Persona logins (dashboard, workbench and CLI sessions)"
    n=$(oc get oauthaccesstokens -o json | jq -r '.items[] | select(.userName|test("^@@ID@@-(@@BASIC_ROLE@@|@@STANDARD_ROLE@@|@@PREMIUM_ROLE@@)$")) | .metadata.name' | xargs -n 50 oc delete oauthaccesstoken 2>/dev/null | grep -c deleted)
    echo "  revoked ${n:-0} session token(s)"

    step "Waiting for restarts and the token-budget window"
    new_ready() { # ns selector old-uid -> waits (max 5 min) for a Ready replacement pod
      local i; for i in $(seq 1 60); do
        oc get pod -n "$1" $2 -o json 2>/dev/null | jq -e --arg u "$3" '[(.items // [.])[] | select(.metadata.uid != $u and .metadata.deletionTimestamp == null)
          | select(any(.status.conditions[]?; .type=="Ready" and .status=="True"))] | length > 0' >/dev/null && return 0; sleep 5; done; return 1; }
    new_ready @@PREFIX@@-agents "-l app.kubernetes.io/instance=@@ID@@-llama-stack" "$lls_uid" && echo "  Llama Stack back" || echo "  Llama Stack not Ready yet (preflight will tell)"
    new_ready @@PREFIX@@-dev "@@ID@@-agent-lab-0" "$wb_uid" && echo "  workbench back" || echo "  workbench not Ready yet (preflight will tell)"
    left=$((65 - (SECONDS - t_keys))); [ $left -gt 0 ] && { echo "  ${left}s until every per-minute counter has reset"; sleep $left; }
    echo "  done in $((SECONDS - t0))s"

    step "Preflight"
    "$0" preflight
    echo -e "\nNext: log the browser tabs in again (pre-demo checklist in DEMO-SCRIPT.md)."
    ;;
  sandbox)
    q=${2:-"@@SANDBOX_QUESTION@@"}
    openshell sandbox exec @@ID@@-agent -- sh -c "cd /opt/app-root/src && python3 agent.py \"\$1\"" sh "$q" ;;
  sandbox-logs)
    openshell logs @@ID@@-agent --source sandbox -n "${2:-400}" | grep -E 'OCSF' | grep -E 'ALLOWED|DENIED' | grep -vE 'openshell|svc.cluster' | tail -"${3:-12}" ;;
  chargeback)
    THANOS=$(oc get route thanos-querier -n openshift-monitoring -o jsonpath='{.spec.host}') TOKEN=$(oc whoami -t) \
      RATES="$DIR/02-maas/rate-card.tsv" CSV=/tmp/@@ID@@-chargeback.csv python3 "$DIR/02-maas/chargeback.py" "${2:-1h}" ;;
  register-mcp)
    # The catalog (gen-ai-aa-mcp-servers) is one ConfigMap shared by every pack on the cluster. A merge patch adds or
    # updates only this pack's key. Don't use `oc apply` here, not even --server-side: kubectl hands entries written by
    # an earlier client-side apply to the new field manager and then drops the ones missing from this file.
    f="$DIR/03-agents/30-mcp-dashboard-registry.yaml"
    if oc get configmap gen-ai-aa-mcp-servers -n redhat-ods-applications >/dev/null 2>&1; then
      oc patch configmap gen-ai-aa-mcp-servers -n redhat-ods-applications --type merge \
        -p "$(oc create -f "$f" --dry-run=client -o json | jq -c '{data:.data}')"
    else oc create -f "$f"; fi
    echo "catalog entries: $(oc get configmap gen-ai-aa-mcp-servers -n redhat-ods-applications -o jsonpath='{.data}' | jq -r 'keys | join(", ")')" ;;
  unregister-mcp)
    if oc get configmap gen-ai-aa-mcp-servers -n redhat-ods-applications -o jsonpath='{.data}' | jq -e 'has("@@ID@@-data")' >/dev/null; then
      oc patch configmap gen-ai-aa-mcp-servers -n redhat-ods-applications --type json -p '[{"op":"remove","path":"/data/@@ID@@-data"}]'
    else echo "@@ID@@-data is not in the catalog"; fi ;;
  migrate-login)
    # Packs used to bring their own htpasswd provider named after the pack ("@@PREFIX@@"). Now one shared provider,
    # "@@LOGIN_PROVIDER@@", holds every pack's personas. OpenShift ties each User to the provider it first logged in
    # with, so the old Identity and User objects go (recreated at next login). Usernames, groups, projects, keys
    # and notebooks are keyed by name and stay; passwords stay the same. No-op when there is nothing to move.
    old=@@PREFIX@@ new=@@LOGIN_PROVIDER@@ users="@@ID@@-@@BASIC_ROLE@@ @@ID@@-@@STANDARD_ROLE@@ @@ID@@-@@PREMIUM_ROLE@@"
    [ "$old" = "$new" ] && { echo "pack provider and shared provider are both $new: nothing to migrate"; exit 0; }
    oc get oauth cluster -o json | jq -e --arg n "$new" '.spec.identityProviders[]? | select(.name==$n)' >/dev/null \
      || { echo "shared provider $new is not configured: platform/05-identity/oauth-idp-patch.md"; exit 1; }
    hp=$(oc get secret $new-htpasswd -n openshift-config -o jsonpath='{.data.htpasswd}' | base64 -d)
    for u in $users; do grep -q "^$u:" <<<"$hp" || { echo "$u is not in $new-htpasswd yet: run ./bootstrap-secrets.sh first"; exit 1; }; done
    idx=$(oc get oauth cluster -o json | jq --arg o "$old" '.spec.identityProviders // [] | map(.name) | index($o)')
    if [ "$idx" != null ]; then  # the "test" op makes the patch fail if the list changed under us
      oc patch oauth cluster --type json -p "[{\"op\":\"test\",\"path\":\"/spec/identityProviders/$idx/name\",\"value\":\"$old\"},{\"op\":\"remove\",\"path\":\"/spec/identityProviders/$idx\"}]" \
        && echo "removed login provider $old from oauth/cluster" || exit 1
    else echo "login provider $old: already gone"; fi
    for u in $users; do
      ids=$(oc get user "$u" -o jsonpath='{.identities[*]}' 2>/dev/null)
      case " $ids " in *" $old:"*)
        oc delete identity "$old:$u" --ignore-not-found >/dev/null; oc delete user "$u" >/dev/null
        echo "  $u: old identity $old:$u removed (next login creates $new:$u)" ;;
      *) echo "  $u: nothing to move" ;; esac
    done
    oc delete secret $old-htpasswd -n openshift-config --ignore-not-found | sed 's/^/  /'
    n=$(oc get oauthaccesstokens -o json | jq -r '.items[] | select(.userName|test("^@@ID@@-(@@BASIC_ROLE@@|@@STANDARD_ROLE@@|@@PREMIUM_ROLE@@)$")) | .metadata.name' | xargs -n 50 oc delete oauthaccesstoken 2>/dev/null | grep -c deleted)
    echo "  revoked ${n:-0} session token(s). The login page shows \"$new\" once oauth-openshift rolls out (oc get co authentication)." ;;
  playgrounds)
    # Same call the dashboard's "Create playground" makes, as the persona (MaaS models of their tier only).
    mkpg() { # persona namespace models...
      local u=$1 ns=$2; shift 2
      if [ "$(oc get llamastackdistribution lsd-genai-playground -n "$ns" -o jsonpath='{.status.phase}' 2>/dev/null)" = Ready ]; then
        echo "  $u: playground in $ns already Ready"; return; fi
      local t body; t=$(persona_token "$u") || return 1
      body=$(printf '%s\n' "$@" | jq -R '{model_name: ., model_source_type: "maas", model_type: "llm"}' | jq -sc '{models: ., enable_guardrails: false}')
      curl -sk -o /dev/null -w "  $u: create playground in $ns -> HTTP %{http_code}\n" -X POST -H "Authorization: Bearer $t" -H 'Content-Type: application/json' \
        "https://rh-ai.apps.aromerot.redhat-openshift.com/gen-ai/api/v1/lsd/install?namespace=$ns" -d "$body"
    }
    mkpg @@ID@@-@@BASIC_ROLE@@ @@PREFIX@@-@@BASIC_GROUP@@ granite-3-3-8b-instruct
    mkpg @@ID@@-@@STANDARD_ROLE@@ @@PREFIX@@-dev gpt-oss-20b granite-3-3-8b-instruct granite-4-0-h-tiny qwen3-coder-next-nvfp4
    for ns in @@PREFIX@@-@@BASIC_GROUP@@ @@PREFIX@@-dev; do
      oc wait llamastackdistribution/lsd-genai-playground -n $ns --for=jsonpath='{.status.phase}'=Ready --timeout=300s >/dev/null && echo "  $ns playground Ready"
    done ;;
  *) sed -n '2,22p' "$0" ;;
esac
