# Login provider shared by every pack (applied once per cluster to oauth/cluster, a shared object)

One HTPasswd provider, `@@LOGIN_PROVIDER@@`, holds every pack's personas, so the OpenShift login page shows a
single neutral button whatever demo is running. Each pack's `bootstrap-secrets.sh` adds only its own users to
the secret `@@LOGIN_PROVIDER@@-htpasswd`.

```bash
# Create an empty secret first if no pack has bootstrapped yet (OAuth rejects a provider whose secret is missing)
oc get secret @@LOGIN_PROVIDER@@-htpasswd -n openshift-config >/dev/null 2>&1 || {
  f=$(mktemp); oc create secret generic @@LOGIN_PROVIDER@@-htpasswd -n openshift-config --from-file=htpasswd="$f"
  oc label secret @@LOGIN_PROVIDER@@-htpasswd -n openshift-config app.kubernetes.io/part-of=@@PLATFORM@@; rm -f "$f"; }
oc get oauth cluster -o json | jq -e '.spec.identityProviders[]? | select(.name=="@@LOGIN_PROVIDER@@")' >/dev/null || \
oc patch oauth cluster --type json -p '[{"op":"add","path":"/spec/identityProviders/-","value":{"name":"@@LOGIN_PROVIDER@@","mappingMethod":"claim","type":"HTPasswd","htpasswd":{"fileData":{"name":"@@LOGIN_PROVIDER@@-htpasswd"}}}}]'
# The authentication operator rolls out new oauth-openshift pods (~2-3 min): oc get co authentication -w
```

Revert: remove the `@@LOGIN_PROVIDER@@` entry from `spec.identityProviders` and delete the secret (logs every
pack's personas out for good).

Passwords: `customers/<id>/.credentials` (gitignored, local only).

A pack that had its own provider before (named after its prefix) moves over once with
`./demo.sh migrate-login` (see that command).
