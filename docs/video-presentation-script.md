# Naskah Video Presentasi DevSecOps (4 Orang) — AXON Sales Analytics

Panduan rekam video presentasi mata kuliah **DevSecOps** untuk proyek **AXON Sales Analytics**, mengikuti siklus 8 tahap (**Plan → Code → Build → Test → Release → Deploy → Operate → Monitor**) dengan prinsip **Security as Code**, **Evidence as Product**, dan **Feedback Loop Berkelanjutan**.

---

## 1. Struktur Pembagian Peran & Estimasi Durasi (~10 Menit)

| Anggota | Peran Presentasi | Tahap | Fokus Utama & Bukti | Estimasi |
| :--- | :--- | :--- | :--- | :---: |
| **Orang 1** | Security Architect & Developer | Intro + Plan & Code | Threat modeling, policy gate, shift-left, secure coding | ~2,5 menit |
| **Orang 2** | CI & AppSec Engineer | Build & Test | Gitleaks, Ruff, Bandit, pytest + coverage, pip-audit, SBOM, Trivy, ZAP | ~2,5 menit |
| **Orang 3** | Release & Platform Engineer | Release & Deploy | Gate evaluator, GHCR digest, cosign, provenance, manifest, policy admission | ~2,5 menit |
| **Orang 4** | SRE / SecOps | Operate, Monitor & Closing | Runtime check, rate limit, Prometheus, cAdvisor, Grafana, feedback loop | ~2,5 menit |

---

## 2. Checklist Persiapan Sebelum Rekam

1. Pastikan perubahan terbaru sudah di-push dan workflow **DevSecOps End-to-End Pipeline** hijau di GitHub Actions.
   Untuk menjalankan pipeline tanpa PR, gunakan tombol **Run workflow** (`workflow_dispatch`) pada branch `develop`.
2. Nyalakan stack:
   ```bash
   make env                  # membuat .env dengan password acak
   make up-monitoring
   make operate-check
   ```
3. Buka tab browser:
   - `http://127.0.0.1:8000` — dashboard AXON
   - `http://127.0.0.1:9090/targets` — Prometheus
   - `http://127.0.0.1:3000` — Grafana
4. Buka file: `README.md`, `docs/evidence.md`, `policy/security-gate.yaml`, `.github/workflows/devsecops.yml`.
5. Siapkan terminal di root proyek.

---

## 3. Naskah Lengkap

### Pembuka & Orang 1 — PLAN & CODE

> **Aksi Layar**: tampilkan diagram 8 tahap, sorot **Plan** dan **Code**.

**Pembuka:**
> "Halo, kami dari kelompok **AXON Sales Analytics**. Repositori awal proyek ini hanya berisi file SQL dan Power BI. Kami mengubahnya menjadi aplikasi web analytics **FastAPI + MySQL** yang seluruh siklus pengembangannya menerapkan tiga prinsip: **Security as Code**, **Evidence as Product**, dan **umpan balik berkelanjutan**."

**Plan:**
> "Di tahap Plan kami menetapkan baseline lingkungan, threat model STRIDE, RACI, dan aturan kelulusan rilis sebagai kode di `policy/security-gate.yaml`. Ada tiga keputusan penting:
> 1. **Fail-closed**: kalau report scanner tidak ada, gate dianggap gagal — bukan dilewati.
> 2. **Waiver berbatas waktu**: pengecualian wajib punya owner, kontrol kompensasi, tanggal approve, dan durasi maksimal 30 hari untuk staging / 14 hari untuk production.
> 3. **Staging vs production**: `develop` hanya memblokir CVE image `CRITICAL`, sedangkan `main` memblokir `HIGH` dan `CRITICAL` serta mewajibkan signature."

**Code:**
> "Di tahap Code, `.gitignore` memblokir `.env`, Gitleaks memindai secret, Ruff menjaga kualitas, dan pre-commit menjalankan pemeriksaan yang sama sebelum commit. Di aplikasi, semua query memakai parameter binding `%s`, output DOM memakai `textContent` tanpa `innerHTML`, `X-Request-ID` dari client divalidasi sebelum dipercaya, dan endpoint `/api/*` dibatasi rate limit."

> **Aksi Layar**: buka `app/queries.py`, `app/main.py`, `app/ratelimit.py`.

---

### Orang 2 — BUILD & TEST

> **Aksi Layar**: buka GitHub Actions, tunjukkan Job 1 dan Job 2.

**Build:**
> "Job 1 menjalankan Gitleaks, Ruff, Bandit, dan merekam baseline environment. Job 2 menjalankan test dengan coverage, `pip-audit`, dan membuat dua SBOM: dependency Python dan image container. Image dibangun dari base image yang **di-pin dengan digest**, berjalan sebagai non-root, lalu dipindai Trivy."

**Test:**
> "Ada dua hal yang membedakan implementasi ini:
> 1. **DAST menjadi gate.** ZAP dijalankan terhadap stack yang hidup, report-nya disimpan ke `reports/dast/zap.json`, dan `evaluate_gate.py` memblokir alert `High`. Jadi `fail_action: false` di ZAP bukan berarti temuan diabaikan — keputusan tetap diambil oleh gate.
> 2. **Semua gate tercatat di satu file.** `reports/gate/decision.json` memuat sembilan gate: secret, lint, SAST, SCA, SBOM, unit test, Trivy, DAST, dan deploy hardening. Kalau salah satu report hilang, statusnya `MISSING` dan hasilnya `FAIL`."

**Demo:**
```bash
make test
make scan
python - <<'PY'
import json
d = json.load(open("reports/gate/decision.json"))
print(d["overall_status"])
for c in d["checks"]:
    print(c["gate"], c["status"])
PY
```

> "Perhatikan: `make scan` memakai mode developer `--allow-missing` agar cepat di lokal. Di CI, `evaluate_gate.py` dipanggil tanpa flag itu, sehingga tidak ada gate yang boleh hilang."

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

1. `make test` → tunjukkan 33+ test lulus dan coverage.
2. `make scan` → tunjukkan `decision.json` dengan 9 gate.
3. `make gate` → mode strict.
4. `python scripts/verify_deploy_policy.py --container-id "$(docker compose ps -q api)"` → `runtime_*` true.
5. `make operate-check` → health, readiness, header, metrics.
6. Buka dashboard, Prometheus `/targets`, Grafana.
7. Buka artifact run CI: `decision.json`, `release-manifest.json`, `checksums.sha256`, `verification.json`.
