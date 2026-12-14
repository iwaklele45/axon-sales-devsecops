# Naskah Video Presentasi DevSecOps (4 Orang) — AXON Sales Analytics

Dokumen ini disusun sebagai panduan rekam video presentasi mata kuliah **DevSecOps** untuk proyek **AXON Sales Analytics**, mengikuti siklus 8 tahap (**Plan → Code → Build → Test → Release → Deploy → Operate → Monitor**) dengan prinsip inti **Security as Code**, **Evidence as Product**, dan **Feedback Loop Berkelanjutan**.

---

## 1. Struktur Pembagian Peran & Estimasi Durasi (~9–10 Menit)

| Anggota | Peran Presentasi | Tahap pada Siklus | Fokus Utama & Bukti | Estimasi |
| :--- | :--- | :--- | :--- | :---: |
| **Orang 1** | Security Architect & Developer | **Intro + Plan & Code** | Konteks transformasi, Threat Modeling, Policy Gate, *Shift-Left* & Secure Coding | ~2,5 menit |
| **Orang 2** | CI & AppSec Engineer | **Build & Test** | GitHub Actions, SAST (Bandit), Secret Scan (Gitleaks), Unit Test, SCA (`pip-audit`), SBOM (CycloneDX), Trivy, DAST (ZAP) | ~2,5 menit |
| **Orang 3** | Release & Platform Engineer | **Release & Deploy** | Gate Evaluator (`develop` vs `main`), Release Manifest & SHA-256 Checksum, Container & DB Hardening (`verify_deploy_policy.py`) | ~2 menit |
| **Orang 4** | SRE / SecOps | **Operate, Monitor & Closing** | Runtime verification (`operate_check.sh`), Prometheus + cAdvisor + Grafana, Incident Runbook & Feedback Loop ke Plan/Code | ~2,5 menit |

---

## 2. Checklist Persiapan Sebelum Mulai Rekam

1. **Pastikan perubahan terbaru sudah di-push ke `develop`**:
   - Pastikan tab **GitHub Actions** di browser sudah terbuka pada workflow `DevSecOps End-to-End Pipeline` (`.github/workflows/devsecops.yml`) dengan status hijau.
2. **Nyalakan stack aplikasi dan monitoring lokal**:
   ```bash
   make up-monitoring
   make operate-check
   ```
3. **Buka tab browser & file berikut sebelum record**:
   - Gambar diagram **Siklus DevSecOps dan Umpan Balik Keamanan** (dipakai sebagai slide pembuka dan slide transisi antar-pembicara).
   - `http://127.0.0.1:8000` (Dashboard Web AXON Sales Analytics — klik beberapa filter supaya metrik request dan grafik Grafana terisi).
   - `http://127.0.0.1:9090/targets` (Prometheus Targets).
   - `http://127.0.0.1:3000` (Grafana Dashboard `AXON Sales - DevSecOps Overview`).
   - Terminal di direktori root proyek.

---

## 3. Naskah Lengkap per Pembicara

### Pembuka & Orang 1 — **PLAN & CODE** (*Shift-Left & Security by Design*)

> **Aksi Layar**: Tampilkan diagram 8 tahap DevSecOps sambil menyorot bagian **Plan** dan **Code**.

**Naskah (Pembuka):**
> "Halo, kami dari kelompok proyek **AXON Sales Analytics**. Pada video ini kami mempresentasikan implementasi **DevSecOps end-to-end** dari tahap **Plan** hingga **Monitor**, bukan hanya hasil aplikasi di sisi akhir. Proyek awal repositori ini sebenarnya hanya kumpulan file SQL statis (`Axon SQL.sql` dan `Axon sales - Mysql Database.sql`) serta file BI. Kami mentransformasikannya menjadi aplikasi web analytics berbasis **FastAPI + MySQL** yang seluruh siklus pengembangannya menerapkan tiga prinsip: **Security as Code**, **Evidence as Product**, dan **umpan balik berkelanjutan**."

