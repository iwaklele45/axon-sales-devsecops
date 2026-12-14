# Naskah Video Presentasi DevSecOps (4 Orang) — AXON Sales Analytics

Panduan rekam video presentasi mata kuliah **DevSecOps** untuk proyek **AXON Sales Analytics**, mengikuti siklus 8 tahap (**Plan → Code → Build → Test → Release → Deploy → Operate → Monitor**) dengan prinsip **Security as Code**, **Evidence as Product**, dan **Feedback Loop Berkelanjutan**.

---

## 1. Struktur Pembagian Peran & Estimasi Durasi (~10 Menit)

| Anggota | Peran Presentasi | Tahap | Fokus Utama & Bukti | Estimasi |
| :--- | :--- | :--- | :--- | :---: |
| **Orang 1** | Security Architect & Developer | Intro + Plan & Code | Threat modeling, policy gate, shift-left, secure coding & BI UI | ~2,5 menit |
| **Orang 2** | CI & AppSec Engineer | Build & Test | Gitleaks, Ruff (`S608`), Bandit, 36 pytest + coverage, `pip-audit`, dual SBOM, Trivy, ZAP | ~2,5 menit |
| **Orang 3** | Release & Platform Engineer | Release & Deploy | Gate evaluator, GHCR digest, cosign, provenance, manifest, policy admission | ~2,5 menit |
| **Orang 4** | SRE / SecOps | Operate, Monitor & Closing | Runtime check, rate limit, Prometheus, cAdvisor, Grafana, feedback loop | ~2,5 menit |

---

## 2. Checklist Persiapan Sebelum Rekam

1. Pastikan perubahan terbaru sudah di-push dan workflow **DevSecOps End-to-End Pipeline** hijau di GitHub Actions.
   Untuk menjalankan pipeline tanpa PR, gunakan tombol **Run workflow** (`workflow_dispatch`) pada branch `develop`.
2. Sinkronkan environment lokal & nyalakan stack:
   ```bash
   make env                  # membuat .env dengan password acak
   cp .env.example .env      # isi password lokal
   make venv                 # pastikan pytest-cov & dev tools terbaru terpasang
   make up-monitoring
   make operate-check
   ```
3. Buka tab browser:
   - `http://127.0.0.1:8000` — dashboard AXON Classical Cars (3 tab laporan)
   - `http://127.0.0.1:9090/targets` — Prometheus
   - `http://127.0.0.1:3000` — Grafana
4. Buka file: `README.md`, `docs/evidence.md`, `policy/security-gate.yaml`, `.github/workflows/devsecops.yml`.
5. Siapkan terminal di root proyek.

---

## 3. Naskah Lengkap

### Pembuka & Orang 1 — PLAN & CODE

> **Aksi Layar**: tampilkan diagram 8 tahap, sorot **Plan** dan **Code**.

**Pembuka:**
> "Halo, kami dari kelompok **AXON Sales Analytics**. Repositori awal proyek ini hanya berisi file SQL dan Power BI. Kami mengubahnya menjadi aplikasi dashboard web **AXON Classical Cars : Analysis Report** berbasis **FastAPI + MySQL** (dengan 3 halaman laporan interaktif) yang seluruh siklus pengembangannya menerapkan tiga prinsip: **Security as Code**, **Evidence as Product**, dan **umpan balik berkelanjutan**."

**Plan:**
> "Di tahap Plan kami menetapkan baseline lingkungan, threat model STRIDE, RACI, dan aturan kelulusan rilis sebagai kode di `policy/security-gate.yaml`. Ada tiga keputusan penting:
> 1. **Fail-closed**: kalau report scanner tidak ada, gate dianggap gagal — bukan dilewati.
> 2. **Waiver berbatas waktu**: pengecualian wajib punya owner, kontrol kompensasi, tanggal approve, dan durasi maksimal 30 hari untuk staging / 14 hari untuk production.
> 3. **Staging vs production**: `develop` hanya memblokir CVE image `CRITICAL`, sedangkan `main` memblokir `HIGH` dan `CRITICAL` serta mewajibkan signature."

