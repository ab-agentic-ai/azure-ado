# ESXi and Kubernetes Migration --- Status Summary

**Status date:** 19 December 2026\
**Status:** In progress. Infrastructure, data services, and the ADO API
have been migrated. LibreChat application deployment, final synchronization
and cutover remain pending.

## 1. Executive summary

The self-hosted AI platform is being migrated from Docker Compose on an
Apple Silicon Mac Mini to Kubernetes on Ubuntu VMs hosted by VMware ESXi
8.0.

Completed so far: - ESXi host and three Ubuntu Kubernetes VMs
provisioned. - Kubernetes cluster v1.34.13 established. - Cilium
networking, local persistent storage, Metrics Server and Headlamp
installed. - MongoDB, PostgreSQL/pgvector and Meilisearch deployed in
Kubernetes and initially restored. - LibreChat persistent files copied
to worker02. - ADO MCP API built for AMD64, imported on worker02,
deployed and health-checked. - Cross-namespace access to the ADO MCP API
verified. - RAG API deployed in `ai-platform-data` and its pod is Running.

Not complete: - Stable Cloudflare hostname/tunnel routing and Ollama model
deployment. - Final database synchronization, validation and traffic cutover.

**Keep the Mac Mini source containers and volumes intact until target
validation and cutover are complete.**

## 2. Source and ESXi environment

### Source Mac Mini

  Item           Value
  -------------- ---------------------------------------------
  Hostname       `AB-MacMini.local`
  IP             `192.168.29.121`
  Project        `/Users/anandbabup/ab-agentic-ai/azure-ado`
  Runtime        Docker Compose
  Architecture   Apple Silicon / ARM64

Source containers recorded as still running: - `ado-mcp-api` -
`nammastudio-namma-studio-1` - `achat-quick-tunnel` -
`azure-ado-librechat-1` - `azure-ado-librechat-admin-panel-1` -
`azure-ado-cloudflared-librechat-1` - `azure-ado-librechat-rag-1` -
`azure-ado-librechat-mongodb-1` - `azure-ado-librechat-vectordb-1` -
`azure-ado-librechat-meilisearch-1` - `azure-ado-ollama-1`

### ESXi host

  Item                     Value
  ------------------------ -----------------------------
  Hypervisor               VMware ESXi 8.0
  Management IP            `192.168.29.196`
  Gateway                  `192.168.29.1`
  Kubernetes SSH gateway   `192.168.29.99`
  Guest OS                 Ubuntu Server 24.04.5 LTS
  Kubernetes               v1.34.13
  Runtime                  containerd 2.2.1
  CNI                      Cilium 1.20.6
  Pod CIDR                 `10.244.0.0/16`
  kube-proxy               Standard kube-proxy enabled

### Kubernetes VMs

  ------------------------------------------------------------------------------------------
  Node                  Role                vCPU           RAM          Disk Kubernetes IP
  --------------------- ---------- ------------- ------------- ------------- ---------------
  `k8s-control-plane`   Control                4          8 GB        100 GB `10.10.10.10`
                        plane                                                

  `k8s-worker-01`       Worker                 8         48 GB        500 GB `10.10.10.11`

  `k8s-worker-02`       Worker                 6         24 GB        200 GB `10.10.10.12`
  ------------------------------------------------------------------------------------------

`kubectl` is configured on the control-plane VM. From the Mac, commands
are run through SSH, for example:

``` bash
ssh cp@192.168.29.99 'kubectl get nodes'
```

Worker account: `worker`, UID/GID 1000. SSH key access is configured.
Worker `sudo` requires a password; use `ssh -t` for interactive sudo.

## 3. Kubernetes platform completed

### Namespaces

-   `ai-platform`
-   `ai-platform-data`
-   `ai-platform-mcp`

### Local storage

StorageClass `local-storage`: - Provisioner:
`kubernetes.io/no-provisioner` - Reclaim policy: `Retain` - Binding
mode: `WaitForFirstConsumer`

  ------------------------------------------------------------------------------------------------
  PV                              Capacity Local path                  Node affinity Access
  ---------------------- ----------------- --------------------------- ------------- -------------
  `local-pv-worker-01`             350 GiB `/data/k8s-local-storage`   worker01      RWO

  `local-pv-worker-02`             100 GiB `/data/k8s-local-storage`   worker02      RWO
  ------------------------------------------------------------------------------------------------

