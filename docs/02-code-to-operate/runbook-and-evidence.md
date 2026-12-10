# Operasional, Monitoring, dan Incident Learning (Operate -> Plan)

Dokumen ini menjelaskan tahap **Deploy**, **Operate**, dan **Monitor** serta bagaimana umpan balik dari runtime kembali memperbaiki tahap **Plan** dan **Code** sesuai siklus tak berujung pada Bab 1.

## 1. Kontrol Hardening Saat Deploy

Verifikasi otomatis dijalankan oleh `scripts/verify_deploy_policy.py` dan menghasilkan evidence `reports/deploy/policy-check.json`:
- Container API berjalan sebagai non-root user (`UID 10001`).
- Root filesystem bersifat `read_only: true` dengan `tmpfs` terbatas (`noexec,nosuid`).
- Seluruh Linux capabilities di-drop (`cap_drop: [ALL]`) dan `no-new-privileges: true`.
- Jaringan `backend` bersifat `internal: true` sehingga MySQL tidak terekspos ke host/eksternal.
- Akun database aplikasi (`axon_reader`) hanya memiliki hak `SELECT` (*least privilege*).
- Tidak ada mount `/var/run/docker.sock`.

## 2. Observability & Runtime Verification

- **Health & Readiness**: `/health` (liveness) dan `/ready` (validasi koneksi ke MySQL `classicmodels`).
- **Structured Logs**: Setiap request mencatat JSON terstruktur (`request_id`, `method`, `path`, `status_code`, `duration_ms`) tanpa membocorkan kredensial atau stack trace SQL.
- **Metrics & Alerting**: `/metrics` mengekspor metrik Prometheus (`axon_http_requests_total`, `axon_http_request_duration_seconds`, `axon_db_errors_total`) dengan rule alert di `monitoring/alert-rules.yml`.
- **cAdvisor & Grafana**: `cadvisor` (`127.0.0.1:8080`) mengumpulkan metrik CPU, memori, dan jaringan per container yang di-scrape oleh Prometheus (`127.0.0.1:9090`), lalu divisualisasikan otomatis di Grafana (`127.0.0.1:3000`) melalui *provisioning as code* di `monitoring/grafana/`.
- **Verifikasi Pasca-Deploy**: Jalankan `./scripts/operate_check.sh` untuk memverifikasi health, readiness, security headers, dan ketersediaan metrik ke `reports/operate/runtime-check.json`.

## 3. Runbook Insiden & Feedback Loop

1. **Deteksi**: Alert Prometheus (`AxonApiHighServerErrorRate` / `AxonDatabaseErrorsDetected`) atau kegagalan `/ready`.
2. **Triage & Containment**: Periksa log terstruktur dengan `request_id`; hentikan trafik berlebih atau putuskan koneksi kompromi; bila kredensial diduga bocor, lakukan rotasi password DB segera.
3. **Remediasi & Pembelajaran Sistemik (Bab 1)**:
   - Tambahkan *regression unit test* di `tests/` untuk skenario bug/serangan yang ditemukan.
   - Perbarui rule `ruff`/`bandit`/`gitleaks` atau `policy/security-gate.yaml` bila ada celah proses.
   - Mutakhirkan [threat-model.md](file:///Users/rafiputra/Code/Learn/AXON-sales-report/docs/01-plan/threat-model.md) agar siklus berikutnya lebih tangguh.