**Code:**
> "Di tahap Code, `.gitignore` memblokir `.env`, Gitleaks memindai secret, Ruff menjaga kualitas, dan pre-commit menjalankan pemeriksaan yang sama sebelum commit. Di aplikasi (`app/queries.py`, `app/main.py`, `app/static/app.js`):
> - Seluruh query BI dan filter (`Year`, `Continent`, `Country`, `Product Line`) memakai SQL statis dengan parameter binding `%s` dan validasi enum/regex di FastAPI.
> - Dashboard 3 tab dan grafik SVG dirender aman di DOM memakai `createElement` / `createElementNS` dan `textContent` tanpa `innerHTML` maupun inline script/style sehingga lolos CSP ketat (`script-src 'self'; style-src 'self'`).
> - Header `X-Request-ID` dari client divalidasi regex sebelum dipercaya, dan seluruh endpoint `/api/*` dilindungi rate limit di `app/ratelimit.py`."

> **Aksi Layar**: buka `app/queries.py`, `app/main.py`, `app/ratelimit.py`, dan `app/static/app.js`.

---

### Orang 2 — BUILD & TEST *(Peran Kamu)*

> **Aksi Layar**:
> 1. Tampilkan diagram 8 tahap (sorot **Build** & **Test**), lalu buka **GitHub Actions** pada workflow `DevSecOps End-to-End Pipeline` (`.github/workflows/devsecops.yml`).
> 2. Tunjukkan **Job 1 (`1. Plan & Code`)**, **Job 2 (`2. Build, Unit Test, SCA & SBOM`)**, dan langkah DAST di **Job 3 (`3. Staging/Prod Test`)**.

**Build (Job 1 & Job 2):**
> "Saya memegang tahap **Build** dan **Test**, yang seluruh pemeriksaannya berjalan otomatis di GitHub Actions dan menghasilkan artefak bukti (*Evidence as Product*).
> Di **Job 1** dan **Job 2**:
> 1. **Secret Scan, Lint & SAST**: **Gitleaks** memindai riwayat commit (`reports/secret/gitleaks.json`), **Ruff** mengecek kualitas & keamanan kode (`reports/lint/ruff.json`), dan **Bandit** melakukan *Static Application Security Testing* ke `reports/sast/bandit.json` dan `.sarif`.
> 2. **Hardened Container & Digest Pinning**: `Dockerfile` membangun image dari base image `python:3.12-alpine` yang **sudah di-pin SHA-256 digest-nya**, berjalan sebagai user non-root `UID 10001`, serta menonaktifkan header server Uvicorn (`--no-server-header`). Image diekspor sebagai `app-image.tar` agar artifak yang diuji di tahap berikutnya adalah bit-for-bit image yang sama."

