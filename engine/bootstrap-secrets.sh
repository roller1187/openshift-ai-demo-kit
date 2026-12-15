#!/usr/bin/env bash
# Create every Secret the demo needs, with freshly generated values. Nothing secret lives in git.
# Generated values are appended to 05-identity/.credentials (mode 600, git-ignored).
# Idempotent: existing Secrets are left untouched.
#
# Order: run after namespaces exist (02-maas/10-maas-postgres.yaml, 03-agents/00-namespaces.yaml)
#        and AFTER MaaS is healthy for the Llama Stack key (step 4).
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
CREDS="$DIR/05-identity/.credentials"
API=${API:-https://api.aromerot.redhat-openshift.com:6443}
G=${MAAS_URL:-https://maas.apps.aromerot.redhat-openshift.com}
LABEL=app.kubernetes.io/part-of=@@PREFIX@@
umask 077; touch "$CREDS"

exists() { oc get secret "$2" -n "$1" >/dev/null 2>&1; }
rand()   { openssl rand -base64 24 | tr -d '/+=' | cut -c1-${1:-16}; }
mk()     { # ns name --from-literal... ; labels the secret
  local ns=$1 name=$2; shift 2
  oc create secret generic "$name" -n "$ns" "$@" --dry-run=client -o yaml | oc label --local -f - $LABEL -o yaml | oc apply -f - >/dev/null
  echo "created $ns/$name"
}

# 1) Persona logins: this pack's users in the shared htpasswd provider "@@LOGIN_PROVIDER@@" (one secret for every
#    pack). Only missing users are added; a password already in .credentials is reused, other packs' lines stay.
SEC=@@LOGIN_PROVIDER@@-htpasswd; f=$(mktemp); added=0
exists openshift-config $SEC && oc get secret $SEC -n openshift-config -o jsonpath='{.data.htpasswd}' | base64 -d > "$f"
for u in @@ID@@-@@BASIC_ROLE@@ @@ID@@-@@STANDARD_ROLE@@ @@ID@@-@@PREMIUM_ROLE@@; do
  grep -q "^$u:" "$f" && continue
  p=$(awk -v u="$u" '$1==u{print $2; exit}' "$CREDS"); [ -n "$p" ] || { p=$(rand 16); echo "$u $p" >> "$CREDS"; }
  htpasswd -bB "$f" "$u" "$p" 2>/dev/null; added=$((added+1))
done
if [ $added -gt 0 ]; then
  oc create secret generic $SEC -n openshift-config --from-file=htpasswd="$f" --dry-run=client -o yaml \
    | oc label --local -f - app.kubernetes.io/part-of=@@PLATFORM@@ -o yaml | oc apply -f - >/dev/null
  echo "openshift-config/$SEC: added $added @@ID@@ persona(s)"
fi
rm -f "$f"
oc get oauth cluster -o json | jq -e '.spec.identityProviders[]? | select(.name=="@@LOGIN_PROVIDER@@")' >/dev/null \
  || echo "NOTE: login provider @@LOGIN_PROVIDER@@ is not in oauth/cluster yet: see platform/05-identity/oauth-idp-patch.md" >&2

# 2) MaaS API database (PostgreSQL in @@PLATFORM@@) + connection secret read by OpenShift AI
if ! exists @@PLATFORM@@ maas-postgres; then
  pw=$(openssl rand -hex 16); echo "maas-db @@PLATFORM_DB_USER@@ $pw" >> "$CREDS"
  mk @@PLATFORM@@ maas-postgres --from-literal=POSTGRESQL_USER=@@PLATFORM_DB_USER@@ --from-literal=POSTGRESQL_PASSWORD="$pw" --from-literal=POSTGRESQL_DATABASE=maas
  mk redhat-ods-applications maas-db-config \
    --from-literal=DB_CONNECTION_URL="postgresql://@@PLATFORM_DB_USER@@:${pw}@maas-postgres.@@PLATFORM@@.svc.cluster.local:5432/maas?sslmode=disable"
fi

# 3) Llama Stack state database
if ! exists @@PREFIX@@-agents llama-stack-postgres; then
  pw=$(openssl rand -hex 16); echo "llama-stack-db llamastack $pw" >> "$CREDS"
  mk @@PREFIX@@-agents llama-stack-postgres --from-literal=POSTGRESQL_USER=llamastack --from-literal=POSTGRESQL_PASSWORD="$pw" \
    --from-literal=POSTGRESQL_DATABASE=llamastack --from-literal=POSTGRES_PASSWORD="$pw"
fi

# 4) Platform MaaS key for Llama Stack (minted by the AI CoE persona, 90-day max; callers override per request)
if ! exists @@PREFIX@@-agents maas-api-key; then
  p=$(awk '$1=="@@ID@@-@@PREMIUM_ROLE@@"{print $2}' "$CREDS"); kc=$(mktemp)
  KUBECONFIG=$kc oc login "$API" -u @@ID@@-@@PREMIUM_ROLE@@ -p "$p" >/dev/null; t=$(KUBECONFIG=$kc oc whoami -t); rm -f "$kc"
  k=$(curl -s -X POST "$G/maas-api/v1/api-keys" -H "Authorization: Bearer $t" -H 'Content-Type: application/json' \
        -d '{"name":"@@PREFIX@@-llama-stack","expiresIn":"2160h"}' | jq -r .key)
  [ -n "$k" ] && [ "$k" != null ] || { echo "failed to mint MaaS key (is MaaS healthy?)" >&2; exit 1; }
  mk @@PREFIX@@-agents maas-api-key --from-literal=VLLM_API_TOKEN="$k"
fi
echo "done. credentials: $CREDS"
