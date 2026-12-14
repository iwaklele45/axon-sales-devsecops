# Evidence Pack — 8 Tahap DevSecOps

Dokumen ini memetakan setiap tahap siklus ke kontrol, file, artifact CI, dan bukti yang bisa di-screenshot. Gunakan bersama `.github/workflows/devsecops.yml` dan `reports/`.

---

## 0. Cara Mengumpulkan Bukti

```bash
# Unduh seluruh artifact dari run terakhir
./scripts/collect_evidence.sh

# Atau run tertentu
./scripts/collect_evidence.sh 1234567890

# Hasil: evidence/<run-id>/<artifact>/... dan evidence/<run-id>/index.md
```

Setiap job juga menulis ringkasan ke halaman **Summary** run di GitHub Actions, sehingga screenshot bisa diambil tanpa mengunduh artifact.

---

## 1. Plan

| Item | Lokasi |
| :--- | :--- |
| Baseline lingkungan | `docs/01-plan/baseline-environment.md` |
| Threat statement & STRIDE | `docs/01-plan/threat-model.md` |
| RACI & gate policy | `docs/01-plan/governance-and-gates.md` |
| Policy mesin | `policy/security-gate.yaml` |
| Waiver rules | `policy/waivers.yaml` |
| Baseline runtime | `reports/baseline/environment.json` (artifact `plan-code-evidence`) |

**Bukti yang di-screenshot:** tabel 8 tahap di README, isi `security-gate.yaml`, dan `environment.json` yang mencatat versi Git/Python/Docker/Compose.

---

## 2. Code

| Kontrol | Lokasi | Bukti |
| :--- | :--- | :--- |
| Secret scanning | `.gitleaks.toml`, job 1 | `reports/secret/gitleaks.json` + `gitleaks-results.sarif` |
| Lint | `pyproject.toml`, job 1 | `reports/lint/ruff.json` |
| Pre-commit | `.pre-commit-config.yaml` | file konfigurasi |
| SQL parameterized | `app/queries.py` | `tests/test_queries.py` |
| Anti-XSS DOM | `app/static/app.js` | `createElement` + `textContent` |
| Request ID tervalidasi | `app/main.py` | `tests/test_api.py::test_request_id_is_validated_before_being_trusted` |

---

## 3. Build

| Kontrol | Lokasi | Bukti |
| :--- | :--- | :--- |
| Base image digest-pinned | `Dockerfile:1` | `FROM python:3.12-alpine@sha256:...` |
| Non-root | `Dockerfile:18` | `USER 10001:10001` |
| SAST | job 1 | `reports/sast/bandit.json`, `bandit.sarif` |
| SCA | job 2 | `reports/sca/pip-audit.json` |
| SBOM Python | job 2 | `sbom/sbom.cdx.json` |
| SBOM image | job 2 | `sbom/sbom-image.cdx.json` |
| Image scan | job 2 | `reports/image/trivy.json` |
| Image digest | job 2 | output `image_digest`, tag `ghcr.io/...@sha256:...` |

---

## 4. Test

| Kontrol | Bukti |
| :--- | :--- |
| Unit & security tests | `reports/test/junit.xml` (33+ test) |
| Coverage | `reports/coverage/coverage.xml` |
| DAST | `reports/dast/zap.json` (artifact `zap_scan` juga tersedia) |
| Gate decision | `reports/gate/decision.json` |

`decision.json` memuat 9 gate: `secret_scan_gitleaks`, `lint_ruff`, `sast_bandit`, `sca_pip_audit`, `sbom_cyclonedx`, `unit_and_integration`, `container_image_trivy`, `dast_zap`, `deploy_hardening_policy`.

**Aturan penting:** report yang hilang menghasilkan status `MISSING` dan gate `FAIL`. Hanya mode developer (`--allow-missing`) yang mengubahnya menjadi `SKIPPED`.

---

## 5. Release

| Kontrol | Bukti |
| :--- | :--- |
| Image dipush ke GHCR | log step "Publish image to GHCR and capture digest" |
| Digest immutable | `image_digest` di manifest |
| Signature keyless | log `cosign sign` + `cosign verify` |
| Provenance | log `actions/attest-build-provenance` |
| Manifest dari keputusan gate | `reports/release/release-manifest.json` |
| Checksums | `reports/release/checksums.sha256` |
| Verifikasi rilis | `reports/release/verification.json` |

Contoh isi manifest:

```json
{
  "environment": "staging",
  "image": "ghcr.io/iwaklele45/axon-sales-devsecops",
  "image_digest": "sha256:...",
  "gate_decision": "PASS",
  "gate_checks": {"sast_bandit": "PASS", "...": "PASS"},
  "deploy_policy": "PASS",
  "signature_verified": true,
  "provenance_attested": true
}
```

---

## 6. Deploy

| Kontrol | Bukti |
| :--- | :--- |
| Policy admission statis | `reports/deploy/policy-check.json` |
| Inspeksi container hidup | field `runtime_*` di file yang sama |
| Non-root, read-only, cap drop | `docker inspect` / output policy |
| DB least privilege | `db/init/02-least-privilege.sh` |
| Jaringan internal | `docker-compose.yml` (`backend.internal: true`) |

Perintah demo:

```bash
make verify-deploy-runtime
# atau manual:
CID="$(docker compose ps -q api)"
python scripts/verify_deploy_policy.py --container-id "$CID"
docker inspect "$CID" --format 'User={{.Config.User}} Readonly={{.HostConfig.ReadonlyRootfs}} CapDrop={{.HostConfig.CapDrop}}'
```

---

## 7. Operate

| Kontrol | Bukti |
| :--- | :--- |
| Liveness/readiness | `curl -fsS localhost:8000/health`, `/ready` |
| Structured log | `docker compose logs api` (JSON per request) |
| Metrics | `curl -fsS localhost:8000/metrics` |
| Rate limiting | `app/ratelimit.py` + 429 response |
| Runtime check | `reports/operate/runtime-check.json` |

Perintah demo:

```bash
make operate-check
curl -s -o /dev/null -w '%{http_code}\n' localhost:8000/api/v1/summary
```

---

## 8. Monitor

| Kontrol | Bukti |
| :--- | :--- |
| Prometheus targets | `http://127.0.0.1:9090/targets` (api + cadvisor UP) |
| Alert rules | `monitoring/alert-rules.yml` |
| TSDB persisten | volume `prometheus_data` |
| Grafana dashboard | `http://127.0.0.1:3000` → "AXON Sales - DevSecOps Overview" |

Perintah demo:

```bash
make up-monitoring
curl -fsS localhost:9090/-/ready
curl -fsS localhost:8080/metrics | grep container_cpu | head
```

---

## Checklist Screenshot

| No | Screenshot | Sumber |
| :---: | :--- | :--- |
| 1 | Tabel lifecycle README | repo |
| 2 | Threat model + gate policy | repo |
| 3 | Job 1 hijau + artifact | Actions |
| 4 | Job 2 hijau + Trivy/SBOM | Actions |
| 5 | Job 3 hijau + ZAP | Actions |
| 6 | Job 4 hijau + cosign | Actions |
| 7 | `decision.json` | artifact |
| 8 | `release-manifest.json` | artifact |
| 9 | `docker compose ps` | terminal |
| 10 | `verify_deploy_policy` dengan `runtime_*` | terminal |
| 11 | Dashboard + `/metrics` | browser |
| 12 | Prometheus targets + Grafana | browser |