**Naskah (Tahap Plan):**
> "Saya memegang tahap **Plan** dan **Code**. Pada tahap **Plan**, keamanan sudah dirancang sebelum aplikasi dijalankan:
> 1. Pertama, kami mencatat baseline lingkungan kerja di `docs/01-plan/baseline-environment.md` menggunakan skrip `scripts/record_baseline.sh`.
> 2. Kedua, kami menyusun threat modeling di `docs/01-plan/threat-model.md` dan pembagian tanggung jawab RACI di `docs/01-plan/governance-and-gates.md`.
> 3. Ketiga, aturan kelulusan rilis kami tulis sebagai kode di `policy/security-gate.yaml`, lengkap dengan pemisahan aturan untuk branch `develop` sebagai **staging** dan `main` sebagai **production**. Jika ada CVE yang belum punya patch upstream, pengecualian tidak boleh mematikan scanner, melainkan wajib dicatat dengan *risk owner*, kontrol kompensasi, dan masa kedaluwarsa di `policy/waivers.yaml`."

> **Aksi Layar**: Buka sekilas `policy/security-gate.yaml`, lalu buka `.pre-commit-config.yaml`, `app/queries.py`, dan `app/main.py`.

**Naskah (Tahap Code):**
> "Masuk ke tahap **Code**, kami menerapkan kontrol *Shift-Left* langsung di sisi developer:
> - File sensitif seperti `.env` diblokir oleh `.gitignore`, dan kami menyediakan `.env.example` berisi placeholder sintetis.
> - Melalui `.pre-commit-config.yaml` dan `.gitleaks.toml`, sebelum kode di-commit, sistem mengecek kebocoran secret, linting dengan **Ruff**, dan SAST awal dengan **Bandit**.
> - Di level kode aplikasi, seluruh query SQL di `app/queries.py` menggunakan parameter binding `%s` untuk mencegah SQL Injection. Pada `app/main.py`, middleware menambahkan header keamanan seperti `Content-Security-Policy`, `X-Frame-Options: DENY`, dan `X-Content-Type-Options: nosniff`. Sedangkan di sisi frontend (`app/static/app.js`), DOM dirender menggunakan `textContent` dan `createElement` tanpa `innerHTML` untuk mencegah XSS. Selanjutnya tahap **Build** dan **Test** akan dijelaskan oleh rekan saya."

---

### Orang 2 — **BUILD & TEST** (*CI Pipeline, SAST, SCA, SBOM, Image Scan & DAST*)

> **Aksi Layar**: Tampilkan diagram (sorot **Build** & **Test**), lalu pindah ke tab **GitHub Actions** (`.github/workflows/devsecops.yml`) dan terminal.

**Naskah (Tahap Build):**
> "Terima kasih. Saya melanjutkan ke tahap **Build** dan **Test**, di mana semua pemeriksaan diotomatiskan pada GitHub Actions di `.github/workflows/devsecops.yml` dan setiap tahap menghasilkan artefak bukti (*Evidence as Product*).
> Pada **Job 1 (`1. Plan & Code (Secrets, Lint, SAST)`)**:
> - Setiap ada push atau pull request ke branch `develop` atau `main`, pipeline menjalankan **Gitleaks** untuk memindai riwayat commit dari kebocoran credential.
> - Dilanjutkan dengan **Ruff** untuk kualitas kode dan **Bandit** untuk *Static Application Security Testing* (SAST), yang menghasilkan laporan `reports/sast/bandit.json` dan format SARIF."

> **Aksi Layar**: Buka Job 2 (`build-test-sca-sbom`) dan Job 3 bagian ZAP DAST di GitHub Actions, lalu jalankan perintah lokal di terminal:
> `make test && make scan`

**Naskah (Tahap Test & Studi Kasus Nyata Gate):**
> "Pada **Job 2 (`2. Build, Unit Test, SCA & SBOM`)** dan **Job 3**:
> 1. **Unit & Security Test**: `pytest` menjalankan pengujian endpoint, parameterized query, dan logika policy gate, menghasilkan `reports/test/junit.xml`.
> 2. **SCA & SBOM**: `pip-audit` memindai kerentanan library di `requirements.txt` (`reports/sca/pip-audit.json`), dan `cyclonedx-py` menghasilkan **SBOM** berformat CycloneDX di `sbom/sbom.cdx.json`.
> 3. **Container Build & Trivy**: `Dockerfile` membangun image menggunakan base image minimal `python:3.12-alpine` dengan user non-root `appuser`, lalu hasilnya dipindai oleh **Trivy** (`reports/image/trivy.json`).
> 4. **DAST**: Pada Job 3, pipeline menyalakan stack MySQL + API terisolasi lalu menjalankan **OWASP ZAP Passive Baseline** (`zaproxy/action-baseline`) untuk memeriksa aplikasi yang sedang berjalan.
>
> Hal penting yang sempat kami alami langsung: *security gate* ini benar-benar sempat memblokir pipeline kami saat `pip-audit` menemukan kerentanan di `fastapi` versi lama dan saat **Trivy** mendeteksi 9 CVE `CRITICAL` pada base image Debian `slim-bookworm`. Dari situ kami melakukan remediasi dengan meng-upgrade `fastapi==0.166.0` dan bermigrasi ke `python:3.12-alpine` sampai seluruh scan bersih. Selanjutnya tahap **Release** dan **Deploy** akan dijelaskan oleh rekan saya."

