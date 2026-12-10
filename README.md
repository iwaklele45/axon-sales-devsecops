# Axon Sales Report — End-to-End DevSecOps Implementation

## Description:

The "Axon Sales Report" project is a comprehensive Business Intelligence (BI) solution designed to address the data management and analysis challenges faced by Axon, a retailer specializing in classic cars. Building upon the original MySQL (`classicmodels`) and Power BI deliverables, this repository implements an end-to-end **DevSecOps lifecycle (Plan -> Code -> Build -> Test -> Release -> Deploy -> Operate -> Monitor)** with `develop` as **Staging** and `main` as **Production**.

## DevSecOps Lifecycle & Evidence Chain

| Stage | Controls Implemented | Key Files & Evidence |
| :--- | :--- | :--- |
| **1. Plan** | Environment baseline, Threat Statement & STRIDE Threat Model, RACI, Security Gate Policy & Risk-Based Waiver Rules | `docs/01-plan/`, `policy/security-gate.yaml`, `policy/waivers.yaml`, `scripts/record_baseline.sh` |
| **2. Code** | Git branch flow (`develop` -> `main`), `.gitignore`, synthetic `.env.example`, Gitleaks secret scanning, Ruff lint, pre-commit hooks, parameterized SQL | `.gitignore`, `.env.example`, `.gitleaks.toml`, `.pre-commit-config.yaml`, `app/queries.py` |
| **3. Build** | Hardened non-root Dockerfile (`python:3.12.8-slim-bookworm`), pinned deps, SAST (Bandit JSON/SARIF), SCA (`pip-audit`), CycloneDX SBOM | `Dockerfile`, `requirements.txt`, `reports/sast/`, `reports/sca/`, `sbom/sbom.cdx.json` |
| **4. Test** | Unit & negative security tests (SQLi validation, error hiding, security headers), OWASP ZAP passive DAST baseline, Security Gate Evaluator | `tests/`, `scripts/evaluate_gate.py`, `reports/test/junit.xml`, `reports/gate/decision.json` |
| **5. Release** | Image SHA-256 digest tracking, release manifest, artifact checksums & CI evidence bundle per branch (`develop` / `main`) | `.github/workflows/devsecops.yml`, `reports/release/` |
| **6. Deploy** | Non-root container, `read_only` rootfs, `cap_drop: ALL`, `no-new-privileges`, internal DB network, least-privilege MySQL `SELECT` user, policy check | `docker-compose.yml`, `db/init/02-least-privilege.sh`, `scripts/verify_deploy_policy.py` |
| **7. Operate & Monitor** | Structured JSON logs, `/health`, `/ready`, `/metrics` (Prometheus), alert rules, runtime check script, incident runbook & feedback loop | `monitoring/`, `scripts/operate_check.sh`, `docs/02-code-to-operate/runbook-and-evidence.md` |

## Quick Start (Local Lab)

```bash
# 1. Record environment baseline
make baseline

# 2. Setup virtual environment & run tests + security scans + gate evaluation
make venv
make test
make scan
make verify-deploy

# 3. Run hardened staging stack (copy .env.example to .env first)
cp .env.example .env
make up-staging
make operate-check
```

## Explore the Interactive Dashboard:<a href="https://www.novypro.com/project/axon-sales-power-bi" target="_blank">  Dashboard</a>


## Dashboard:
![Untitled video - Made with Clipchamp (1) (1)](https://github.com/Pratikkatad/Axon-Sales-Report/assets/143333538/72f6d0f1-1f74-4389-97c8-19927773aa8e)


## Key Features:

Data Integration: We utilize a MySQL database to store crucial business data, including customer details, product information, sales orders, and more.

Data Cleaning and Transformation: The project involves cleaning and transforming data to ensure accuracy, consistency, and readiness for analysis. This includes handling duplicates, missing values, and data consistency issues.

Interactive Dashboards: We leverage PowerBI to create interactive and visually appealing dashboards and reports that provide valuable insights into sales performance. These dashboards include charts, graphs, and tables.

Advanced Analytics: SQL is used to perform advanced analytics on sales data, extracting actionable insights to drive improvements in sales strategies and operations.

Real-time Access: The solution allows management to access up-to-date dashboards and reports in real-time, enabling data-driven decision-making.

## Project Steps:

Data Setup: Create a MySQL database called "classicmodels" and load it into Power BI for analysis.

Data Transformation: Cleanse and transform data to ensure data quality.

Dashboard Design: Utilize PowerBI's capabilities to design intuitive dashboards and reports that provide a comprehensive view of sales data.

Advanced Analytics: Implement SQL queries for in-depth analysis and insight extraction.

Testing and Debugging: Thoroughly test the BI solution to ensure its functionality and address any issues.

Deployment: Deploy the BI solution to the sales team and management, ensuring user-friendliness and ease of adoption.

## Deliverables:

SQL files: Share SQL scripts used for data analysis and advanced analytics.

Power BI report: Share the Power BI file containing the interactive dashboards and reports.

## Outcome:
The successful implementation of this BI solution will empower Axon to make informed decisions, improve sales strategies, and ultimately enhance its overall business performance in the classic car retail industry.
