"""Tests for the security gate evaluator and time-bound waiver handling."""

import datetime as dt
import json
from pathlib import Path

from scripts.evaluate_gate import evaluate

POLICY_PATH = Path("policy/security-gate.yaml")


def _write_artifacts(
    tmp_path: Path,
    *,
    bandit_results: list[dict] | None = None,
    vulns: list[dict] | None = None,
    junit_failures: int = 0,
    trivy_results: list[dict] | None = None,
    zap_alerts: list[dict] | None = None,
    deploy_status: str = "PASS",
    write_trivy: bool = True,
    write_dast: bool = True,
) -> tuple[Path, Path]:
    reports = tmp_path / "reports"
    for sub in ("sast", "sca", "image", "test", "dast", "deploy", "lint", "secret"):
        (reports / sub).mkdir(parents=True)

    (reports / "sast" / "bandit.json").write_text(
        json.dumps({"results": bandit_results or []}), encoding="utf-8"
    )
    (reports / "sca" / "pip-audit.json").write_text(
        json.dumps(
            {"dependencies": [{"name": "pkg", "version": "1.0.0", "vulns": vulns or []}]}
        ),
        encoding="utf-8",
    )
    (reports / "test" / "junit.xml").write_text(
        (
            '<?xml version="1.0" encoding="utf-8"?>'
            f'<testsuites><testsuite name="pytest" tests="4" failures="{junit_failures}" '
            'errors="0" skipped="0"></testsuite></testsuites>'
        ),
        encoding="utf-8",
    )
    (reports / "lint" / "ruff.json").write_text(
        json.dumps({"tool": "ruff", "status": "PASS"}), encoding="utf-8"
    )
    (reports / "secret" / "gitleaks.json").write_text(
        json.dumps({"tool": "gitleaks", "status": "PASS"}), encoding="utf-8"
    )
    (reports / "deploy" / "policy-check.json").write_text(
        json.dumps({"overall_status": deploy_status, "checks": {"x": deploy_status == "PASS"}}),
        encoding="utf-8",
    )
    if write_trivy:
        (reports / "image" / "trivy.json").write_text(
            json.dumps({"Results": trivy_results or []}), encoding="utf-8"
        )
    if write_dast:
        (reports / "dast" / "zap.json").write_text(
            json.dumps({"site": [{"alerts": zap_alerts or []}]}), encoding="utf-8"
        )

    sbom_path = tmp_path / "sbom.cdx.json"
    sbom_path.write_text(
        json.dumps({"bomFormat": "CycloneDX", "components": [{"name": "fastapi"}]}),
        encoding="utf-8",
    )
    return reports, sbom_path


def _waiver(
    waiver_id: str,
    approved_at: str,
    expires_at: str,
    environment: str = "staging",
) -> str:
    return f"""version: "1.1"
waivers:
  - id: "{waiver_id}"
    environment: "{environment}"
    risk_owner: "Rafi"
    compensating_control: "Validated input"
    approved_at: "{approved_at}"
    expires_at: "{expires_at}"
"""


def test_gate_passes_when_clean(tmp_path: Path) -> None:
    reports, sbom = _write_artifacts(tmp_path)
    waivers = tmp_path / "waivers.yaml"
    waivers.write_text('version: "1.1"\nwaivers: []\n', encoding="utf-8")

    result = evaluate(POLICY_PATH, waivers, reports, sbom, env="staging")

    assert result["overall_status"] == "PASS"
    assert {check["gate"] for check in result["checks"]} == {
        "secret_scan_gitleaks",
        "lint_ruff",
        "sast_bandit",
        "sca_pip_audit",
        "sbom_cyclonedx",
        "unit_and_integration",
        "container_image_trivy",
        "dast_zap",
        "deploy_hardening_policy",
    }


def test_gate_fails_when_trivy_report_is_missing(tmp_path: Path) -> None:
    reports, sbom = _write_artifacts(tmp_path, write_trivy=False)
    waivers = tmp_path / "waivers.yaml"
    waivers.write_text('version: "1.1"\nwaivers: []\n', encoding="utf-8")

    result = evaluate(POLICY_PATH, waivers, reports, sbom, env="staging")

    assert result["overall_status"] == "FAIL"
    trivy = next(c for c in result["checks"] if c["gate"] == "container_image_trivy")
    assert trivy["status"] == "MISSING"


