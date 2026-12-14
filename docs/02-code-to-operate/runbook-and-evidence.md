# Operasional, Monitoring, dan Incident Learning (Operate → Plan)

Dokumen ini menjelaskan tahap **Deploy**, **Operate**, dan **Monitor** serta bagaimana umpan balik dari runtime kembali memperbaiki tahap **Plan** dan **Code** sesuai siklus tak berujung pada Bab 1.

## 1. Kontrol Hardening Saat Deploy

Verifikasi otomatis dijalankan oleh `scripts/verify_deploy_policy.py` dan menghasilkan evidence `reports/deploy/policy-check.json`:

- Container API berjalan sebagai non-root user (`UID 10001`).
- Root filesystem bersifat `read_only: true` dengan `tmpfs` terbatas (`noexec,nosuid`).
- Seluruh Linux capabilities di-drop (`cap_drop: [ALL]`) dan `no-new-privileges: true`.
- Jaringan `backend` bersifat `internal: true` sehingga MySQL tidak terekspos ke host/eksternal.
- Akun database aplikasi (`axon_reader`) hanya memiliki hak `SELECT` (*least privilege*).
- Tidak ada mount `/var/run/docker.sock`, `privileged`, `network_mode: host`, atau `pid: host`.

Selain pemeriksaan statis, pipeline memeriksa **container yang benar-benar berjalan**:

```bash
CID="$(docker compose ps -q api)"
python scripts/verify_deploy_policy.py --container-id "$CID"
```

Field `runtime_non_root_user`, `runtime_read_only_rootfs`, `runtime_not_privileged`, dan `runtime_cap_drop_all` di `policy-check.json` adalah bukti bahwa konfigurasi image benar-benar diterapkan saat runtime.

## 2. Observability & Runtime Verification

- **Health & Readiness**: `/health` (liveness) dan `/ready` (validasi koneksi ke MySQL `classicmodels`).
- **Structured Logs**: setiap request mencatat JSON terstruktur (`request_id`, `method`, `path`, `status_code`, `duration_ms`) tanpa membocorkan kredensial atau stack trace SQL. `X-Request-ID` dari client hanya diterima jika cocok dengan pola `[A-Za-z0-9._:-]{1,64}`; selain itu diganti UUID baru.
- **Rate limiting**: middleware membatasi request ke `/api/*` per alamat client (default 120/menit, dapat diatur lewat `RATE_LIMIT_PER_MINUTE`). Request berlebih mendapat `429` dan header `Retry-After`.
- **Metrics & Alerting**: `/metrics` mengekspor metrik Prometheus (`axon_http_requests_total`, `axon_http_request_duration_seconds`, `axon_db_errors_total`) dengan rule alert di `monitoring/alert-rules.yml`.
- **cAdvisor & Grafana**: `cadvisor` (`127.0.0.1:8080`) mengumpulkan metrik CPU, memori, dan jaringan per container, di-scrape oleh Prometheus (`127.0.0.1:9090`), lalu divisualisasikan otomatis di Grafana (`127.0.0.1:3000`) melalui *provisioning as code* di `monitoring/grafana/`.
- **Verifikasi Pasca-Deploy**: jalankan `./scripts/operate_check.sh` untuk memverifikasi health, readiness, security headers, dan ketersediaan metrik ke `reports/operate/runtime-check.json`.

### Catatan monitoring

- Prometheus memakai volume bernama `prometheus_data` untuk `/prometheus`. Image Prometheus sebenarnya mendeklarasikan `VOLUME /prometheus` sehingga Docker membuat *anonymous volume* bila tidak ada volume eksplisit; container tetap hidup, tetapi data hilang saat container dihapus dan tidak bisa diaudit. Volume bernama membuat retensi eksplisit.
- cAdvisor dijalankan dengan `privileged: true`, device `/dev/kmsg`, dan mount `/dev/disk:ro` karena metrik kernel/container memerlukannya. Pengecualian ini **hanya** berlaku untuk profil `monitoring`; service `api` tetap non-root, read-only, dan `cap_drop: ALL`, dan hanya service `api` yang diaudit oleh `verify_deploy_policy.py`.
- Grafana mewajibkan `GF_SECURITY_ADMIN_PASSWORD` di `.env`; tidak ada password default.

## 3. Release Verification

Sebelum artefak dianggap rilis:

```bash
python scripts/verify_release.py --env production
```

Pemeriksaan:

- `reports/gate/decision.json` harus `PASS`.
- `image_digest` harus berbentuk `sha256:<64 hex>` dan berasal dari GHCR.
- `signature_verified` wajib `true` di production (cosign keyless).
- `provenance_attested` wajib `true`.
- Setiap entri `reports/release/checksums.sha256` harus cocok dengan file aslinya.

## 4. Runbook Insiden & Feedback Loop

1. **Deteksi**: alert Prometheus (`AxonApiHighServerErrorRate` / `AxonDatabaseErrorsDetected`), kegagalan `/ready`, atau lonjakan `429`.
2. **Triage & Containment**: periksa log terstruktur dengan `request_id`; hentikan trafik berlebih atau putuskan koneksi kompromi; bila kredensial diduga bocor, lakukan rotasi password DB segera.
3. **Remediasi & Pembelajaran Sistemik (Bab 1)**:
   - Tambahkan *regression unit test* di `tests/` untuk skenario bug/serangan yang ditemukan.
   - Perbarui rule `ruff`/`bandit`/`gitleaks` atau `policy/security-gate.yaml` bila ada celah proses.
   - Mutakhirkan [threat-model.md](../01-plan/threat-model.md) agar siklus berikutnya lebih tangguh.
   - Jika temuan tidak dapat segera diperbaiki, catat waiver dengan owner, kontrol kompensasi, dan tanggal kedaluwarsa di `policy/waivers.yaml`.