An existing PVC `mongodb-data` in `ai-platform-data` is Bound to the
worker02 PV and requests 50 GiB. MongoDB, PostgreSQL and Meilisearch use
separate subPaths within it. PVs use `Retain`; this is not a substitute
for backups.

### Platform utilities

-   Metrics Server v0.9.2 installed.
-   `kubectl top` works with `--kubelet-insecure-tls`.
-   Headlamp installed.
-   Headlamp access was established through:

``` bash
ssh -N -L 8080:127.0.0.1:8080 cp@192.168.29.99
```

Then browse to `http://localhost:8080`.

## 4. Data services migrated

These services were deployed in `ai-platform-data` and were healthy at
the last recorded verification.

### MongoDB

-   Version 8.0.20.
-   `LibreChat` database restored.
-   Recorded counts: users 5, conversations 11, messages 42, agents 4.
-   Source MongoDB remains running.
-   Final sync/dump is still required at cutover.

### PostgreSQL / pgvector

-   pgvector image 0.8.0; PostgreSQL 15.14.
-   Database `librechat_rag` restored.
-   Target deployment healthy.
-   Source remains running; final sync/dump required at cutover.

### Meilisearch

-   Version 1.35.1.
-   Target deployment healthy.
-   Initial source inspection found no indexes/documents to migrate.

Kubernetes Secrets created: - `postgresql-credentials` in
`ai-platform-data` - `meilisearch-credentials` in `ai-platform-data`

Never expose credential values in manifests, chat or logs.

## 5. LibreChat files and configuration

LibreChat persistent data, uploads, images and logs were copied to
worker02. Target ownership was set to UID/GID `1000:1000`.

-   `librechat.yaml` is stored in Secret `librechat-config` in
    `ai-platform`.
-   A temporary ConfigMap holding this configuration was deleted after
    Secret creation.
-   The configuration contains custom endpoint API keys; do not display
    them.
-   Transfer pod `librechat-volume-transfer` remains Running in
    `ai-platform-data` on worker02. Do not remove it until
    transfer-dependent work and verification are complete.

Deployed/configured in Kubernetes: - LibreChat - RAG API - Admin panel -
Temporary Cloudflare Quick Tunnel. Still pending: stable hostname/tunnel
routing and model deployment.

Source Compose references: - LibreChat:
`ab-agentic-ai/librechat-composer:v0.8.9`, port 3080. - RAG API:
`registry.librechat.ai/librechat-ai/librechat-rag-api-dev-lite:latest`,
port 8000. - Admin panel:
`registry.librechat.ai/librechat-ai/librechat-admin-panel:latest`, port
3000. - Cloudflared uses a token-file configuration.

RAG API connects to PostgreSQL/pgvector database `librechat_rag`, user
`librechat`. The password must be supplied through a Kubernetes Secret.
Cloudflare token must also be stored securely.

**Code Interpreter warning:** Do not assume
`LIBRECHAT_CODE_BASEURL=http://api:3112` refers to ADO MCP API. Inspect
`docker-compose.code-interpreter.yml` and `librechat.yaml`; Code
Interpreter may be a separate service. ADO MCP API is port 8000.

## 6. ADO MCP API migration

### AMD64 image build and import

The Mac Mini is ARM64 and the Kubernetes workers are AMD64. The image
was built explicitly for AMD64:

``` bash
docker buildx build --platform linux/amd64 -t ab-agentic-ai/ado-mcp-api:k8s --load ./backend
docker save ab-agentic-ai/ado-mcp-api:k8s | gzip > /tmp/ado-mcp-api-k8s.tar.gz
```

The archive was transferred through the control plane to worker02 and
imported:

``` bash
sudo ctr -n k8s.io images import /tmp/ado-mcp-api-k8s.tar.gz
```

Recorded image: - `docker.io/ab-agentic-ai/ado-mcp-api:k8s` -
`linux/amd64` - Approx. 190.9 MiB - Digest:
`sha256:9badc8e93aa24a47ad47ff8bd6f58981d4ea0dbd18c428d5a7ed4814da79a488`

The compressed archive was about 190 MB. Its removal has not been
confirmed; retain until no longer needed.

### Kubernetes deployment and service

