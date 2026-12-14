#!/usr/bin/env python3
"""Verify the release manifest, image digest, signature and checksums.

This is the Release-stage admission check. It runs after signing and
provenance attestation, and fails closed when any required property of the
release bundle is missing or inconsistent.
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import re
from pathlib import Path
from typing import Any

import yaml

DIGEST_RE = re.compile(r"^sha256:[0-9a-f]{64}$")


def _load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data if isinstance(data, dict) else None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_checksums(checksums_path: Path) -> tuple[bool, list[str]]:
    """Verify every entry of a ``sha256sum`` style file."""
    errors: list[str] = []
    if not checksums_path.exists():
        return False, ["checksums file is missing"]

    lines = [line.strip() for line in checksums_path.read_text(encoding="utf-8").splitlines()]
    entries = [line for line in lines if line]
    if not entries:
        return False, ["checksums file is empty"]

    for entry in entries:
        digest, separator, target = entry.partition("  ")
        if not separator or not target:
            errors.append(f"malformed checksum entry: {entry}")
            continue
        target = target.lstrip("*")
        target_path = Path(target)
        if not target_path.exists():
            errors.append(f"missing checksummed artifact: {target}")
            continue
        actual = _sha256(target_path)
        if actual != digest:
            errors.append(f"checksum mismatch for {target}")
    return not errors, errors


def verify_release(
    manifest_path: Path,
    checksums_path: Path,
    policy_path: Path,
    env: str,
    archive_path: Path | None = None,
) -> dict[str, Any]:
    """Validate the release bundle against the release section of the policy."""
    policy = yaml.safe_load(policy_path.read_text(encoding="utf-8")) or {}
    release_cfg = policy.get("gates", {}).get("release", {})
    manifest = _load_json(manifest_path)

    checks: dict[str, bool] = {}
    details: dict[str, Any] = {}

    checks["manifest_present"] = manifest is not None
    manifest = manifest or {}

    checks["gate_decision_pass"] = manifest.get("gate_decision") == "PASS"
    checks["deploy_policy_pass"] = manifest.get("deploy_policy") == "PASS"

    digest = str(manifest.get("image_digest", ""))
    details["image_digest"] = digest
    checks["image_digest_valid"] = bool(DIGEST_RE.match(digest))

    # The image archive is the exact artifact that was scanned and tested.
    # Its checksum ties the release manifest to the bytes on disk.
    image_sum_path = manifest_path.parent.parent / "image" / "image.sha256"
    archive = archive_path
    if image_sum_path.exists():
        expected, _, target = image_sum_path.read_text(encoding="utf-8").strip().partition("  ")
        if archive is None:
            archive = Path(target.lstrip("*"))
        details["image_archive"] = str(archive)
        checks["image_archive_checksum_valid"] = (
            archive.exists() and _sha256(archive) == expected
        )
    else:
        checks["image_archive_checksum_valid"] = False
        details["image_archive"] = "reports/image/image.sha256 is missing"

    require_provenance = bool(release_cfg.get("require_provenance", True))
    checks["provenance_attested"] = (
        manifest.get("provenance_attested") is True if require_provenance else True
    )

    require_signature = bool(release_cfg.get(f"require_signature_{env}", False))
    details["signature_required"] = require_signature
    checks["signature_verified"] = (
        manifest.get("signature_verified") is True if require_signature else True
    )

    require_checksums = bool(release_cfg.get("require_checksums", True))
    checksums_ok, checksum_errors = verify_checksums(checksums_path)
    details["checksum_errors"] = checksum_errors
    checks["checksums_valid"] = checksums_ok if require_checksums else True

    overall = all(checks.values())
    return {
        "verified_at_utc": dt.datetime.now(dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "environment": env,
        "overall_status": "PASS" if overall else "FAIL",
        "checks": checks,
        "details": details,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify the release assurance bundle")
    parser.add_argument("--env", choices=["staging", "production"], default="staging")
    parser.add_argument("--policy", type=Path, default=Path("policy/security-gate.yaml"))
    parser.add_argument(
        "--manifest", type=Path, default=Path("reports/release/release-manifest.json")
    )
    parser.add_argument(
        "--checksums", type=Path, default=Path("reports/release/checksums.sha256")
    )
    parser.add_argument(
        "--archive",
        type=Path,
        default=Path("app-image.tar"),
        help="Image archive whose checksum is recorded in reports/image/image.sha256.",
    )
    parser.add_argument(
        "--out", type=Path, default=Path("reports/release/verification.json")
    )
    args = parser.parse_args()

    result = verify_release(
        manifest_path=args.manifest,
        checksums_path=args.checksums,
        policy_path=args.policy,
        env=args.env,
        archive_path=args.archive,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0 if result["overall_status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