---

### Orang 3 — **RELEASE & DEPLOY** (*Security Gate, Provenance & Policy Admission*)

> **Aksi Layar**: Tampilkan diagram (sorot **Release** & **Deploy**), lalu tunjukkan `scripts/evaluate_gate.py`, hasil `make verify-deploy`, `docker-compose.yml`, dan `db/init/02-least-privilege.sh`.

**Naskah (Tahap Release):**
> "Terima kasih. Saya masuk ke tahap **Release** dan **Deploy** yang berfungsi sebagai gerbang kendali sebelum aplikasi dijalankan ke lingkungan target.
> Pada tahap **Release**:
> - Skrip `scripts/evaluate_gate.py` membaca seluruh laporan bukti dari tahap sebelumnya — mulai dari Bandit, `pip-audit`, CycloneDX SBOM, hingga Trivy — lalu mengevaluasinya secara otomatis terhadap kebijakan `policy/security-gate.yaml` dan `policy/waivers.yaml` sesuai environment (`develop` untuk staging, `main` untuk production).
> - Jika seluruh gate lolos, **Job 4 (`4. Release Assurance`)** pada GitHub Actions membuat `reports/release/release-manifest.json` berisi metadata branch, commit SHA, format SBOM, dan keputusan gate, serta menghitung hash integritas `reports/release/checksums.sha256` sebagai bukti provenance artefak rilis."

> **Aksi Layar**: Jalankan di terminal:
> `.venv/bin/python scripts/evaluate_gate.py --env staging`
> `make verify-deploy`
> Lalu tampilkan bagian `services.api` dan `networks.backend` di `docker-compose.yml`.

**Naskah (Tahap Deploy):**
> "Pada tahap **Deploy**, kami menerapkan *Policy Admission & Container Hardening*. Sebelum stack dipercaya untuk berjalan, skrip `scripts/verify_deploy_policy.py` memeriksa `Dockerfile`, `docker-compose.yml`, dan menghasilkan bukti di `reports/deploy/policy-check.json`. Kontrol yang kami tegakkan meliputi:
> 1. Container API berjalan sebagai user non-root (`UID 10001`), bukan `root`.
> 2. Root filesystem bersifat `read_only: true`, semua Linux capabilities dihapus dengan `cap_drop: [ALL]`, dan opsi `no-new-privileges: true` diaktifkan.
> 3. Tidak ada mount `/var/run/docker.sock` untuk mencegah eskalasi hak akses ke host Docker.
> 4. Jaringan `backend` di-set `internal: true` sehingga database MySQL tidak terekspos ke luar, dan akun aplikasi `axon_reader` pada `db/init/02-least-privilege.sh` hanya diberi hak akses `SELECT` (*least privilege*).
>
> Berikutnya, tahap **Operate**, **Monitor**, serta **Feedback Loop** akan ditutup oleh rekan saya."

---

### Orang 4 — **OPERATE, MONITOR & FEEDBACK LOOP** (*Runtime Security, Observability & Closing*)

> **Aksi Layar**: Tampilkan diagram (sorot **Operate**, **Monitor**, dan panah kembali ke **Plan**). Buka terminal untuk `make operate-check`, lalu buka tab browser Dashboard AXON (`http://127.0.0.1:8000`), Prometheus (`http://127.0.0.1:9090`), dan Grafana (`http://127.0.0.1:3000`).

