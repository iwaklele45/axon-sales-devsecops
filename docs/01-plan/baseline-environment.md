# Baseline Lingkungan & Strategi Branching (Plan)

Dokumen ini mencatat baseline lingkungan pengembangan, staging, dan production sesuai prinsip reproduktibilitas pada Bab 1 (*Menetapkan Baseline Laboratorium*).

## 1. Strategi Branching & Lingkungan

| Branch | Lingkungan | Tujuan | Kebijakan Promosi |
| :--- | :--- | :--- | :--- |
| `feature/*` | Local Dev | Pengembangan fitur & uji lokal | PR ke `develop` (wajib lolos shift-left & test gate) |
| `develop` | **Staging** | Integrasi, DAST lokal/staging, verifikasi SBOM & policy | PR terverifikasi ke `main` (review + seluruh gate lulus / waiver valid) |
| `main` | **Production** | Rilis stabil dengan image ter-sign, provenance, & runtime hardening | Protected branch, deploy hanya dari artefak terverifikasi |

## 2. Inventaris Baseline Tool (Dicatat Sebelum Eksperimen)

| Komponen | Versi Teramati (Lokal) | Keterangan |
| :--- | :--- | :--- |
| OS Host | macOS (Apple Silicon / Darwin) | Host pengembangan lokal |
| Git | `git` (`/opt/homebrew/bin/git`) | Version control & branch workflow |
| Docker Engine CLI | `29.10.0` | Container runtime & build |
| Docker Compose | `/usr/local/bin/docker-compose` | Orkestrasi multi-container (`api` + `db` + `monitoring`) |
| Python | `3.15.2` / CI target `3.12-slim` | Runtime aplikasi FastAPI & test suite |

> Untuk merekam snapshot lengkap termasuk `docker info --format '{{json .SecurityOptions}}'` pada sesi eksekusi aktual, jalankan `make baseline` (atau `./scripts/record_baseline.sh`) yang menyimpan output ke `reports/baseline/environment.json`.

## 3. Batasan Etika & Legalitas Lab

- Seluruh pengujian keamanan dinamis (DAST) dan uji simulasi hanya dijalankan terhadap target lokal / staging milik sendiri (`http://localhost:8000` atau container jaringan terisolasi).
- Kredensial pada konfigurasi contoh bersifat sintetis khusus lab; kredensial nyata tidak boleh disimpan di repositori Git.
- Direktori `reports/`, `sbom/`, dan `keys/` tidak dipublikasikan sebagai web root aplikasi.
