#!/usr/bin/env python3
"""Verify Dockerfile, docker-compose.yml and (optionally) the running API
container against the deploy hardening policy.

The static checks are intentionally conservative: Dockerfile comments are
ignored, privileged/host-namespace escapes are rejected, and when a container
ID is supplied the live container configuration is inspected as well.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import yaml


def _dockerfile_instructions(text: str) -> list[tuple[str, str]]:
    """Return (INSTRUCTION, value) pairs, ignoring comments and blank lines."""
    instructions: list[tuple[str, str]] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split(None, 1)
        instructions.append((parts[0].upper(), parts[1].strip() if len(parts) > 1 else ""))
    return instructions


def _is_non_root_user(value: str) -> bool:
    user = value.strip().split(":")[0]
    return bool(user) and user not in {"root", "0", "root:root"}


def _inspect_container(container_id: str) -> dict[str, Any]:
    docker = shutil.which("docker")
    if docker is None:
        return {}
    try:
        output = subprocess.run(  # noqa: S603 - fixed argv, no shell
            [docker, "inspect", container_id],
            check=True,
            capture_output=True,
            text=True,
            timeout=20,
        ).stdout
        data = json.loads(output)
    except (subprocess.SubprocessError, json.JSONDecodeError, FileNotFoundError):
        return {}
    return data[0] if isinstance(data, list) and data else {}


def verify_deploy_hardening(
    compose_path: Path = Path("docker-compose.yml"),
    dockerfile_path: Path = Path("Dockerfile"),
    container_id: str | None = None,
) -> dict[str, Any]:
    """Check runtime hardening controls in Compose, Dockerfile and live container."""
    compose = yaml.safe_load(compose_path.read_text(encoding="utf-8")) or {}
    instructions = _dockerfile_instructions(dockerfile_path.read_text(encoding="utf-8"))

    api = compose.get("services", {}).get("api", {})
    volumes = api.get("volumes", []) or []
    sec_opts = api.get("security_opt") or []
    backend_net = compose.get("networks", {}).get("backend", {})

    checks = {
        "dockerfile_non_root_user": any(
            name == "USER" and _is_non_root_user(value) for name, value in instructions
        ),
        "dockerfile_healthcheck": any(name == "HEALTHCHECK" for name, _ in instructions),
        "compose_api_read_only": api.get("read_only") is True,
        "compose_api_cap_drop_all": "ALL" in (api.get("cap_drop") or []),
        "compose_api_no_new_privileges": "no-new-privileges:true" in sec_opts,
        "compose_api_not_privileged": api.get("privileged") is not True,
        "compose_api_no_host_network": api.get("network_mode") != "host",
        "compose_api_no_host_pid": api.get("pid") != "host",
        "compose_api_no_docker_socket": not any("docker.sock" in str(v) for v in volumes),
        "compose_backend_internal_network": backend_net.get("internal") is True,
    }

    if container_id:
        inspect = _inspect_container(container_id)
        config = inspect.get("Config") or {}
        host = inspect.get("HostConfig") or {}
        checks.update(
            {
                "runtime_container_found": bool(inspect),
                "runtime_non_root_user": _is_non_root_user(str(config.get("User", ""))),
                "runtime_read_only_rootfs": host.get("ReadonlyRootfs") is True,
                "runtime_not_privileged": host.get("Privileged") is not True,
                "runtime_cap_drop_all": "ALL" in (host.get("CapDrop") or []),
            }
        )

    overall = all(checks.values())
    return {
        "overall_status": "PASS" if overall else "FAIL",
        "checks": checks,
        "runtime_inspected": bool(container_id),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify deploy hardening policy")
    parser.add_argument("--compose", type=Path, default=Path("docker-compose.yml"))
    parser.add_argument("--dockerfile", type=Path, default=Path("Dockerfile"))
    parser.add_argument(
        "--container-id",
        default=None,
        help="Optional running container ID; enables live runtime inspection.",
    )
    parser.add_argument("--out", type=Path, default=Path("reports/deploy/policy-check.json"))
    args = parser.parse_args()

    result = verify_deploy_hardening(
        compose_path=args.compose,
        dockerfile_path=args.dockerfile,
        container_id=args.container_id,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
