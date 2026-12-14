"""Tests for the Release-stage manifest, digest, signature and checksum checks."""

import hashlib
import json
from pathlib import Path

from scripts.verify_release import verify_release

POLICY_PATH = Path("policy/security-gate.yaml")
DIGEST = "sha256:" + "a" * 64


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _write_bundle(
    tmp_path: Path,
    *,
    gate_decision: str = "PASS",
    deploy_policy: str = "PASS",
    digest: str = DIGEST,
    signature_verified: bool = True,
    provenance_attested: bool = True,
) -> tuple[Path, Path]:
    release_dir = tmp_path / "reports" / "release"
    release_dir.mkdir(parents=True)
    image_dir = tmp_path / "reports" / "image"
    image_dir.mkdir(parents=True)

    archive = tmp_path / "app-image.tar"
    archive.write_bytes(b"synthetic-image-archive")
    (image_dir / "image.sha256").write_text(
        f"{_sha256(archive)}  {archive}\n", encoding="utf-8"
    )

    sbom = tmp_path / "sbom.cdx.json"
    sbom.write_text(json.dumps({"bomFormat": "CycloneDX", "components": []}), encoding="utf-8")

    manifest = release_dir / "release-manifest.json"
    manifest.write_text(
        json.dumps(
            {
                "project": "axon-sales-devsecops",
                "environment": "production",
                "gate_decision": gate_decision,
                "deploy_policy": deploy_policy,
                "image_digest": digest,
                "signature_verified": signature_verified,
                "provenance_attested": provenance_attested,
            }
        ),
        encoding="utf-8",
    )

    checksums = release_dir / "checksums.sha256"
    checksums.write_text(
        f"{_sha256(sbom)}  {sbom}\n{_sha256(manifest)}  {manifest}\n", encoding="utf-8"
    )
    return manifest, checksums


def test_release_passes_for_signed_production_bundle(tmp_path: Path) -> None:
    manifest, checksums = _write_bundle(tmp_path)

    result = verify_release(manifest, checksums, POLICY_PATH, env="production")

    assert result["overall_status"] == "PASS"
    assert result["checks"]["signature_verified"] is True
    assert result["checks"]["checksums_valid"] is True


def test_release_fails_when_production_signature_is_missing(tmp_path: Path) -> None:
    manifest, checksums = _write_bundle(tmp_path, signature_verified=False)

    result = verify_release(manifest, checksums, POLICY_PATH, env="production")

    assert result["overall_status"] == "FAIL"
    assert result["checks"]["signature_verified"] is False


def test_release_fails_on_invalid_digest(tmp_path: Path) -> None:
    manifest, checksums = _write_bundle(tmp_path, digest="sha256:not-a-digest")

    result = verify_release(manifest, checksums, POLICY_PATH, env="staging")

    assert result["overall_status"] == "FAIL"
    assert result["checks"]["image_digest_valid"] is False


def test_release_fails_when_gate_decision_is_not_pass(tmp_path: Path) -> None:
    manifest, checksums = _write_bundle(tmp_path, gate_decision="FAIL")

    result = verify_release(manifest, checksums, POLICY_PATH, env="staging")

    assert result["overall_status"] == "FAIL"
    assert result["checks"]["gate_decision_pass"] is False


def test_release_fails_on_checksum_mismatch(tmp_path: Path) -> None:
    manifest, checksums = _write_bundle(tmp_path)
    checksums.write_text(f"{'0' * 64}  {manifest}\n", encoding="utf-8")

    result = verify_release(manifest, checksums, POLICY_PATH, env="staging")

    assert result["overall_status"] == "FAIL"
    assert result["checks"]["checksums_valid"] is False
    assert result["details"]["checksum_errors"]


def test_release_fails_when_image_archive_was_tampered_with(tmp_path: Path) -> None:
    manifest, checksums = _write_bundle(tmp_path)
    (tmp_path / "app-image.tar").write_bytes(b"different-bytes")

    result = verify_release(manifest, checksums, POLICY_PATH, env="staging")

    assert result["overall_status"] == "FAIL"
    assert result["checks"]["image_archive_checksum_valid"] is False
