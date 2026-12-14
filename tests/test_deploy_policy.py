"""Tests for the deploy hardening policy checks."""

from pathlib import Path

import scripts.verify_deploy_policy as deploy


def _write_files(
    tmp_path: Path, *, privileged: bool = False, host_network: bool = False
) -> tuple[Path, Path]:
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(
        f"""services:
  api:
    read_only: true
    cap_drop: [ALL]
    security_opt: ["no-new-privileges:true"]
    privileged: {str(privileged).lower()}
    network_mode: {'host' if host_network else 'bridge'}
networks:
  backend:
    internal: true
""",
        encoding="utf-8",
    )
    dockerfile = tmp_path / "Dockerfile"
    dockerfile.write_text(
        "FROM scratch\nUSER 10001:10001\nHEALTHCHECK CMD true\n", encoding="utf-8"
    )
    return compose, dockerfile


def test_compliant_stack_passes(tmp_path: Path) -> None:
    compose, dockerfile = _write_files(tmp_path)

    result = deploy.verify_deploy_hardening(compose, dockerfile)

    assert result["overall_status"] == "PASS"


def test_privileged_api_fails(tmp_path: Path) -> None:
    compose, dockerfile = _write_files(tmp_path, privileged=True)

    result = deploy.verify_deploy_hardening(compose, dockerfile)

    assert result["overall_status"] == "FAIL"
    assert result["checks"]["compose_api_not_privileged"] is False


def test_host_network_fails(tmp_path: Path) -> None:
    compose, dockerfile = _write_files(tmp_path, host_network=True)

    result = deploy.verify_deploy_hardening(compose, dockerfile)

    assert result["overall_status"] == "FAIL"
    assert result["checks"]["compose_api_no_host_network"] is False


def test_commented_user_directive_does_not_count(tmp_path: Path) -> None:
    compose, dockerfile = _write_files(tmp_path)
    dockerfile.write_text(
        "FROM scratch\n# USER 10001:10001\nHEALTHCHECK CMD true\n", encoding="utf-8"
    )

    result = deploy.verify_deploy_hardening(compose, dockerfile)

    assert result["overall_status"] == "FAIL"
    assert result["checks"]["dockerfile_non_root_user"] is False


def test_runtime_inspection_is_enforced(tmp_path: Path, monkeypatch) -> None:
    compose, dockerfile = _write_files(tmp_path)
    monkeypatch.setattr(
        deploy,
        "_inspect_container",
        lambda _cid: {
            "Config": {"User": "0"},
            "HostConfig": {"ReadonlyRootfs": False, "Privileged": True, "CapDrop": []},
        },
    )

    result = deploy.verify_deploy_hardening(compose, dockerfile, container_id="abc123")

    assert result["overall_status"] == "FAIL"
    assert result["checks"]["runtime_non_root_user"] is False
    assert result["checks"]["runtime_read_only_rootfs"] is False
    assert result["checks"]["runtime_not_privileged"] is False


def test_runtime_inspection_passes_for_hardened_container(tmp_path: Path, monkeypatch) -> None:
    compose, dockerfile = _write_files(tmp_path)
    monkeypatch.setattr(
        deploy,
        "_inspect_container",
        lambda _cid: {
            "Config": {"User": "10001:10001"},
            "HostConfig": {"ReadonlyRootfs": True, "Privileged": False, "CapDrop": ["ALL"]},
        },
    )

    result = deploy.verify_deploy_hardening(compose, dockerfile, container_id="abc123")

    assert result["overall_status"] == "PASS"
    assert result["runtime_inspected"] is True
