# Axon Sales Report — End-to-End DevSecOps Implementation

## Description

The "Axon Sales Report" project is a Business Intelligence (BI) solution for Axon, a classic-car retailer. Building on the original MySQL (`classicmodels`) and Power BI deliverables, this repository turns the dataset into a running **FastAPI analytics API + web dashboard** and wraps the whole delivery chain in an end-to-end **DevSecOps lifecycle**:

`Plan → Code → Build → Test → Release → Deploy → Operate → Monitor`

`develop` is treated as **staging** and `main` as **production**.

## DevSecOps Lifecycle & Evidence Chain

| Stage | Controls Implemented | Key Files & Evidence |
| :--- | :--- | :--- |
| **1. Plan** | Environment baseline, threat statement & STRIDE model, RACI, security gate policy, time-bound waiver rules | `docs/01-plan/`, `policy/security-gate.yaml`, `scripts/record_baseline.sh`, `reports/baseline/environment.json` |
| **2. Code** | Branch flow (`develop` → `main`), `.gitignore`, synthetic `.env.example`, Gitleaks secret scanning, Ruff lint, pre-commit hooks, parameterized SQL | `.gitleaks.toml`, `.pre-commit-config.yaml`, `app/queries.py`, `reports/secret/`, `reports/lint/` |
| **3. Build** | Hardened non-root Dockerfile on a digest-pinned base image, pinned dependencies, Bandit SAST (JSON + SARIF), `pip-audit` SCA, CycloneDX SBOM (Python **and** container image) | `Dockerfile`, `requirements.txt`, `reports/sast/`, `reports/sca/`, `reports/image/`, `sbom/` |
| **4. Test** | Unit & negative security tests with coverage gate, OWASP ZAP passive DAST, JUnit evidence, single gate evaluator covering all controls | `tests/`, `scripts/evaluate_gate.py`, `reports/test/junit.xml`, `reports/dast/zap.json`, `reports/gate/decision.json` |
| **5. Release** | Build once, push to GHCR, capture immutable digest, keyless `cosign` signature, build provenance attestation, manifest derived from the gate decision, verified checksums | `.github/workflows/devsecops.yml`, `scripts/verify_release.py`, `reports/release/` |
| **6. Deploy** | Non-root container, `read_only` rootfs, `cap_drop: ALL`, `no-new-privileges`, internal DB network, least-privilege MySQL `SELECT` user, static **and live-container** policy admission | `docker-compose.yml`, `db/init/02-least-privilege.sh`, `scripts/verify_deploy_policy.py`, `reports/deploy/policy-check.json` |
| **7. Operate** | Structured JSON logs, `/health`, `/ready`, `/metrics`, in-process rate limiting, validated request IDs, runtime check script, incident runbook | `app/main.py`, `app/ratelimit.py`, `scripts/operate_check.sh`, `reports/operate/runtime-check.json` |
| **8. Monitor** | Prometheus scrape + persistent TSDB, alert rules, cAdvisor, Grafana provisioned as code | `monitoring/`, `docker-compose.yml` (monitoring profile) |

## CI Pipeline

| Job | What it proves |
| :--- | :--- |
| **1. Plan & Code** | No leaked secrets, lint clean, SAST report produced, environment baseline recorded |
| **2. Build, Unit Test, SCA & SBOM** | Tests pass with coverage, no known dependency advisory, image builds, Trivy + CycloneDX image SBOM produced, image pushed to GHCR with a digest |
| **3. Staging/Prod Test** | The **same image digest** is loaded and tested with ZAP; deploy hardening is verified against the live container; every gate is evaluated into `decision.json` |
| **4. Release Assurance** | Image signed with cosign, provenance attested, manifest generated from `decision.json`, checksums verified |

Every job publishes artifacts and a job summary so the evidence can be reviewed without downloading a zip.

## Quick Start (Local Lab)

```bash
# 1. Record environment baseline
make baseline

# 2. Create the virtual environment
make venv

# 3. Run tests with coverage, scans, and a developer-mode gate
make test
make scan

# 4. Strict gate (same behaviour as CI: missing evidence fails).
#    Locally, run this after producing every report; `make scan` above is the
#    developer-mode shortcut that marks missing evidence as SKIPPED.
make gate

# 5. Deploy hardening check
make verify-deploy

# 6. Run the hardened staging stack (copy .env.example to .env first)
cp .env.example .env
make up-staging
make verify-deploy-runtime
make operate-check

# 7. Optional: monitoring stack
make up-monitoring
```

Endpoints:

| Endpoint | Purpose |
| :--- | :--- |
| `http://127.0.0.1:8000/` | Dashboard |
| `http://127.0.0.1:8000/health` | Liveness |
| `http://127.0.0.1:8000/ready` | Readiness (MySQL) |
| `http://127.0.0.1:8000/metrics` | Prometheus metrics |
| `http://127.0.0.1:9090` | Prometheus (monitoring profile) |
| `http://127.0.0.1:3000` | Grafana (monitoring profile) |

## Evidence

A stage-by-stage map of controls, files, and artifacts is in [`docs/evidence.md`](docs/evidence.md). To download a full CI evidence bundle:

```bash
./scripts/collect_evidence.sh            # latest run
./scripts/collect_evidence.sh <run-id>   # specific run
```

## Explore the Interactive Dashboard

<a href="https://www.novypro.com/project/axon-sales-power-bi" target="_blank">Dashboard</a>

![Untitled video - Made with Clipchamp (1) (1)](https://github.com/Pratikkatad/Axon-Sales-Report/assets/143333538/72f6d0f1-1f74-4389-97c8-19927773aa8e)

## Key Features

- **Data Integration**: MySQL `classicmodels` with customers, products, orders, and payments.
- **Data Cleaning and Transformation**: consistent, analysis-ready data.
- **Interactive Dashboard**: FastAPI-rendered dashboard backed by parameterized SQL.
- **Advanced Analytics**: KPI summary, monthly payments, top products, credit tiers, orders by status.
- **Real-time Access**: live queries against the database.

## Project Steps

1. **Data Setup**: create the `classicmodels` database and load the dump.
2. **Data Transformation**: clean and normalize the dataset.
3. **Dashboard Design**: build the analytics UI and API.
4. **Advanced Analytics**: implement the SQL analytics endpoints.
5. **Testing and Debugging**: unit, negative security, and DAST checks.
6. **Deployment**: hardened Compose stack with policy admission.
7. **Operations**: health, metrics, alerting, and incident feedback loop.

## Deliverables

- SQL scripts used for data analysis and advanced analytics.
- Power BI report with interactive dashboards.
- Containerized analytics API and dashboard.
- CI/CD pipeline with security gates and release evidence.

## Outcome

The successful implementation of this BI solution empowers Axon to make informed decisions, improve sales strategies, and enhance overall business performance — with a delivery chain that is auditable from commit to running container.

## License

MIT — see [`LICENSE`](LICENSE).
