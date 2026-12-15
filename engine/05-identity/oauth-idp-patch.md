# Applied to oauth/cluster (shared object). Revert by removing the "@@PREFIX@@" entry from spec.identityProviders.
oc patch oauth cluster --type json -p '[{"op":"add","path":"/spec/identityProviders/-","value":{"name":"@@PREFIX@@","mappingMethod":"claim","type":"HTPasswd","htpasswd":{"fileData":{"name":"@@PREFIX@@-htpasswd"}}}}]'
# Passwords: 05-identity/.credentials (mode 600, local only)
