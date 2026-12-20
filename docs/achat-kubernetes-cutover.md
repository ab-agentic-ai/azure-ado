# AChat on ESXi Kubernetes

AChat is the active web UI. The Cloudflare Quick Tunnel routes to
`http://achat-web.ai-platform-mcp.svc.cluster.local:80`. The UI is served by
nginx in the `ai-platform-mcp` namespace, which proxies `/api/*` to the
read-only ADO API in the same namespace. Ollama is also in `ai-platform-mcp`.

## Current deployment

- `ai-platform-mcp/achat-web`: 2 replicas, ClusterIP service, currently
  bootstrapped from nginx plus UI ConfigMaps.
- `ai-platform-mcp/ado-mcp-api`: read-only Azure DevOps API.
- `ai-platform-mcp/ollama`: local model service.
- `ai-platform/achat-quick-tunnel`: Cloudflare Quick Tunnel. Its public URL is
  temporary and changes when the tunnel pod restarts.
- The old LibreChat web and admin workloads and their old Services have been
  removed. A leftover orphaned admin Service and one-off volume-transfer pod
  were also removed.

The old LibreChat data namespace remains for now: MongoDB, PostgreSQL, Meilisearch,
RAG, credentials, and the 100 GiB PVC are still present. They were retained
because deleting them would permanently remove user data and application state.
The PVC uses a `Retain` local PV at `/data/k8s-local-storage`; do not remove or
clear that path as general cleanup because it contains other application data.

## Build and deploy

The Azure pipeline builds the AMD64 web image and deploys the API and AChat
resources. The pipeline service account is limited to named resources in
`ai-platform-mcp`. Run the pipeline from the protected `main` branch after
reviewing the changes. The live bootstrap currently uses ConfigMaps, so the
pipeline should be run to replace it with the versioned web image.

The Expo React Native client is in `mobile/` and uses the same API. For a
device build, set its API URL to a device-reachable endpoint; the in-cluster
service DNS name is not reachable from a phone.

## Rollback and cleanup

The old LibreChat web/admin services have already been removed. Do not restore
them by changing the tunnel origin unless intentionally rolling back. The old
database and search stack has not been deleted. Before removing it, identify
which records are still needed, export any wanted data, and take a verified
backup. PVC deletion or clearing its local PV directory is destructive.