-   Namespace: `ai-platform-mcp`
-   Deployment: `ado-mcp-api`
-   Replicas: 1
-   Scheduled to worker02 using nodeSelector
-   Container/service port: 8000
-   Service type: ClusterIP
-   Last recorded pod IP: `10.244.4.49`
-   Last recorded ClusterIP: `10.98.67.218`

Application command:

``` bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

Verified: - Pod reached `1/1 Running`. - Health endpoint returned HTTP
200 with `{"status":"ok"}`. - Cross-namespace request from `ai-platform`
to
`http://ado-mcp-api.ai-platform-mcp.svc.cluster.local:8000/api/health`
returned HTTP 200. - Deployment rollout after setting `HOME=/tmp`
succeeded.

### ADO MCP persistent data

Worker02 paths: - `/data/k8s-local-storage/ado-mcp-api/azure` -
`/data/k8s-local-storage/ado-mcp-api/secrets`

Deployment mounts: - `/azure-cli-config` read-only - `/data` read-write

Three files transferred into the target secrets directory: -
`cloudflare-tunnel-token` --- 185 bytes, mode 600 -
`devops-agent-memory.sqlite3` --- 28,672 bytes, mode 644 -
`librechat-url.txt` --- 57 bytes, mode 600

Target secrets directory owner is worker UID/GID 1000, mode 700. macOS
AppleDouble `._*` files were removed. Source files remain on the Mac
Mini.

Azure CLI configuration was initially copied from the Mac Mini `~/.azure`
directory. The current deployment no longer mounts or uses that configuration;
the ADO API uses per-request user credentials.

### ADO deployment environment

Recorded non-secret environment values:

``` text
AZURE_CONFIG_DIR=/tmp/azure-config
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
ADO_ORGANIZATION=ab-org
OLLAMA_BASE_URL=http://ollama:11434/v1
OLLAMA_MODEL=qwen3.5:9b
HOME=/tmp
```

`ADO_DEFAULT_PROJECT` was empty in source `.env` and was not set.

The process runs as UID/GID 1000. `/home/appuser` is owned by UID 10001
and is not writable by that process. Azure DevOps CLI extension
initially failed to create its cache there. Setting `HOME=/tmp` resolved
the cache directory permission issue; rollout succeeded.

### Current ADO authentication finding

`az account show` worked inside the container, but Azure DevOps CLI
token acquisition failed. An access-token request returned
`AADSTS9002313`. The Mac CLI identity was confirmed as: - Tenant:
`5a5937ec-7105-48e3-8be3-9cef6f05261c` - Subscription:
`cf050521-005c-49d0-8b8f-3223c627024b` - User:
`sanjaychavan1894@gmail.com`

Do not solve this by putting a shared user's token or credentials in the
Kubernetes deployment. The product design is per-user authentication.

## 7. ADO MCP per-user authentication --- implemented

Microsoft SSO is not enabled for the product. The agreed interim
approach is **manual OAuth access-token entry by each user in the UI**.

Current behavior: - `backend/app/ado.py` supports PAT via Basic auth and
per-request OAuth Bearer credentials. - `/api/chat` accepts a Bearer token
through the Authorization header and forwards it only for that request. - The
frontend includes per-user OAuth token state and clears it after a request. -
CORS allows `Authorization`. The updated AMD64 image is deployed and healthy.

Users must provide their own Azure DevOps PAT or OAuth token. Tokens are not
shared through Kubernetes environment variables or Secrets. Confirm token
audience, scopes/permissions and expiry when troubleshooting authorization.

## 8. Ollama model deployment

Ollama is deployed as a Kubernetes Deployment and ClusterIP Service in
`ai-platform-mcp`, pinned to worker01. Model blobs persist on
`/data/k8s-local-storage/ollama-models`. Runtime settings use an 8K context,
one parallel request, one loaded model, and no Ollama cloud access. Worker01
has 8 vCPU and 48 GB RAM with no GPU; CPU inference is expected to be slower
than GPU inference.

The installed models are `qwen3.5:4b` and `qwen3.5:9b`. The ADO API defaults
to `qwen3.5:4b` and accepts either model through its Qwen endpoint.
LibreChat exposes both models and defaults new chats to **Qwen3.5 4B**; select
**Qwen3.5 9B** for the larger model. See `k8s/ollama.yaml`.
and tested. Ensure the Service DNS name and namespace work from
`ai-platform-mcp`.

## 9. Project transfer

Project path on source:

``` text
/Users/anandbabup/ab-agentic-ai/azure-ado
```

Transferred/staged project contents include `.env`, `.env.example`,
`.secrets`, backend and frontend source, Docker/Compose files,
`librechat.yaml`, scripts, VSIX and VS Code extension assets.

Recorded checks: - Source project approx. 392 MB. - Staged control-plane
size approx. 402 MB. - 24,630 regular files and 18 symlinks. - Symlink
targets matched. - rsync checksum dry-run reported 0 files needing
transfer; total size approx. 319,704,167 bytes.

Protect `.env` and `.secrets`; never paste their values into chat or
commit them to source control.

## 10. Remaining work tracker

### Ollama

1.  Confirm exact intended model tag and decide whether to retain 1.7B
    initially.
2.  Configure worker01 persistent model storage.
3.  Deploy Ollama and Service.
4.  Verify connectivity from ADO MCP namespace.
5.  Test inference and resource consumption.

### LibreChat stack

1.  Inspect Compose files and `librechat.yaml`. **Complete.**
2.  Identify Code Interpreter service and dependencies. **Pending.**
3.  Create app runtime, PostgreSQL and admin-session Kubernetes Secrets.
    **Complete.**
4.  Deploy RAG API. **Complete.**
5.  Deploy LibreChat. **Complete.**
6.  Deploy admin panel. **Complete; local-only.**
7.  Deploy Cloudflare tunnel. **Temporary Quick Tunnel complete; stable
    hostname route pending.**
8.  Verify service connectivity, health checks, external access and login.
    **Initial checks complete; continue functional validation.**

### Final synchronization and cutover

1.  Schedule a maintenance window.
2.  Quiesce source database writes at cutover.
3.  Perform final MongoDB and PostgreSQL synchronization.
4.  Verify record counts and application behavior.
5.  Verify uploads, images, logs and persistent files.
6.  Verify external tunnel/domain access.
7.  Switch traffic only after target validation.
8.  Keep source containers and volumes intact through an observation
    period.
9.  Only then plan source shutdown and cleanup.

### Cleanup and operational readiness

-   Remove transfer pod only after all dependent transfers and
    validation.
-   Remove temporary image archives only after target images are
    verified.
-   Review unused resources and manifests.
-   Document backup/restore and recovery.
-   Confirm PV reclaim and backup policies before deleting PVCs, PVs or
    source data.

## 11. Operational safeguards

-   Mac Mini remains the source of truth until cutover.
-   Do not stop/remove source containers or volumes prematurely.
-   Never expose PATs, OAuth tokens, passwords, JWT secrets, API keys or
    Cloudflare tokens.
-   Do not configure a shared Azure DevOps identity for user requests.
-   Local PV data is node-bound; schedule workloads to the PV's node.
-   `Retain` is not a backup.
-   Do not assume Code Interpreter and ADO MCP are the same service.
-   Work one checkpoint at a time and wait for command output before
    proceeding.

## 12. Last stopping point / resume instructions

The user paused work to shut down the ESXi server and continue later.

This section records the earlier resume point. It is superseded by the
implementation and deployment recorded below.

## 13. Resume update — 19 December 2026

- SSH access was restored using the `k8s-control-plane`, `k8s-worker-01`,
  and `k8s-worker-02` aliases. Both worker aliases route through the
  control plane with `ProxyJump`.
- Live inventory confirmed all three nodes Ready on Kubernetes v1.34.13.
  The MongoDB, PostgreSQL, Meilisearch and ADO MCP workloads were Running;
  Ollama and the LibreChat application workloads were not yet deployed.
- Worker01 has approximately 45 GiB available RAM, no swap, and 373 GiB
  available on `/data`; its 350 GiB local PV remains Available. No model
  has been downloaded or deployed to the cluster.
- At that point the user had deferred model setup and named `qwen3.5:9b` for
  later consideration. This was superseded by the deployment update in
  section 15.
- Per-user PAT/OAuth Bearer support is implemented in the ADO API image.
  The API accepts a per-request OAuth token through the Authorization
  header and preserves PAT support. The separate React frontend change
  is local only and is not yet deployed as part of the LibreChat stack.
- Docker Desktop's outer app launcher is incomplete, but its embedded
  `Docker Desktop.app` executable was launched directly. Docker Engine
  29.7.2 is now responding on the Mac and the source Compose containers
  are running.