**Test (Unit/Security Test, SCA, Dual SBOM, Trivy, DAST & Studi Kasus Nyata):**
> "Masuk ke tahap **Test**, ada beberapa lapisan verifikasi yang kami terapkan:
> 1. **Unit & Security Test + Coverage Gate**: `pytest` menjalankan **36 pengujian** (`tests/test_api.py`, `tests/test_queries.py`, `tests/test_policy_gate.py`, `tests/test_deploy_policy.py`, `tests/test_ratelimit.py`, `tests/test_release.py`) — termasuk menguji 3 endpoint laporan BI baru (`/api/v1/report/overview`, `/products`, `/growth`), penolakan input SQLi/invalid `Continent` (`422`), validasi `X-Request-ID`, dan rate limiter — dengan batas minimum coverage **75%** (`reports/test/junit.xml` & `reports/coverage/coverage.xml`).
> 2. **SCA & Dual SBOM**: `pip-audit` memindai `requirements.txt` (`reports/sca/pip-audit.json`), `cyclonedx-py` membuat SBOM dependency Python (`sbom/sbom.cdx.json`), dan **Trivy** menghasilkan SBOM level container (`sbom/sbom-image.cdx.json`) sekaligus memindai kerentanan OS/library pada `app-image.tar` (`reports/image/trivy.json`).
> 3. **DAST menjadi bagian dari Security Gate**: Di Job 3, pipeline memuat `app-image.tar` yang sama persis (`docker load -i app-image.tar`), menyalakan API + MySQL, lalu menjalankan **OWASP ZAP Passive Baseline** (`reports/dast/zap.json`) terhadap aplikasi dan dashboard 3 halaman yang sedang hidup. `fail_action: false` pada ZAP sengaja dipakai agar keputusan akhir tetap terpusat di `evaluate_gate.py`, yang menilai **9 gate** sekaligus dalam `reports/gate/decision.json`.
>
> Sebagai bukti bahwa gate ini bekerja nyata, selama pengembangan: Ruff `S608` sempat memperingatkan pola string concatenation saat kami menambah filter query laporan baru sehingga langsung kami refactor ke query statis `(%s IS NULL OR ...)`; `pip-audit` sempat memblokir kerentanan `fastapi`/`starlette` sehingga kami upgrade ke `fastapi==0.166.0`; dan Trivy sempat mendeteksi 9 CVE `CRITICAL` pada image Debian sehingga kami bermigrasi ke `python:3.12-alpine` sampai nol temuan."

> **Aksi Layar (Demo Terminal)**: jalankan perintah berikut untuk menunjukkan output lokal `pytest`, `ruff`, `bandit`, `pip-audit`, `cyclonedx-py`, dan `decision.json`.

**Demo:**
```bash
make test
make scan
.venv/bin/python - <<'PY'
import json
d = json.load(open("reports/gate/decision.json"))
print("overall_status:", d["overall_status"])
for c in d["checks"]:
    print(c["gate"], "->", c["status"])
PY
```

> "Perhatikan: `make scan` memakai flag developer `--allow-missing` agar cepat di lokal ketika Trivy atau ZAP belum dijalankan. Di CI maupun lewat `make gate`, `evaluate_gate.py` dipanggil tanpa flag itu (mode *fail-closed*), sehingga bila satu saja dari 9 laporan hilang, statusnya `MISSING` dan pipeline otomatis `FAIL`. Selanjutnya tahap **Release** dan **Deploy** akan dijelaskan oleh rekan saya."

---

### Orang 3 — RELEASE & DEPLOY

> **Aksi Layar**: buka Job 3 dan Job 4, lalu terminal.

**Release:**
> "Sebelum rilis, `evaluate_gate.py` membaca seluruh evidence dan menulis keputusan. Job Release kemudian:
> 1. Menandatangani image dengan **cosign keyless** — tidak ada private key yang disimpan di repo.
> 2. Membuat **build provenance attestation**.
> 3. Menulis `release-manifest.json` yang **membaca** `decision.json`, bukan menulis `PASS` manual.
> 4. Menghitung checksum seluruh evidence dan memverifikasinya lewat `verify_release.py`.
>
> Poin pentingnya: image yang dipindai Trivy, yang diuji ZAP, dan yang ditandatangani adalah **image yang sama**, dibuktikan dengan digest `sha256:...`."

**Demo:**
```bash
python scripts/verify_release.py --env staging
cat reports/release/release-manifest.json
cat reports/release/verification.json
```

**Deploy:**
> "Tahap Deploy adalah policy admission. `verify_deploy_policy.py` memeriksa Dockerfile, Compose, **dan container yang benar-benar berjalan**:
> - user non-root,
> - root filesystem read-only,
> - seluruh capability di-drop,
> - tidak ada `privileged`, host network, host PID, atau Docker socket,
> - jaringan database internal.
>
> Container database memakai user `axon_reader` yang hanya punya hak `SELECT`."

