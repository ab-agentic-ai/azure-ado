# AChat on ESXi Kubernetes

The custom React client is packaged as `docker.io/ab-agentic-ai/achat-web` and served by nginx. Nginx proxies `/api/*` to the existing FastAPI service in `ai-platform-mcp`, so the browser does not need a separate API host or CORS exception. The Expo React Native app uses the same API directly and needs a device-reachable API URL configured in its Connection panel.

## Deployment path

1. Ensure the Azure DevOps Docker Hub service connection `dockerhub-ab-agentic-ai` can push `ab-agentic-ai/achat-web`, and the ESXi workers can pull the image (public repository or a Kubernetes image-pull Secret).
2. Ensure the `esxi-ado-mcp` service connection can update `achat-web` Deployment and Service in `ai-platform-mcp`. `k8s/ado-pipeline-rbac.yaml` grants the named-resource permissions. Apply it as a cluster administrator if the existing role does not yet include those names.
3. Push the frontend, Dockerfile, Kubernetes manifest and pipeline changes to `main`. The Azure pipeline builds/pushes an immutable AMD64 image, rolls out the API, then rolls out AChat. The LibreChat Deployment, database, and persistent files remain in the cluster for rollback.
4. After the AChat rollout is healthy, apply `k8s/cloudflared-quick-tunnel.yaml` from the control-plane host as a Kubernetes administrator. It changes the Quick Tunnel origin from LibreChat to `achat-web.ai-platform-mcp.svc.cluster.local:80`. Retrieve the newly assigned public Quick Tunnel URL from the tunnel pod logs. The old LibreChat service remains available internally for rollback.

### First web rollout

The pipeline role intentionally has no permission to create arbitrary Deployments or Services. If `achat-web` does not exist yet, the first pipeline attempt will publish the image and then fail at `Apply AChat web manifest` with `forbidden: cannot create`. Take the commit SHA shown in that run, then on the control-plane host with cluster-admin access apply the rendered manifest once:

```sh
sed 's|__IMAGE__|docker.io/ab-agentic-ai/achat-web:<commit-sha>|g' k8s/achat-web.yaml | kubectl apply -f -
```

Replace `<commit-sha>` with the exact SHA from the Azure run. The pipeline service account can update the two named resources on subsequent runs. Confirm that `kubectl -n ai-platform-mcp rollout status deployment/achat-web` succeeds before switching the tunnel.

The Quick Tunnel URL changes when cloudflared is recreated. A stable URL requires the account-managed Cloudflare Tunnel and public-hostname configuration.

## Rollback

Change the origin in `k8s/cloudflared-quick-tunnel.yaml` back to `http://librechat.ai-platform.svc.cluster.local:3080`, apply it from the control-plane host, and wait for the new tunnel URL. The existing LibreChat app and data are not deleted by the AChat rollout.

## Current product boundary

AChat currently provides the custom chat UI and its read-only ADO query route. It does not yet replace LibreChat's account database, admin approval workflow, password reset, marketplace sharing, or chat history. Keep the existing LibreChat deployment and persistent data until those account and data migration requirements are implemented and validated. Do not delete the old services or volumes as part of this cutover.
