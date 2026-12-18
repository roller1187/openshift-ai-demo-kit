# Applied to datasciencecluster.datasciencecluster.opendatahub.io/default-dsc (shared cluster object; not labeled)
oc patch datasciencecluster.datasciencecluster.opendatahub.io/default-dsc --type merge -p '{"spec":{"components":{"llamastackoperator":{"managementState":"Managed"}}}}'
# Revert: set managementState back to Removed

# maas-controller starves at the shipped 512Mi/500m on this cluster (cluster-wide informers) -> liveness kills
oc set resources deploy/maas-controller -n redhat-ods-applications -c manager --limits=cpu=2,memory=2Gi --requests=cpu=200m,memory=512Mi

# Dashboard feature flags for MaaS / Gen AI studio (shared object)
oc patch odhdashboardconfig odh-dashboard-config -n redhat-ods-applications --type merge -p '{"spec":{"dashboardConfig":{"modelAsService":true,"maasAuthPolicies":true,"genAiStudio":true,"vLLMDeploymentOnMaaS":true}}}'
oc label ns redhat-ods-applications maas.opendatahub.io/gateway-access=true   # maas-api route must attach to maas-default-gateway
oc rollout restart deploy/llmisvc-controller-manager -n redhat-ods-applications   # stale AuthPolicy CRD discovery after RHCL install

# --- RHOAI 3.5.6 upgrade (aromerot, 2026-12-18) ---
# stable-3.4 -> stable-3.5. The upgrade gate (odh-upgrade-acks ConfigMap in redhat-ods-operator) cleared on its own.
# The upgrade resets operator-managed resources: re-apply the maas-controller limits above (it OOMKills at 512Mi).
# Condition renamed: ModelsAsServiceReady -> ModelsAsAServiceReady (demo.sh preflight accepts both).
# Deprecated, still honored through 3.6: spec.components.kserve.modelsAsService -> spec.components.aigateway.modelsAsAService.
# Llama Stack -> OGX migration is still TODO; LlamaStackDistributions keep running under llamastackoperator for now.

# Extra components enabled for the dashboard menus (Develop & train, AI hub):
oc patch datasciencecluster default-dsc --type merge -p '{"spec":{"components":{"mlflowoperator":{"managementState":"Managed"},"feastoperator":{"managementState":"Managed"},"trainer":{"managementState":"Managed"},"mcplifecycleoperator":{"managementState":"Managed"}}}}'
oc set resources deploy/opendatahub-feast-operator -n redhat-ods-applications -c manager --limits=cpu=1,memory=2Gi --requests=cpu=50m,memory=256Mi   # OOMKills at 512Mi
# trainer needs the Job Set Operator (redhat-operators/job-set, OwnNamespace in openshift-jobset-operator) + JobSetOperator "cluster"
# MLflow tracking server: cluster-scoped MLflow named "mlflow" (SQLite + file artifacts on a 10Gi gp3 PVC)
oc patch odhdashboardconfig odh-dashboard-config -n redhat-ods-applications --type merge -p '{"spec":{"dashboardConfig":{"autorag":true,"promptManagement":true,"mcpCatalog":true,"mcpRegistry":true,"agentsCatalog":true,"agentConfigManagement":true,"agentOps":true,"automl":true,"trainingJobs":true,"featureStoreAdmin":true,"disableFeatureStore":false,"disableLMEval":false}}}'