**Demo:**
```bash
make verify-deploy-runtime
# atau:
CID="$(docker compose ps -q api)"
python scripts/verify_deploy_policy.py --container-id "$CID"
docker inspect "$CID" --format 'User={{.Config.User}} Readonly={{.HostConfig.ReadonlyRootfs}} CapDrop={{.HostConfig.CapDrop}}'
```

---

### Orang 4 — OPERATE, MONITOR & FEEDBACK LOOP

> **Aksi Layar**: terminal + dashboard + Prometheus + Grafana.

**Operate:**
> "Setelah deploy, `operate_check.sh` memverifikasi `/health`, `/ready`, security headers, dan `/metrics`. Log ditulis sebagai JSON terstruktur dengan `request_id`. Endpoint analitik dilindungi rate limit; request berlebih mendapat `429` dan `Retry-After`."

**Demo:**
```bash
make operate-check
for i in $(seq 1 3); do curl -s -o /dev/null -w '%{http_code} ' localhost:8000/api/v1/summary; done; echo
```

**Monitor:**
> "Prometheus menyimpan TSDB di volume persisten, men-scrape API dan cAdvisor, lalu Grafana menampilkan dashboard yang di-provision as code. cAdvisor butuh `privileged` dan `/dev/kmsg`, dan itu **hanya** untuk profil monitoring — service API tetap non-root dan read-only. Ini contoh kontrol yang berbeda untuk komponen yang berbeda, bukan satu setelan untuk semua."

**Demo:**
```bash
curl -fsS localhost:9090/-/ready
curl -fsS localhost:8080/metrics | grep container_cpu | head
```

**Closing:**
> "Siklusnya kembali ke Plan: setiap insiden menghasilkan regression test, rule baru, atau waiver yang tercatat. Jadi keamanan bukan gerbang sekali lewat, tetapi umpan balik yang berjalan terus."

---

## 4. Pertanyaan yang Sering Muncul

| Pertanyaan | Jawaban singkat |
| :--- | :--- |
| Kenapa SCA gagal pada semua advisory, bukan hanya CRITICAL? | `pip-audit` tidak mengeluarkan severity, jadi policy dibuat eksplisit: `fail_on_any_vuln: true`. Ini lebih ketat dan dapat dieksekusi, bukan config mati. |
| Bagaimana membuktikan image yang diuji sama dengan yang dirilis? | Build sekali, simpan tar, DAST memuat tar yang sama, dan GHCR digest dicatat di manifest. |
| Apa yang terjadi kalau scanner gagal? | Report tidak ada → status `MISSING` → gate `FAIL`. Tidak ada fail-open. |
| Kenapa cAdvisor privileged? | Metrik kernel/container memerlukannya. Pengecualian hanya untuk profil monitoring; API tetap non-root, read-only, cap drop ALL. |
| Bagaimana menangani CVE yang belum ada patch? | Waiver di `policy/waivers.yaml` dengan owner, kontrol kompensasi, `approved_at`, dan masa berlaku terbatas. Evaluator menolak waiver yang kedaluwarsa atau terlalu lama. |
| Apakah signature menyimpan private key? | Tidak. Cosign keyless memakai OIDC token dari GitHub Actions. |
| Kenapa DAST `fail_action: false`? | Supaya keputusan tunggal berada di gate evaluator, bukan di dua tempat. Report ZAP tetap dibaca dan memblokir `High`. |

---

## 5. Urutan Demo Ringkas (5 Menit)

1. `make test` → tunjukkan 36 test lulus dan coverage (`>= 75%`).
2. `make scan` → tunjukkan `decision.json` dengan 9 gate.
3. `make gate` → mode strict.
4. `python scripts/verify_deploy_policy.py --container-id "$(docker compose ps -q api)"` → `runtime_*` true.
5. `make operate-check` → health, readiness, header, metrics.
6. Buka dashboard, Prometheus `/targets`, Grafana.
7. Buka artifact run CI: `decision.json`, `release-manifest.json`, `checksums.sha256`, `verification.json`.
