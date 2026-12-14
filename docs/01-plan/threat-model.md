# Threat Statement & Threat Model — Axon Sales Analytics

## 1. Threat Statement

Aset utama sistem ini adalah basis data penjualan **Axon (`classicmodels`)**, layanan **FastAPI Analytics API & Dashboard**, kredensial database/signing keys, serta rantai build & deployment (source repo, Dockerfile, dependency Python, container image, dan CI/CD runner). Aktor ancaman mencakup penyerang eksternal pada endpoint API/Web, pihak yang memodifikasi dependensi/base image pihak ketiga (supply chain), serta kesalahan konfigurasi internal. Jalur serangan utama meliputi SQL injection pada parameter filter analitik, kebocoran secret melalui Git atau layer Docker image, eksploitasi dependensi rentan, deployment image tanpa verifikasi integritas, dan eskalasi hak akses pada container runtime. Dampaknya mencakup kebocoran data bisnis, manipulasi laporan penjualan, ketidaktersediaan layanan, hingga kompromi host/pipeline.

## 2. Identifikasi Aset & Permukaan Serangan

| ID | Aset | Klasifikasi | Risiko Utama |
| :--- | :--- | :--- | :--- |
| A-01 | Database MySQL `classicmodels` (pelanggan, order, pembayaran) | Sensitif / Bisnis | Akses tidak sah, SQL injection, data tampering |
| A-02 | FastAPI Analytics API & Web Dashboard | Publik / Internal | XSS, injeksi input, kebocoran stack trace, DoS |
| A-03 | Kredensial DB & Signing Keys (`.env`, `keys/`) | Kritikal | Kebocoran ke Git history atau Docker image layer |
| A-04 | Software Supply Chain (Python packages, base image, CI actions) | Kritikal | CVE kritis pada dependensi, image palsu/termodifikasi |
| A-05 | Container Runtime & Compose Stack | Infrastruktur | Root container escape, writable rootfs, capability berlebih |

## 3. Matriks Ancaman & Kontrol DevSecOps (Plan -> Operate)

| ID | Ancaman (STRIDE) | Jalur Serangan | Tahap Kontrol | Kontrol Teknis & Bukti |
| :--- | :--- | :--- | :--- | :--- |
| T-01 | **Tampering / Info Disclosure** — Kebocoran secret di repo atau image | Commit `.env`/password atau `ENV` password di Dockerfile | Code, Build | Pre-commit & CI secret scan (`gitleaks`/pattern check), `.gitignore`, BuildKit secret/env runtime injection. |
| T-02 | **Injection** — SQL Injection pada endpoint query analitik | Parameter filter (`year`, `status`, `customer_name`, `product_code`) dirangkai dengan string concatenation | Code, Test | Parameterized SQL (`%s` / prepared params), validasi Pydantic, SAST (`bandit`/`semgrep`), negative test SQLi. |
| T-03 | **Tampering / Supply Chain** — Dependensi atau base image berkerentanan kritis | Paket PyPI rentan atau tag base image mutable (`latest`) | Build, Release | Pinning versi di `requirements.txt`, base image di-pin dengan digest, SCA (`pip-audit`), container scan (`trivy`), SBOM CycloneDX untuk dependency dan image, image dipush ke GHCR dengan digest immutable, lalu `cosign` signature dan build provenance attestation. |
| T-04 | **Information Disclosure / XSS** — Output error mentah atau XSS di dashboard | Stack trace FastAPI terbuka atau `innerHTML` data untrusted di UI | Code, Test | Custom exception handler tanpa trace sensitif, DOM `textContent` / escaping aman di UI, header keamanan HTTP, dan DAST baseline yang hasilnya masuk security gate (`fail_on_risk: High`). |
| T-05 | **Elevation of Privilege** — Container berjalan sebagai root & akses host | Container kompromi memanfaatkan root UID, writable rootfs, atau Docker socket | Deploy | Non-root user (`appuser`), `read_only: true`, `cap_drop: [ALL]`, `no-new-privileges: true`, resource limits, network segmentation, dan verifikasi `docker inspect` terhadap container yang benar-benar berjalan. |
| T-06 | **Repudiation / Availability** — Insiden runtime tidak terdeteksi | Brute force / error spike / DB down tidak tercatat | Operate, Monitor | Structured JSON logs, `/health` & `/metrics`, rate limiting, Prometheus/alert rule, runtime health monitor, runbook triage & incident feedback loop. |
| T-07 | **Tampering** — Artefak yang diuji berbeda dari artefak yang dirilis | Build ulang di tahap DAST atau rilis dari commit yang berbeda | Build, Test, Release | Build sekali, simpan `app-image.tar`, DAST memuat image yang sama, GHCR digest dicatat di manifest, dan checksums memverifikasi seluruh evidence. |

## 4. Pemetaan ke NIST SSDF v1.1

- **PO (Prepare the Organization)**: Dokumen baseline, threat model, kebijakan security gate, RACI, dan daftar waiver.
- **PS (Protect the Software)**: Branch protection (`develop` & `main`), secret scanning, proteksi keys/env, pinning dependensi, signature & provenance.
- **PW (Produce Well-Secured Software)**: Parameterized query, linting (`ruff`), SAST (`bandit`), SCA (`pip-audit`), Dockerfile lint, SBOM, DAST lokal/staging, container hardening.
- **RV (Respond to Vulnerabilities)**: Policy gate evaluation, proses waiver berbatas waktu, triage temuan, monitoring runtime & runbook insiden.
