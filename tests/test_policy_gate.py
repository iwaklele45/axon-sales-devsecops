"""Tests for security gate evaluator and time-bound waiver handling."""

import datetime as dt
import json
from pathlib import Path

from scripts.evaluate_gate import evaluate


def _write_artifacts(
    tmp_path: Path,
    bandit_results: list[dict],
    vulns: list[dict],
) -> tuple[Path, Path, Path]:
    reports_dir = tmp_path / "reports"
    (reports_dir / "sast").mkdir(parents=True)
    (reports_dir / "sca").mkdir(parents=True)
    (reports_dir / "sast" / "bandit.json").write_text(
        json.dumps({"results": bandit_results}),
        encoding="utf-8",
    )
    (reports_dir / "sca" / "pip-audit.json").write_text(
        json.dumps({"dependencies": [{"name": "pkg", "version": "1.0.0", "vulns": vulns}]}),
        encoding="utf-8",
    )
    sbom_path = tmp_path / "sbom.cdx.json"
    sbom_path.write_text(
        json.dumps({"bomFormat": "CycloneDX", "components": [{"name": "fastapi"}]}),
        encoding="utf-8",
    )
    return reports_dir, sbom_path, Path("policy/security-gate.yaml")


def test_gate_passes_when_clean(tmp_path: Path) -> None:
    reports_dir, sbom_path, policy_path = _write_artifacts(tmp_path, [], [])
    waivers_path = tmp_path / "waivers.yaml"
    waivers_path.write_text("version: '1.0'\nwaivers: []\n", encoding="utf-8")

    res = evaluate(
        policy_path,
        waivers_path,
        reports_dir,
        sbom_path,
        env="staging",
        today=dt.date(2026, 12, 10),
    )
    assert res["overall_status"] == "PASS"


def test_gate_fails_on_expired_waiver(tmp_path: Path) -> None:
    reports_dir, sbom_path, policy_path = _write_artifacts(
        tmp_path, [], [{"id": "CVE-2026-1234", "aliases": []}]
    )
    waivers_path = tmp_path / "waivers.yaml"
    waivers_path.write_text(
        """version: "1.0"
waivers:
  - id: "CVE-2026-1234"
    environment: "staging"
    risk_owner: "Rafi"
    compensating_control: "Validated input"
    expires_at: "2026-12-01"
""",
        encoding="utf-8",
    )
    res = evaluate(
        policy_path,
        waivers_path,
        reports_dir,
        sbom_path,
        env="staging",
        today=dt.date(2026, 12, 10),
    )
    assert res["overall_status"] == "FAIL"


def test_gate_passes_with_active_waiver(tmp_path: Path) -> None:
    reports_dir, sbom_path, policy_path = _write_artifacts(
        tmp_path, [], [{"id": "CVE-2026-1234", "aliases": []}]
    )
    waivers_path = tmp_path / "waivers.yaml"
    waivers_path.write_text(
        """version: "1.0"
waivers:
  - id: "CVE-2026-1234"
    environment: "staging"
    risk_owner: "Rafi"
    compensating_control: "Validated input"
    expires_at: "2026-12-20"
""",
        encoding="utf-8",
    )
    res = evaluate(
        policy_path,
        waivers_path,
        reports_dir,
        sbom_path,
        env="staging",
        today=dt.date(2026, 12, 10),
    )
    assert res["overall_status"] == "PASS"
    assert "CVE-2026-1234" in res["active_waivers"]
