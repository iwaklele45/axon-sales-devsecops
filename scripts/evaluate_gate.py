#!/usr/bin/env python3
"""Evaluate DevSecOps security gates and risk-based waivers against scan artifacts."""

from __future__ import annotations

import argparse
import datetime as dt
import json
from pathlib import Path
from typing import Any

import yaml


def load_yaml(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def load_json(path: Path) -> dict[str, Any] | list[Any] | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def active_waivers(
    waivers_doc: dict[str, Any],
    env: str,
    today: dt.date,
) -> dict[str, dict[str, Any]]:
    """Return valid, non-expired waivers keyed by finding ID."""
    valid: dict[str, dict[str, Any]] = {}
    for entry in waivers_doc.get("waivers", []) or []:
        entry_env = entry.get("environment")
        if entry_env not in (env, "all", None):
            continue
        if not entry.get("risk_owner") or not entry.get("compensating_control"):
            continue
        expires_raw = entry.get("expires_at")
        if not expires_raw:
            continue
        expires_date = dt.date.fromisoformat(str(expires_raw))
        if expires_date >= today:
            valid[str(entry["id"])] = entry
    return valid


def evaluate(
    policy_path: Path,
    waivers_path: Path,
    reports_dir: Path,
    sbom_path: Path,
    env: str,
    today: dt.date | None = None,
) -> dict[str, Any]:
    """Evaluate all gate checks and return a structured decision report."""
    today = today or dt.date.today()
    policy = load_yaml(policy_path)
    waivers_doc = load_yaml(waivers_path)
    waivers = active_waivers(waivers_doc, env=env, today=today)
    gates = policy.get("gates", {})

    checks: list[dict[str, Any]] = []
    overall_pass = True

    # 1. SAST (Bandit)
    bandit_data = load_json(reports_dir / "sast" / "bandit.json")
    sast_cfg = gates.get("build", {}).get("sast", {})
    sast_disallowed = set(sast_cfg.get("fail_on_severity", ["HIGH", "CRITICAL"]))
    if isinstance(bandit_data, dict):
        findings = bandit_data.get("results", [])
        blocking = [
            f for f in findings
            if str(f.get("issue_severity", "")).upper() in sast_disallowed
            and str(f.get("test_id", "")) not in waivers
        ]
        passed = len(blocking) == 0
        checks.append({
            "gate": "sast_bandit",
            "status": "PASS" if passed else "FAIL",
            "total_findings": len(findings),
            "blocking_findings": len(blocking),
        })
        if not passed:
            overall_pass = False
    else:
        checks.append({"gate": "sast_bandit", "status": "MISSING", "blocking_findings": 0})
        overall_pass = False

    # 2. SCA (pip-audit)
    sca_data = load_json(reports_dir / "sca" / "pip-audit.json")
    if isinstance(sca_data, dict) and "dependencies" in sca_data:
        vulns = [
            (dep.get("name"), v)
            for dep in sca_data.get("dependencies", [])
            for v in dep.get("vulns", [])
        ]
        unwaived = [
            (pkg, v) for pkg, v in vulns
            if str(v.get("id", "")) not in waivers
            and not any(alias in waivers for alias in v.get("aliases", []))
        ]
        # In staging, allow waived; in production fail on any unwaived vulnerability
        passed = len(unwaived) == 0
        checks.append({
            "gate": "sca_pip_audit",
            "status": "PASS" if passed else "FAIL",
            "total_vulns": len(vulns),
            "unwaived_vulns": len(unwaived),
        })
        if not passed:
            overall_pass = False
    else:
        checks.append({"gate": "sca_pip_audit", "status": "MISSING", "unwaived_vulns": 0})
        overall_pass = False

    # 3. SBOM presence & CycloneDX validation
    sbom_data = load_json(sbom_path)
    sbom_ok = isinstance(sbom_data, dict) and sbom_data.get("bomFormat") == "CycloneDX"
    checks.append({
        "gate": "sbom_cyclonedx",
        "status": "PASS" if sbom_ok else "FAIL",
        "components": len(sbom_data.get("components", [])) if isinstance(sbom_data, dict) else 0,
    })
    if not sbom_ok:
        overall_pass = False

    # 4. Container image scan (Trivy, optional in unit-only mode unless file exists)
    trivy_path = reports_dir / "image" / "trivy.json"
    if trivy_path.exists():
        trivy_data = load_json(trivy_path) or {}
        sev_key = f"fail_on_severity_{env}"
        disallowed = set(
            gates.get("test", {}).get("container_image_scan", {}).get(sev_key, ["CRITICAL"])
        )
        blocking_cves: list[str] = []
        if isinstance(trivy_data, dict):
            for res in trivy_data.get("Results", []) or []:
                for v in res.get("Vulnerabilities", []) or []:
                    cve_id = str(v.get("VulnerabilityID", ""))
                    sev = str(v.get("Severity", "")).upper()
                    if sev in disallowed and cve_id not in waivers:
                        blocking_cves.append(cve_id)
        passed = len(blocking_cves) == 0
        checks.append({
            "gate": "container_image_trivy",
            "status": "PASS" if passed else "FAIL",
            "blocking_cves": blocking_cves,
        })
        if not passed:
            overall_pass = False

    return {
        "evaluated_at_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": env,
        "overall_status": "PASS" if overall_pass else "FAIL",
        "active_waivers": list(waivers.keys()),
        "checks": checks,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate DevSecOps security gates")
    parser.add_argument("--env", choices=["staging", "production"], default="staging")
    parser.add_argument("--policy", type=Path, default=Path("policy/security-gate.yaml"))
    parser.add_argument("--waivers", type=Path, default=Path("policy/waivers.yaml"))
    parser.add_argument("--reports-dir", type=Path, default=Path("reports"))
    parser.add_argument("--sbom", type=Path, default=Path("sbom/sbom.cdx.json"))
    parser.add_argument("--out", type=Path, default=Path("reports/gate/decision.json"))
    args = parser.parse_args()

    decision = evaluate(
        policy_path=args.policy,
        waivers_path=args.waivers,
        reports_dir=args.reports_dir,
        sbom_path=args.sbom,
        env=args.env,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(decision, indent=2), encoding="utf-8")
    print(json.dumps(decision, indent=2))
    return 0 if decision["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