- The updated ADO API image was built for `linux/amd64` as
  `ab-agentic-ai/ado-mcp-api:k8s-ado-bearer`, transferred to worker02,
  imported into containerd, and rolled out. The deployment is 1/1 Ready
  on the new image. `/api/health` returned `{"status":"ok"}` and CORS
  preflight confirmed `Authorization` is allowed. The unused Azure CLI
  config environment variable and volume mount were removed from the
  deployment.

**Next:** validate the deployed app, complete final database synchronization,
and configure a stable Cloudflare hostname.

## 14. Migration continuation — 19 December 2026

- The user confirmed successful `ctr -n k8s.io images import` of
  `docker.io/ab-agentic-ai/ado-mcp-api:k8s-ado-bearer`; the API pod remains
  1/1 Ready.
- Deployed resources from `k8s/rag-api.yaml` into `ai-platform-data`. The
  Deployment reuses the existing PostgreSQL credential Secret and connects
  to PostgreSQL in the same namespace. Verified pod `1/1 Running`, service
  endpoint populated, and startup logs show database DDL checks completed.
- Built LibreChat locally for `linux/amd64` as
  `ab-agentic-ai/librechat-composer:v0.8.9-amd64` (about 1.02 GB). Docker
  Desktop's QEMU failed when the Dockerfile preloaded jemalloc and executed
  the target-only `uv` binary. The build script now moves the jemalloc preload
  to runtime and skips only that target binary's build-time version check;
  `uv` remains in the final image.
- Transferred the compressed image archive to worker02. Local and remote
  SHA-256 both equal
  `a6946380e2feeb44cf0bf68fedc5f18ccc8e5ab7728f9418b64625464c21898a`.
- Imported `ab-agentic-ai/librechat-composer:v0.8.9-amd64` into worker02's
  `k8s.io` containerd namespace. The worker confirmed the import.
- Added and deployed `k8s/librechat.yaml` for the app Deployment, ClusterIP
  service, and ADO service alias. Created namespace-local runtime and
  Meilisearch Secrets without displaying their values.
- LibreChat starts successfully on worker02. Added
  `k8s/mongodb-service.yaml` because MongoDB's existing pod had no Service;
  the service now resolves to the existing MongoDB pod. LibreChat is 1/1
  Running, `/health` returns HTTP 200, startup logs confirm RAG API
  connectivity, and an in-pod request to ADO API `/api/health` returns 200.
- A local-only SSH port-forward is running from the Mac on port 13080 to
  LibreChat. Open `http://localhost:13080` while that process remains active.
- The RAG API is running in `ai-platform-data`.
- Deployed the admin panel from
  `registry.librechat.ai/librechat-ai/librechat-admin-panel:latest` using a
  namespace-local session Secret. Its pod is `1/1 Running`; logs report the
  server listening on port 3000.
- A local-only SSH port-forward is running from the Mac on port 13000 to the
  admin panel. Open `http://localhost:13000` while that process remains active.
- A Cloudflare Quick Tunnel is active
  at `https://bathrooms-vids-recognised-committed.trycloudflare.com`; direct
  HTTP check returned 200. This generated hostname is temporary and can change
  when the tunnel pod is recreated.
- LibreChat's public client/server URLs now use the generated HTTPS hostname
  and secure session cookies are enabled. After a Quick Tunnel URL changes,
  run `python3 scripts/redeploy_k8s_quick_tunnel.py`. It recreates the tunnel,
  reads its URL from the logs, updates LibreChat's client/server URL settings,
  enables secure cookies, and waits for the app rollout. The helper was added
  but not run, preserving the current URL.
- The Qwen and DevOps model routes are configured in LibreChat. At this point
  Ollama was intentionally not deployed; section 15 records its later setup.
  Logs show a successful sign-in; the public UI returned HTTP 200. The admin
  panel remains local-only.
- Next: finish app and database validation, configure a stable Cloudflare
  hostname/tunnel route, and plan the final traffic cutover.

## 15. Qwen3.5 9B deployment — 19 December 2026

- Added `k8s/ollama.yaml` and deployed Ollama on worker01 with persistent model
  storage at `/data/k8s-local-storage/ollama-models`, 8K context, one parallel
  request, and a 32 GiB memory limit.