**Naskah (Tahap Operate):**
> "Terima kasih. Setelah di-deploy, keamanan tidak berhenti — di sinilah prinsip *Shift-Right* pada tahap **Operate** dan **Monitor** bekerja.
> Pada tahap **Operate**, aplikasi dashboard web AXON Sales Analytics berjalan di `http://127.0.0.1:8000` dengan endpoint liveness `/health`, readiness `/ready` yang menguji koneksi ke MySQL `classicmodels`, dan `/metrics`. Setiap request dicatat sebagai log JSON terstruktur dengan `request_id` tanpa membocorkan kredensial atau stack trace SQL.
> Setelah deployment lokal, kami menjalankan `make operate-check` (`scripts/operate_check.sh`) untuk memverifikasi secara otomatis bahwa `/health` dan `/ready` merespons normal, security headers terpasang, dan metrik tersedia — lalu menyimpannya ke `reports/operate/runtime-check.json`."

> **Aksi Layar**: Tunjukkan output `make operate-check`, buka UI AXON Sales (`http://127.0.0.1:8000`), lalu buka **Prometheus** (`/targets` dan `/alerts`) serta **Grafana** (`AXON Sales - DevSecOps Overview`).

**Naskah (Tahap Monitor & Feedback Loop):**
> "Pada tahap **Monitor**, stack observabilitas (`make up-monitoring`) menggabungkan **Prometheus**, **cAdvisor**, dan **Grafana** yang seluruh konfigurasinya dikelola sebagai kode di folder `monitoring/`:
> - Prometheus mengumpulkan metrik aplikasi dari `/metrics` (`axon_http_requests_total`, `axon_http_request_duration_seconds`, `axon_db_errors_total`) serta memiliki rule peringatan di `monitoring/alert-rules.yml` jika rasio error 5xx atau error database meningkat.
> - **cAdvisor** memantau penggunaan CPU, working set memory, dan network I/O tiap container tanpa perlu me-mount `docker.sock` pada aplikasi, lalu divisualisasikan di dashboard Grafana.
>
> Yang paling penting sesuai `docs/02-code-to-operate/runbook-and-evidence.md` adalah **umpan balik kembali ke Plan dan Code**:
> Sebagai contoh nyata saat pengembangan, ketika endpoint `/ready` sempat mengembalikan error `500` saat autentikasi ke MySQL 8.4, kami melakukan triage dari log runtime, menemukan kebutuhan paket `cryptography` untuk `caching_sha2_password`, lalu menambahkannya ke `requirements.txt`. Begitu juga ketika metrik cAdvisor di Grafana sempat kosong karena Docker Desktop tidak melabeli `name` tanpa `docker.sock`, kami menyesuaikan query PromQL pada dashboard provisioning as code di `monitoring/grafana/dashboards/axon-devsecops-overview.json`.
> Setiap pembelajaran dari runtime selalu dikembalikan menjadi perbaikan kode, penambahan test di `tests/`, dan pembaruan threat model — sehingga siklus DevSecOps terus berputar."

**Naskah (Penutup):**
> "Demikian presentasi implementasi DevSecOps pada proyek **AXON Sales Analytics** dari tahap **Plan** hingga **Monitor**. Seluruh konfigurasi, skrip verifikasi, workflow CI/CD, dan dokumen bukti tersedia di repositori GitHub kami pada branch `develop` dan `main`. Terima kasih."

---

## 4. Antisipasi Pertanyaan Singkat Saat Evaluasi / Tanya-Jawab

- **Kenapa tidak pakai satu job saja di CI?**
  Pemisahan 4 job (`plan-and-code-shift-left`, `build-test-sca-sbom`, `dast-and-security-gate`, `release-assurance`) menerapkan konsep *fail-fast*: jika ada secret bocor atau error syntax di tahap awal, pipeline langsung berhenti sebelum menghabiskan waktu membangun image Docker atau menjalankan DAST.
- **Bagaimana perbedaan staging (`develop`) dan production (`main`)?**
  Diatur di `policy/security-gate.yaml`: `develop` memblokir `CRITICAL` pada SCA dan image scan dengan masa waiver maksimal 30 hari, sedangkan `main` memblokir `HIGH` dan `CRITICAL` dengan masa waiver maksimal 14 hari serta menonaktifkan `/docs` Swagger saat `APP_ENV=production` di `app/main.py`.
- **Apa bukti paling nyata bahwa pipeline bukan cuma formalitas?**
  Temuan nyata yang sempat memblokir pipeline dan runtime: upgrade `fastapi==0.166.0` akibat temuan CVE `pip-audit`, migrasi base image dari `slim-bookworm` ke `python:3.12-alpine` akibat 9 CVE `CRITICAL` dari Trivy, serta penambahan `cryptography==51.0.1` setelah verifikasi `/ready` mendeteksi kegagalan autentikasi MySQL 8.4.
