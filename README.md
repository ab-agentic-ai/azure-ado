# AChat DevOps Agent

AChat is a custom React chat client for a read-only Azure DevOps assistant. It
runs in the ESXi Kubernetes cluster with a FastAPI ADO adapter and Ollama. A
React Native Expo client is in `mobile/`.

## Kubernetes deployment

The active services are in `ai-platform-mcp`:

- `achat-web`: React UI, served by nginx and proxied to the API.
- `ado-mcp-api`: read-only Azure DevOps integration.
- `ollama`: local model endpoint.

Cloudflare Quick Tunnel runs in `ai-platform` and routes to AChat. Quick Tunnel
hostnames are temporary and change when the tunnel restarts. See
[the deployment and cleanup notes](docs/achat-kubernetes-cutover.md).

The old LibreChat web and admin workloads and Services have been removed. Its
MongoDB, PostgreSQL, Meilisearch, RAG resources, credentials, and PVC are still
retained in `ai-platform-data` pending an explicit data cleanup decision. The
local PV uses a `Retain` policy and shares a node path with other app data.

## ADO coverage

DevOps-Agent can inspect organization projects, project teams and members,
repositories, branches, pull requests, repository policies, pipeline settings,
definitions and recent runs, work items, areas and iterations, test plans and
runs, feeds and package metadata, agent pools, environments, variable-group
metadata, and project permissions/groups where the PAT permits access.

The backend selects only fixed, read-only ADO operations. It does not run
arbitrary commands, modify ADO, return variable values or credentials, or
bypass the caller's permissions. Results can be limited by PAT scopes, project
membership, ADO API support, and service quotas. An empty response means no
matching data was visible in the requested scope.

Qwen interprets requests and can retain limited, sanitized preference/topic
memory in the API's local SQLite store. It does not train model weights or
persist prompts, ADO results, passwords, PATs, or API keys in that memory.
Never paste credentials into chat.

## Local development

Build the frontend:

```sh
cd frontend
npm ci
npm run build
```

The Azure pipeline builds an AMD64 web image and deploys the API and AChat to
the private cluster through a self-hosted agent. See `azure-pipelines.yml` and
`k8s/ado-pipeline-rbac.yaml`. Protect the pipeline and its service connections.

The Expo mobile project is documented in [mobile/README.md](mobile/README.md).

## API routes

- `GET /api/health` — service health.
- `POST /api/chat` — legacy JSON chat endpoint.
- `GET /v1/models` and `POST /v1/chat/completions` — OpenAI-compatible routes
  used by AChat and internal clients.

Use a least-privilege Azure DevOps PAT. The user provides their own credential
when connecting; do not commit credentials to the repository or place them in
frontend code.