- Pulled `qwen3.5:9b` successfully. Ollama reports the model at 6.6 GB.
- Updated the ADO API Deployment to use `OLLAMA_MODEL=qwen3.5:9b`; its rollout
  completed successfully.
- Updated the `librechat-config` Secret from `librechat.yaml` and restarted
  LibreChat so the Qwen3.5 9B option is available after refresh/sign-in.
- LibreChat and ADO API rollouts both completed successfully. The model is
  stored on worker01; it is not downloaded into each application pod.

## 16. Qwen3.5 response latency improvement — 19 December 2026

- Qwen3.5 9B was taking several minutes on worker01's 8-core CPU because its
  chat path spent time in the model's thinking output. A direct Ollama CLI
  call with `--think=false` completed a one-word response promptly.
- Updated `backend/app/main.py` so the Qwen proxy uses Ollama's native
  `/api/chat` endpoint with `think: false`, then translates the stream into
  LibreChat's expected OpenAI-compatible SSE format. Requests are capped at
  2,048 generated tokens by default, while honoring an explicit UI token cap.
- Rolled out the updated source through the `ado-api-qwen-fast` ConfigMap
  mounted over `/app/app/main.py`; the ADO API rollout completed.
- Verified the live Qwen proxy stream: HTTP 200, first token in 2.35 seconds,
  complete response in 2.51 seconds for a one-word prompt. Longer code output
  still takes longer because this worker has no GPU.

## 17. Faster default model — 19 December 2026

- Pulled `qwen3.5:4b` to the same persistent model volume; Ollama now has both
  4B (3.3 GB) and 9B (6.6 GB) available.
- Updated the Qwen API to accept the requested model from the configured
  allowlist. Set `OLLAMA_MODEL=qwen3.5:4b` and
  `OLLAMA_ALLOWED_MODELS=qwen3.5:4b,qwen3.5:9b`; the DevOps agent also uses
  the 4B model for intent routing.
- Updated the shared LibreChat configuration so new chats default to Qwen3.5
  4B while Qwen3.5 9B remains selectable. Restarted LibreChat and ADO API.
- Verified a short streamed 4B response through the live API: HTTP 200, first
  token at 8.73 seconds (cold load), complete response at 8.82 seconds. A
  warm model should avoid the cold-load delay; longer responses still depend
  on the worker's CPU throughput.

## 18. Custom AChat client rollout preparation — 20 December 2026

- Added a Tahoe-inspired React web client container (`frontend/Dockerfile`),
  an in-cluster `/api` proxy, and the `k8s/achat-web.yaml` Deployment/Service.
- Extended `azure-pipelines.yml` to build/push the AMD64 web image and roll it
  out after the existing ADO API stage. Extended the named-resource RBAC for
  the AChat Deployment and Service.
- Updated the Cloudflare Quick Tunnel manifest to target AChat. The existing
  LibreChat Deployment and data volumes are retained for rollback.
- Added a React Native Expo client under `mobile/`, using the same ADO API.
- Not deployed from this workstation: SSH to the configured control-plane
  host `192.168.29.99` timed out, and Docker CLI is unavailable here. The
  pipeline and tunnel manifest therefore still need to be applied through
  their authorized ESXi/Azure DevOps paths.
- AChat does not yet replace LibreChat's account approvals, password reset,
  Marketplace access controls, or chat history. Keep LibreChat as the active
  user service until these features are migrated and verified.

## 19. AChat cutover and Kubernetes cleanup — 20 December 2026

- Deployed the updated AChat React UI to `ai-platform-mcp/achat-web` and
  confirmed both replicas are ready. The Cloudflare Quick Tunnel targets the
  AChat Service. The current hostname is temporary and is available from the
  tunnel pod logs.
- Removed the old LibreChat application and admin-panel Deployments/Services
  from the active UI path. Also removed the orphaned `librechat-admin-panel`
  Service and the idle `librechat-volume-transfer` pod.
- Kept the old MongoDB, PostgreSQL, Meilisearch, RAG workloads, credentials,
  PVC, and persistent files. The 100 GiB PVC uses a `Retain` local PV and its
  node path is shared with other data; broad deletion or clearing the PV path
  was not performed.
- `docs/achat-kubernetes-cutover.md` and the README now describe the current
  AChat deployment and retained legacy data accurately.
- The UI is currently served from nginx plus ConfigMaps. A pipeline rollout
  should replace this bootstrap with the versioned container image.
