#!/usr/bin/env python3
"""Recreate the Kubernetes Quick Tunnel and sync its URL into LibreChat."""

from __future__ import annotations

import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TUNNEL_MANIFEST = ROOT / "k8s" / "cloudflared-quick-tunnel.yaml"
APP_MANIFEST = ROOT / "k8s" / "librechat.yaml"
SSH_HOST = "k8s-control-plane"
NAMESPACE = "ai-platform"
TUNNEL_DEPLOYMENT = "achat-quick-tunnel"
APP_DEPLOYMENT = "librechat"
URL_PATTERN = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com")


def remote(*args: str, stdin: str | None = None) -> str:
    result = subprocess.run(
        ["ssh", "-o", "BatchMode=yes", SSH_HOST, *args],
        input=stdin,
        text=True,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(detail or f"Remote command failed: {' '.join(args)}")
    return result.stdout


def update_app_manifest(url: str) -> None:
    manifest = APP_MANIFEST.read_text()
    for name in ("DOMAIN_CLIENT", "DOMAIN_SERVER"):
        pattern = re.compile(
            rf"(?P<prefix>^\s+- name: {re.escape(name)}\s*\n\s+value: ).*$",
            re.MULTILINE,
        )
        manifest, count = pattern.subn(
            lambda match: f"{match.group('prefix')}{url}", manifest, count=1
        )
        if count != 1:
            raise RuntimeError(f"Expected exactly one {name} value in {APP_MANIFEST}")
    APP_MANIFEST.write_text(manifest)


def main() -> int:
    if not TUNNEL_MANIFEST.is_file():
        raise RuntimeError(f"Tunnel manifest not found: {TUNNEL_MANIFEST}")

    remote(
        "kubectl", "-n", NAMESPACE, "apply", "-f", "-",
        stdin=TUNNEL_MANIFEST.read_text(),
    )
    remote(
        "kubectl", "-n", NAMESPACE, "rollout", "restart",
        f"deployment/{TUNNEL_DEPLOYMENT}",
    )
    remote(
        "kubectl", "-n", NAMESPACE, "rollout", "status",
        f"deployment/{TUNNEL_DEPLOYMENT}", "--timeout=180s",
    )

    url: str | None = None
    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        logs = remote(
            "kubectl", "-n", NAMESPACE, "logs",
            f"deployment/{TUNNEL_DEPLOYMENT}", "--tail=100",
        )
        matches = URL_PATTERN.findall(logs)
        if matches:
            url = matches[-1]
            break
        time.sleep(3)
    if not url:
        raise RuntimeError("No trycloudflare.com URL appeared in the tunnel logs within 90 seconds.")

    update_app_manifest(url)
    remote(
        "kubectl", "-n", NAMESPACE, "set", "env",
        f"deployment/{APP_DEPLOYMENT}",
        f"DOMAIN_CLIENT={url}",
        f"DOMAIN_SERVER={url}",
        "SESSION_COOKIE_SECURE=true",
    )
    remote(
        "kubectl", "-n", NAMESPACE, "rollout", "status",
        f"deployment/{APP_DEPLOYMENT}", "--timeout=180s",
    )
    print(f"AChat Quick Tunnel is ready: {url}")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
        print(f"Tunnel redeployment failed: {exc}", file=sys.stderr)
        raise SystemExit(1)
