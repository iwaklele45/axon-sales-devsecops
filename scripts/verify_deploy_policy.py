#!/usr/bin/env python3
"""Verify Dockerfile and docker-compose.yml comply with deploy hardening policy."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml


def verify_deploy_hardening(
    compose_path: Path = Path("docker-compose.yml"),
    dockerfile_path: Path = Path("Dockerfile"),
) -> dict[str, Any]:
    """Check runtime hardening controls in Compose and Dockerfile."""
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8")) or {}
    dockerfile_text = dockerfile_path.read_text(encoding="utf-8")

    api = compose.get("services", {}).get("api", {})
    volumes = api.get("volumes", []) or []

    sec_opts = api.get("security_opt") or []
    backend_net = compose.get("networks", {}).get("backend", {})

    checks = {
        "dockerfile_non_root_user": (
            "USER 10001:10001" in dockerfile_text or "USER appuser" in dockerfile_text
        ),
        "dockerfile_healthcheck": "HEALTHCHECK" in dockerfile_text,
        "compose_api_read_only": api.get("read_only") is True,
        "compose_api_cap_drop_all": "ALL" in (api.get("cap_drop") or []),
        "compose_api_no_new_privileges": "no-new-privileges:true" in sec_opts,
        "compose_no_docker_socket": not any("docker.sock" in str(v) for v in volumes),
        "compose_backend_internal_network": backend_net.get("internal") is True,
    }

    overall = all(checks.values())
    return {
        "overall_status": "PASS" if overall else "FAIL",
        "checks": checks,
    }


def main() -> int:
    result = verify_deploy_hardening()
    out_path = Path("reports/deploy/policy-check.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