def test_gate_fails_on_high_dast_alert(tmp_path: Path) -> None:
    reports, sbom = _write_artifacts(
        tmp_path,
        zap_alerts=[{"alert": "Cross Site Scripting", "riskcode": "3"}],
    )
    waivers = tmp_path / "waivers.yaml"
    waivers.write_text('version: "1.1"\nwaivers: []\n', encoding="utf-8")

    result = evaluate(POLICY_PATH, waivers, reports, sbom, env="staging")

    assert result["overall_status"] == "FAIL"
    dast = next(c for c in result["checks"] if c["gate"] == "dast_zap")
    assert dast["blocking_alerts"] == ["Cross Site Scripting"]


def test_gate_fails_when_unit_tests_fail(tmp_path: Path) -> None:
    reports, sbom = _write_artifacts(tmp_path, junit_failures=1)
    waivers = tmp_path / "waivers.yaml"
    waivers.write_text('version: "1.1"\nwaivers: []\n', encoding="utf-8")

    result = evaluate(POLICY_PATH, waivers, reports, sbom, env="staging")

    assert result["overall_status"] == "FAIL"
    unit = next(c for c in result["checks"] if c["gate"] == "unit_and_integration")
    assert unit["pass_rate_percent"] < 100


def test_gate_fails_when_deploy_policy_fails(tmp_path: Path) -> None:
    reports, sbom = _write_artifacts(tmp_path, deploy_status="FAIL")
    waivers = tmp_path / "waivers.yaml"
    waivers.write_text('version: "1.1"\nwaivers: []\n', encoding="utf-8")

    result = evaluate(POLICY_PATH, waivers, reports, sbom, env="staging")

    assert result["overall_status"] == "FAIL"


def test_gate_fails_on_expired_waiver(tmp_path: Path) -> None:
    reports, sbom = _write_artifacts(tmp_path, vulns=[{"id": "CVE-2026-1234", "aliases": []}])
    waivers = tmp_path / "waivers.yaml"
    waivers.write_text(
        _waiver("CVE-2026-1234", approved_at="2026-11-01", expires_at="2026-12-01"),
        encoding="utf-8",
    )

    result = evaluate(
        POLICY_PATH, waivers, reports, sbom, env="staging", today=dt.date(2026, 12, 10)
    )

    assert result["overall_status"] == "FAIL"
    assert any(w["id"] == "CVE-2026-1234" for w in result["rejected_waivers"])


def test_gate_fails_when_waiver_exceeds_max_duration(tmp_path: Path) -> None:
    reports, sbom = _write_artifacts(tmp_path, vulns=[{"id": "CVE-2026-1234", "aliases": []}])
    waivers = tmp_path / "waivers.yaml"
    waivers.write_text(
        _waiver("CVE-2026-1234", approved_at="2026-01-01", expires_at="2026-12-20"),
        encoding="utf-8",
    )

    result = evaluate(
        POLICY_PATH, waivers, reports, sbom, env="staging", today=dt.date(2026, 12, 10)
    )

    assert result["overall_status"] == "FAIL"
    assert any("duration" in w["reason"] for w in result["rejected_waivers"])


def test_gate_passes_with_active_waiver(tmp_path: Path) -> None:
    reports, sbom = _write_artifacts(tmp_path, vulns=[{"id": "CVE-2026-1234", "aliases": []}])
    waivers = tmp_path / "waivers.yaml"
    waivers.write_text(
        _waiver("CVE-2026-1234", approved_at="2026-12-01", expires_at="2026-12-20"),
        encoding="utf-8",
    )

    result = evaluate(
        POLICY_PATH, waivers, reports, sbom, env="staging", today=dt.date(2026, 12, 10)
    )

    assert result["overall_status"] == "PASS"
    assert "CVE-2026-1234" in result["active_waivers"]


def test_allow_missing_is_developer_only(tmp_path: Path) -> None:
    sbom = tmp_path / "sbom.cdx.json"
    sbom.write_text(
        json.dumps({"bomFormat": "CycloneDX", "components": []}), encoding="utf-8"
    )
    waivers = tmp_path / "waivers.yaml"
    waivers.write_text('version: "1.1"\nwaivers: []\n', encoding="utf-8")
    empty_reports = tmp_path / "reports"

    result = evaluate(
        POLICY_PATH,
        waivers,
        empty_reports,
        sbom,
        env="staging",
        allow_missing=True,
    )

    assert result["overall_status"] == "PASS"
    assert all(c["status"] in {"PASS", "SKIPPED"} for c in result["checks"])
