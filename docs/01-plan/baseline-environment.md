# Baseline Lingkungan & Strategi Branching (Plan)

Dokumen ini mencatat baseline lingkungan pengembangan, staging, dan production sesuai prinsip reproduktibilitas pada Bab 1 (*Menetapkan Baseline Laboratorium*).

## 1. Strategi Branching & Lingkungan

| Branch | Lingkungan | Tujuan | Kebijakan Promosi |
| :--- | :--- | :--- | :--- |
| `feature/*` | Local Dev | Pengembangan fitur & uji lokal | PR ke `develop` (wajib lolos shift-left & test gate) |
| `develop` | **Staging** | Integrasi, DAST lokal/staging, verifikasi SBOM & policy | PR terverifikasi ke `main` (review + seluruh gate lulus / waiver valid) |
| `main` | **Production** | Rilis stabil dengan image ter-sign, provenance, & runtime hardening | Protected branch, deploy hanya dari artefak terverifikasi |

## 2. Inventaris Baseline Tool

Nilai aktual direkam otomatis oleh `scripts/record_baseline.sh` ke `reports/baseline/environment.json` pada setiap pipeline run. Tabel berikut adalah target baseline, bukan versi yang di-hardcode.

| Komponen | Target Baseline | Keterangan |
| :--- | :--- | :--- |
| OS host | Linux (lokal) / `ubuntu-latest` (CI) | Pipeline berjalan di GitHub-hosted runner |
| Git | Versi terpasang di host/runner | Direkam oleh `record_baseline.sh` |
| Docker Engine | Versi terpasang di host/runner | Direkam, termasuk `docker info` security options |
| Docker Compose | Compose v2 (`docker compose`) | Orkestrasi `api` + `db` + `monitoring` |
| Python | **3.12** | Disamakan antara CI (`setup-python`), image (`python:3.12-alpine`), dan venv lokal |

Untuk merekam snapshot lengkap pada sesi eksekusi aktual:

```bash
make baseline
# atau
./scripts/record_baseline.sh
```

File hasil (`reports/baseline/environment.json`) diunggah sebagai bagian dari artifact `plan-code-evidence` di setiap run CI.

## 3. Batasan Etika & Legalitas Lab

- Seluruh pengujian keamanan dinamis (DAST) dan uji simulasi hanya dijalankan terhadap target lokal / staging milik sendiri (`http://localhost:8000` atau container jaringan terisolasi).
- Kredensial pada konfigurasi contoh bersifat sintetis khusus lab; kredensial nyata tidak boleh disimpan di repositori Git.
- Direktori `reports/`, `sbom/`, dan `keys/` tidak dipublikasikan sebagai web root aplikasi.
- Port aplikasi dipublikasikan hanya ke `127.0.0.1`, dan jaringan database bersifat `internal`.
