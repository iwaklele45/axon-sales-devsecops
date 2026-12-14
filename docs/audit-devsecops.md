# Audit Implementasi DevSecOps — Axon Sales Analytics

**Repo:** `iwaklele45/axon-sales-devsecops`
**Branch yang diaudit:** `origin/develop` @ `86a1f1e`
**Tanggal audit:** 14 Desember 2026
**Ruang lingkup:** 8 tahap siklus DevSecOps (Plan → Code → Build → Test → Release → Deploy → Operate → Monitor) + kesesuaian dengan policy internal.

> Dokumen ini **tidak mengubah kode apa pun**. Semua temuan di bawah berasal dari pembacaan source, konfigurasi, riwayat CI, dan artifact run publik.
>
> **Catatan:** referensi `file:line` merujuk pada commit `86a1f1e` (kondisi sebelum perbaikan). Perubahan tindak lanjut dijelaskan pada Bagian 7.

---

## 0. Ringkasan Eksekutif

Implementasi sudah berada di level yang jauh di atas rata-rata tugas: pipeline 4 job berjalan hijau, gate pernah benar-benar memblokir rilis, container di-hardening, dan query SQL sudah parameterized. Yang kurang bukan "apakah DevSecOps dipakai", melainkan **konsistensi antara policy yang ditulis dan kontrol yang benar-benar dieksekusi**, plus **beberapa konfigurasi runtime yang akan gagal saat demo**.

| Aspek | Nilai | Alasan singkat |
|---|---|---|
| Kelengkapan 8 tahap | 6/8 | Release dan Monitor belum benar-benar berjalan sesuai klaim |
| Kekuatan gate | 5/10 | 4 dari 9 gate di policy tidak dievaluasi; 1 gate bisa lolos saat report hilang |
| Hardening runtime | 8/10 | Sangat baik untuk service `api`; profil monitoring bermasalah |
| Kualitas evidence | 6/10 | Artifact ada, tapi tidak lengkap dan tidak terhubung ke keputusan |
| Kualitas dokumentasi | 7/10 | Isi bagus, ada drift dan path lokal yang tertinggal |

**Tiga hal yang paling perlu dibereskan sebelum dinilai:**
1. Release mengklaim signature + provenance + digest, tetapi tidak ada satu pun yang dijalankan.
2. Gate bisa PASS walaupun Trivy atau DAST tidak menghasilkan report.
3. `prometheus` memakai anonymous volume sehingga data monitoring tidak persisten dan tidak bisa diaudit.

---

## 1. Bukti Kondisi

### 1.1 Snapshot repository

`origin/develop` berisi 45 file. Struktur inti:

```
.github/workflows/devsecops.yml     # 1 workflow, 4 job
app/                                # FastAPI + static dashboard
db/init/02-least-privilege.sh       # user MySQL SELECT-only
policy/security-gate.yaml           # 9 gate + waiver policy
policy/waivers.yaml                 # kosong (belum ada waiver)
scripts/evaluate_gate.py            # evaluator gate
scripts/verify_deploy_policy.py     # cek hardening statis
scripts/operate_check.sh            # verifikasi runtime
scripts/record_baseline.sh          # baseline environment
monitoring/                         # Prometheus + Grafana + alert rules
tests/                              # 3 file test
docs/                               # Plan, runbook, naskah video
```

Catatan penting: **`origin/main` masih berada di `58bbee5 Initial Commit`** — belum pernah menerima kode aplikasi. Artinya jalur "production" (signature wajib, SCA HIGH+CRITICAL, deploy dari artefak terverifikasi) **belum pernah dijalankan sama sekali**.

### 1.2 Riwayat CI (via GitHub API)

| Run | Branch | Event | Hasil | Bukti |
|---|---|---|---|---|
| #1 | develop | push | **failure** | Job 2 gagal di "Set up job" (infrastruktur runner) |
| #2 | develop | push | **failure** | Job 3 gagal di **"Evaluate Security Gate & Waivers"** → gate benar-benar blocking |
| #3 | develop | push | success | Perbaikan penanganan artifact |
| #4 | feat/add-cadvisor-and-grafana-services | pull_request | success | PR gate berjalan |
| #5 | develop | push | success | Merge PR #1 |
| #6 | develop | push | success | 4/4 job hijau, 2026-12-14 |

Run #6 detail job:

| Job | Durasi | Status |
|---|---|---|
| 1. Plan & Code (Secrets, Lint, SAST) | 32 s | success |
| 2. Build, Unit Test, SCA & SBOM | 59 s | success |
| 3. Staging/Prod Test (DAST & Security Gate) | 111 s | success |
| 4. Release Assurance (Manifest, Checksum & Provenance) | 10 s | success |

### 1.3 Artifact run #6

| Artifact | Ukuran | Isi |
|---|---|---|
| `gitleaks-results.sarif` | 6.8 KB | hasil secret scan |
| `sast-reports` | 401 B | `bandit.json` (0 findings) + `bandit.sarif` |
| `build-sca-sbom-evidence` | 23.8 KB | `reports/test`, `reports/sca`, `reports/image`, `sbom/` |
| `zap_scan` | 22.8 KB | report ZAP — **di-upload otomatis, tidak dibaca gate** |
| `gate-and-deploy-evidence` | 696 B | `decision.json` + `policy-check.json` |
| `release-assurance-develop` | 25.7 KB | manifest + checksums + seluruh evidence |

### 1.4 Cara mereproduksi audit ini

```bash
# Lihat seluruh file di branch develop tanpa checkout
git fetch origin
git ls-tree -r --name-only origin/develop

# Baca file tertentu
git show origin/develop:.github/workflows/devsecops.yml

# Riwayat pipeline
curl -s https://api.github.com/repos/iwaklele45/axon-sales-devsecops/actions/runs
```

---

## 2. Penilaian per Tahap

| #   | Tahap       | Status | Yang sudah benar                                                       | Yang belum                                                                                           |
| --- | ----------- | ------ | ---------------------------------------------------------------------- | ---------------------------------------------------------------------------------------------------- |
| 1   | **Plan**    | ✅      | Baseline, threat model STRIDE, RACI, gate policy, waiver rules         | Baseline tidak dijalankan di CI; threat model tidak menyebut identitas (konsekuensi keputusan scope) |
| 2   | **Code**    | ✅      | Gitleaks, Ruff, pre-commit, SQL parameterized, DOM `textContent`       | Tidak ada coverage; allowlist Gitleaks terlalu lebar                                                 |
| 3   | **Build**   | ✅      | Non-root, SAST JSON+SARIF, SCA, CycloneDX SBOM, Trivy                  | Image tidak di-push, tidak digest-pinned; SBOM hanya Python                                          |
| 4   | **Test**    | ⚠️     | 3 file test, negative test SQLi/error leak, ZAP baseline               | Hasil DAST tidak dipakai gate; tidak ada test authz (karena tidak ada auth)                          |
| 5   | **Release** | ❌      | Manifest + checksum dibuat                                             | Tidak ada signature, provenance, digest; manifest hardcode PASS                                      |
| 6   | **Deploy**  | ⚠️     | Cek hardening statis, compose hardened, DB least privilege             | Tidak ada deploy nyata; cek policy terlalu lemah; profil monitoring rusak                            |
| 7   | **Operate** | ✅      | `/health`, `/ready`, `/metrics`, JSON log, runbook, `operate_check.sh` | Rate limit tidak ada; `/metrics` publik                                                              |
| 8   | **Monitor** | ⚠️     | Prometheus + Grafana + cAdvisor + alert rules                          | Prometheus tidak akan hidup; tidak pernah dieksekusi di CI                                           |

### 2.1 Plan

**Sudah benar.** `docs/01-plan/threat-model.md` memakai STRIDE dan memetakan T-01..T-06 ke tahap kontrol. `docs/01-plan/governance-and-gates.md` punya RACI dan aturan waiver yang jelas. `policy/security-gate.yaml` memisahkan staging/production. Ini bagian terkuat dari proyek.

**Kurang.** `scripts/record_baseline.sh` tidak dipanggil di workflow mana pun, sehingga `reports/baseline/environment.json` tidak pernah ikut artifact. Untuk tahap yang seluruh klaimnya "baseline dulu", ini justru evidence yang hilang.

### 2.2 Code

**Sudah benar.** `app/queries.py` memakai `%s` di semua tempat; `app/main.py:109-118` memasang CSP ketat; `app/static/app.js` memakai `createElement` + `textContent` (tidak ada `innerHTML`); input divalidasi Pydantic (`ge/le`, `pattern`, `Enum`).

**Kurang.** Tidak ada pengukuran coverage, dan `.gitleaks.toml` mem-allowlist seluruh `docs/` sehingga secret yang tidak sengaja masuk dokumentasi tidak akan terdeteksi.

### 2.3 Build

**Sudah benar.** `Dockerfile` non-root (`USER 10001:10001`), dependency di-pin, Bandit menghasilkan JSON + SARIF, `pip-audit` dan CycloneDX berjalan, Trivy memindai image hasil `docker save`.

**Kurang.** Image tidak pernah dipush ke registry, base image memakai tag mutable (`python:3.12-alpine`), dan SBOM hanya memuat paket Python — paket OS di dalam Alpine tidak tercatat.

### 2.4 Test

**Sudah benar.** `tests/test_api.py` menguji security header, penolakan SQLi, dan bahwa error DB tidak membocorkan internal. `tests/test_policy_gate.py` menguji waiver kedaluwarsa. Ini test yang tepat sasaran, bukan sekadar test bahagia.

**Kurang.** ZAP dijalankan dengan `fail_action: false` dan hasilnya tidak pernah dibaca `evaluate_gate.py`, sehingga `dast_baseline.fail_on_risk: ["High"]` di policy tidak berefek.

### 2.5 Release

**Ini tahap paling lemah.** Lihat P0-01 dan P0-02.

### 2.6 Deploy

**Sudah benar.** `docker-compose.yml:32-67` adalah contoh hardening yang serius: `read_only`, `cap_drop: ALL`, `no-new-privileges`, `mem_limit`, `cpus`, tmpfs `noexec`, dan `backend` network `internal: true`. `db/init/02-least-privilege.sh` hanya memberi `SELECT`.

**Kurang.** `verify_deploy_policy.py` hanya membaca teks, tidak memeriksa container yang benar-benar berjalan, dan tidak mengecek `privileged` maupun `user:` di compose.

### 2.7 Operate

**Sudah benar.** Structured JSON log dengan `request_id`, `/ready` yang benar-benar menyentuh MySQL, dan `operate_check.sh` yang menyimpan bukti ke JSON.

**Kurang.** Tidak ada rate limit pada endpoint analitik yang menjalankan `GROUP BY` atas seluruh tabel.

### 2.8 Monitor

**Sudah benar.** `monitoring/prometheus.yml` scrape `api:8000` dan `cadvisor:8080`; ada dua alert rule yang relevan; Grafana di-provision as code.

**Kurang.** Konfigurasi Prometheus memakai anonymous volume sehingga data tidak persisten (P0-05), dan tahap ini tidak pernah dieksekusi di pipeline sehingga tidak ada evidence otomatis.

---

## 3. Temuan Prioritas

Format tiap temuan: **lokasi → kondisi → kenapa masalah → di mana bisa jadi masalah → perbaikan → kriteria lulus.**

### P0-01 — Policy Release menuntut signature, provenance, dan digest, tetapi tidak satu pun dijalankan

**Lokasi**
- `policy/security-gate.yaml:42-46`
- `.github/workflows/devsecops.yml:9-13`, `:94-106`, `:223-240`

**Kondisi saat ini**

Policy menyatakan:

```yaml
release:
  require_image_digest: true
  require_signature_staging: false
  require_signature_production: true
  require_provenance: true
```

Workflow hanya melakukan:

```yaml
docker build -t axon-sales-analytics:${{ github.sha }} .
docker save ... -o /tmp/app-image.tar
sha256sum /tmp/app-image.tar > reports/image/image.sha256
```

Tidak ada `docker push`, tidak ada registry, tidak ada `cosign sign`, tidak ada `actions/attest-build-provenance`. Permission `id-token: write` dan `attestations: write` sudah dideklarasikan di baris 12-13 tetapi **tidak dipakai oleh step mana pun**.

**Kenapa ini masalah**

1. **Policy menjadi dekoratif.** Dokumen tata kelola menjanjikan kontrol yang tidak ada. Kalau dosen/reviewer menelusuri klaim "image ter-sign dan punya provenance", tidak akan ada artifact yang bisa ditunjukkan.
2. **`image.sha256` bukan image digest.** Yang di-hash adalah file tar hasil `docker save`. Nilai ini berubah setiap kali build dijalankan ulang (timestamp layer, urutan tar), dan tidak bisa dipakai untuk `docker pull`. Jadi `require_image_digest: true` tidak terpenuhi secara teknis.
3. **Signature adalah satu-satunya kontrol yang membedakan `main` dari `develop`.** Tanpa itu, seluruh pemisahan staging/production di policy hanya berbeda di daftar severity.

**Di mana ini bisa jadi masalah**

- **Saat penilaian:** pertanyaan "tunjukkan bukti image sudah ditandatangani" tidak bisa dijawab. Ini pertanyaan yang sangat wajar untuk tahap Release.
- **Saat insiden supply chain:** tanpa signature dan provenance, tidak ada cara membuktikan image yang berjalan di produksi berasal dari commit dan pipeline yang benar. Ini inti dari SLSA/provenance.
- **Saat rollback:** tanpa digest immutable, rollback harus rebuild dari commit lama, yang berarti artifact baru — bukan artifact yang pernah lolos gate.

**Perbaikan**

1. Push ke GHCR: `docker/build-push-action` dengan `push: true` pada `develop`/`main`, output `digest`.
2. Trivy dan DAST memakai `ghcr.io/...@sha256:<digest>` yang sama.
3. `cosign sign --yes ghcr.io/...@<digest>` (keyless, memakai `id-token: write`).
4. `actions/attest-build-provenance` dengan `subject-digest`.
5. Simpan `image_digest` di `release-manifest.json`.
6. Tambahkan `cosign verify` di Deploy gate.

**Kriteria lulus**

- `release-manifest.json` memuat `image_digest` yang identik dengan referensi yang dipakai Trivy dan DAST.
- `cosign verify` sukses di job deploy.
- Gate `main` FAIL jika signature tidak ada.

---

### P0-02 — Manifest rilis menulis `gate_decision: "PASS"` secara hardcode

**Lokasi:** `.github/workflows/devsecops.yml:230-239`

**Kondisi saat ini**

```yaml
cat > reports/release/release-manifest.json <<EOF
{
  "project": "axon-sales-devsecops",
  ...
  "gate_decision": "PASS"
}
EOF
```

**Kenapa ini masalah**

Nilai `PASS` adalah **string literal**, bukan hasil pembacaan `reports/gate/decision.json`. Saat ini job memang hanya berjalan jika job sebelumnya sukses, jadi nilainya kebetulan benar. Tetapi:

1. Manifest tidak membuktikan apa pun — ia hanya mengulang asumsi.
2. Jika nanti gate diubah menjadi non-blocking, atau `evaluate_gate.py` gagal menulis file, manifest tetap akan bilang PASS.
3. `checksums.sha256` (baris 240) menghitung hash manifest yang isinya tidak terverifikasi. Integritas file terjaga, tetapi **kebenaran isinya tidak**.

**Di mana ini bisa jadi masalah**

- Saat audit eksternal: reviewer membandingkan `decision.json` dengan manifest dan menemukan bahwa manifest tidak mereferensikan check apa pun.
- Saat waiver dipakai: manifest tidak mencatat waiver mana yang aktif, sehingga tidak ada jejak risiko yang diterima pada rilis tersebut.

**Perbaikan**

Ganti heredoc dengan pembacaan file:

```bash
python - <<'PY'
import json, pathlib, os
decision = json.loads(pathlib.Path("reports/gate/decision.json").read_text())
deploy = json.loads(pathlib.Path("reports/deploy/policy-check.json").read_text())
manifest = {
    "project": "axon-sales-devsecops",
    "environment": os.environ["ENV_NAME"],
    "branch": os.environ["GITHUB_REF_NAME"],
    "commit": os.environ["GITHUB_SHA"],
    "image_digest": os.environ["IMAGE_DIGEST"],
    "gate_decision": decision["overall_status"],
    "gate_checks": decision["checks"],
    "active_waivers": decision["active_waivers"],
    "deploy_policy": deploy["overall_status"],
}
pathlib.Path("reports/release/release-manifest.json").write_text(json.dumps(manifest, indent=2))
PY
```

**Kriteria lulus:** mengubah `decision.json` menjadi `FAIL` membuat manifest ikut `FAIL`; unit test menutupi perilaku ini.

---

### P0-03 — Report Trivy yang hilang membuat gate PASS diam-diam

**Lokasi:** `scripts/evaluate_gate.py:131-154`

**Kondisi saat ini**

```python
# 4. Container image scan (Trivy, optional in unit-only mode unless file exists)
trivy_path = reports_dir / "image" / "trivy.json"
if trivy_path.exists():
    ...
```

Tidak ada blok `else`. Jika file tidak ada, tidak ada entry `container_image_trivy` di `checks`, dan `overall_pass` tetap `True`.

**Kenapa ini masalah**

Ini adalah **fail-open**, pola yang paling berbahaya di security gate. Scanner yang crash, kehabisan disk, atau di-skip karena kondisi `if:` akan menghasilkan "tidak ada temuan" yang tidak bisa dibedakan dari "tidak ada scan".

Bandingkan dengan SAST (baris 89-91) dan SCA (baris 116-118) yang sudah benar: keduanya menambahkan status `MISSING` dan men-set `overall_pass = False`. Trivy adalah satu-satunya gate yang tidak mengikuti pola tersebut.

**Di mana ini bisa jadi masalah**

- `trivy-action` gagal mengunduh DB vulnerability (rate limit, network) → step tetap "success" karena output kosong, gate PASS, image rentan lolos.
- Seseorang menghapus step Trivy untuk mempercepat CI → tidak ada yang gagal.
- Di `main`, ini berarti CVE CRITICAL bisa masuk produksi tanpa ada sinyal apa pun.

**Perbaikan**

```python
else:
    checks.append({"gate": "container_image_trivy", "status": "MISSING", "blocking_cves": []})
    overall_pass = False
```

Sekaligus ubah komentar "optional in unit-only mode" karena mode itu tidak ada di pipeline.

**Kriteria lulus:** test baru `test_gate_fails_when_trivy_report_missing` mengharapkan `overall_status == "FAIL"`.

---

### P0-04 — DAST dijalankan tetapi tidak pernah menjadi gate

**Lokasi**
- `policy/security-gate.yaml:37-40`
- `.github/workflows/devsecops.yml:162-168`
- `scripts/evaluate_gate.py` (tidak ada pembacaan report DAST)

**Kondisi saat ini**

```yaml
dast_baseline:
  required_on_staging: true
  fail_on_risk: ["High"]
```

```yaml
- name: OWASP ZAP Passive Baseline DAST (local isolated target)
  uses: zaproxy/action-baseline@v0.15.0
  with:
    allow_issue_writing: false
    fail_action: false
```

Action ZAP tetap meng-upload artifact `zap_scan` (terbukti ada, 22.8 KB), tetapi `evaluate_gate.py` tidak membacanya. Jadi:

- Temuan **High** dari ZAP tidak memblokir apa pun.
- Jika step ZAP di-skip (misalnya `docker compose up` gagal lebih dulu), gate tetap PASS karena DAST tidak wajib menurut evaluator.

**Kenapa ini masalah**

1. `required_on_staging: true` dan `fail_on_risk: ["High"]` adalah dua field policy yang **tidak dieksekusi**. Ini persis kategori "scanner dimatikan" yang dilarang oleh `docs/01-plan/governance-and-gates.md:26`.
2. DAST adalah satu-satunya kontrol yang menguji aplikasi **yang sedang berjalan**. Kalau ini tidak menjadi gate, seluruh kelas bug runtime (header hilang, error disclosure, cookie, redirect) hanya bergantung pada test unit yang tidak melihat konfigurasi nyata.

**Di mana ini bisa jadi masalah**

- Sebuah perubahan menghapus `X-Frame-Options` atau membuka `/docs` di production. Unit test bisa saja tidak menangkapnya (jika test ikut diubah), ZAP menandainya, tetapi pipeline tetap hijau.
- Saat demo: "DAST-nya gating, Pak" — tidak bisa dibuktikan karena `fail_action: false` dan tidak ada konsumsi report.

**Perbaikan**

1. Tambahkan step untuk menyalin report ZAP ke `reports/dast/zap.json` sebelum gate (action menyimpan `report_json.json` di workspace/artifact).
2. Di `evaluate_gate.py`, tambahkan gate `dast_zap` yang membaca `site[].alerts[]`, memblokir `riskcode >= 3` (High) sesuai policy, dan `MISSING` jika report tidak ada.
3. Tetap `fail_action: false` agar keputusan tunggal berada di evaluator (ini pilihan desain yang benar — pertahankan).

**Kriteria lulus:** fixture ZAP dengan satu alert High → `overall_status == "FAIL"`; report tidak ada → `MISSING` + FAIL.

---

### P0-05 — Prometheus memakai anonymous volume: data monitoring tidak persisten

**Lokasi:** `docker-compose.yml:69-84`

**Kondisi saat ini**

```yaml
prometheus:
  image: prom/prometheus:v2.55.1
  volumes:
    - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro
    - ./monitoring/alert-rules.yml:/etc/prometheus/alert-rules.yml:ro
  read_only: true
```

Tidak ada volume bernama untuk `/prometheus`.

**Koreksi setelah verifikasi runtime**

Dugaan awal bahwa container akan crash **tidak terbukti**. Image `prom/prometheus` mendeklarasikan `VOLUME /prometheus`, sehingga Docker otomatis membuat *anonymous volume* yang writable meskipun rootfs `read_only: true`. Uji dengan `docker run --read-only` tanpa volume eksplisit tetap menghasilkan `Prometheus Server is Ready.`

**Kenapa ini tetap masalah**

1. **Data tidak persisten dan tidak terlihat.** Anonymous volume terikat pada container dan hilang saat `docker compose down`/container dihapus. Riwayat metrik dan state alert tidak bisa dipertahankan untuk investigasi.
2. **Tidak bisa diaudit.** Tidak ada nama volume yang bisa diperiksa, di-backup, atau dibatasi ukurannya. Ini bertentangan dengan prinsip "evidence as product" pada tahap Monitor.
3. **Perilaku bergantung pada deklarasi image.** Jika suatu saat image diubah dan `VOLUME` dihapus, konfigurasi akan langsung gagal. Volume eksplisit membuat asumsi itu terlihat dan tidak bergantung pada detail image.

**Di mana ini bisa jadi masalah**

- Setelah `docker compose down`, riwayat metrik hilang sehingga tidak ada bukti historis saat demo atau investigasi insiden.
- `docker volume ls` dipenuhi anonymous volume tanpa nama yang sulit dibersihkan.

**Perbaikan**

```yaml
prometheus:
  volumes:
    - ./monitoring/prometheus.yml:/etc/prometheus/prometheus.yml:ro
    - ./monitoring/alert-rules.yml:/etc/prometheus/alert-rules.yml:ro
    - prometheus_data:/prometheus
```

tambahkan `prometheus_data:` di blok `volumes:` (baris 136-138).

**Kriteria lulus:** `docker compose --profile monitoring up -d` → `curl -fsS localhost:9090/-/ready` mengembalikan `Prometheus Server is Ready.` dan `docker compose ps` menunjukkan `running` (bukan `restarting`).

---

### P0-06 — Policy SCA memakai severity, tetapi `pip-audit` tidak menghasilkan severity

**Lokasi**
- `policy/security-gate.yaml:20-23`
- `scripts/evaluate_gate.py:93-118`

**Kondisi saat ini**

```yaml
sca:
  fail_on_severity_staging: ["CRITICAL"]
  fail_on_severity_production: ["HIGH", "CRITICAL"]
```

```python
# In staging, allow waived; in production fail on any unwaived vulnerability
passed = len(unwaived) == 0
```

Output JSON `pip-audit` (versi 2.7.3 yang dipin) berisi `dependencies[].vulns[]` dengan field `id`, `fix_versions`, `aliases`, `description` — **tidak ada field severity**. Karena itu kode tidak bisa memfilter berdasarkan severity, dan akhirnya memblokir **semua** vulnerability di kedua environment.

**Kenapa ini masalah**

Ada dua ketidaksesuaian sekaligus:

1. **Policy tidak dapat dieksekusi** dengan data yang tersedia. Field `fail_on_severity_*` adalah konfigurasi mati.
2. **Perilaku aktual lebih ketat daripada policy.** Staging seharusnya hanya gagal pada CRITICAL, tetapi kode gagal pada LOW sekalipun. Ini bisa memblokir `develop` karena CVE ringan yang tidak relevan, lalu mendorong orang mematikan scanner — outcome yang justru ingin dicegah policy.

**Di mana ini bisa jadi masalah**

- `develop` merah karena CVE LOW pada paket dev-only. Untuk mengejar deadline, solusi cepatnya adalah `|| true` atau menghapus step — dan gate kehilangan maknanya.
- Saat reviewer bertanya "kenapa staging dan production berbeda?", jawabannya tidak bisa ditunjukkan di kode.

**Perbaikan (pilih satu, catat pilihannya di dokumen)**

- **Opsi A (disarankan, jujur & sederhana):** ubah policy menjadi `fail_on_any_vuln: true` + waiver wajib, lalu hapus field severity. Perilaku kode sudah sesuai; yang salah adalah policy.
- **Opsi B (lebih mahal):** tambahkan enrichment severity dari OSV API sebelum evaluasi, lalu filter sesuai policy. Perlu network di CI dan caching.

Apa pun pilihannya, `decision.json` harus mencatat mode yang dipakai agar tidak ambigu.

**Kriteria lulus:** tidak ada field policy yang tidak dibaca kode; unit test menutupi perilaku staging vs production.

---

### P1-01 — Artifact yang discan bukan artifact yang di-DAST

**Lokasi:** `.github/workflows/devsecops.yml:94-106` dan `:144-151`

**Kondisi**

Job 2 membangun image `axon-sales-analytics:<sha>` dan memindainya dengan Trivy. Job 3 **membangun ulang** dari source yang sama:

```yaml
env:
  APP_TAG: ci
run: docker compose up -d --build
```

**Kenapa masalah**

Dua build terpisah menghasilkan dua image berbeda (layer timestamp, cache, base image yang bisa berubah). Yang dipindai bukan yang diuji DAST, dan yang diuji DAST bukan yang akan dirilis.

**Di mana bisa jadi masalah**

- Base image `python:3.12-alpine` mutable: job 2 dan job 3 bisa mendapat versi Alpine berbeda. Trivy bersih di image A, DAST menguji image B yang rentan.
- Klaim "image yang lolos scan adalah image yang dites" tidak bisa dibuktikan saat audit.

**Perbaikan:** build sekali → push GHCR → semua job memakai `image@digest` (menyatu dengan P0-01).

**Kriteria lulus:** `docker inspect` di job DAST menunjukkan `RepoDigests` yang sama dengan `image_digest` di manifest.

---

### P1-02 — `decision.json` tidak mencakup seluruh gate yang dijanjikan policy

**Lokasi:** `scripts/evaluate_gate.py:66-162`, `policy/security-gate.yaml:8-40`

**Kondisi**

Gate yang dievaluasi: `sast_bandit`, `sca_pip_audit`, `sbom_cyclonedx`, `container_image_trivy` (opsional).

Gate yang ada di policy tetapi **tidak** muncul di `decision.json`:

| Gate policy | Dieksekusi di workflow? | Tercatat di decision.json? |
|---|---|---|
| `code.secret_scan` | Ya (Gitleaks step) | **Tidak** |
| `code.lint` | Ya (Ruff step) | **Tidak** |
| `test.unit_and_integration` (100%) | Ya (pytest step) | **Tidak** |
| `test.dast_baseline` | Ya (ZAP step) | **Tidak** |
| `deploy.*` | Ya (script terpisah) | **Tidak** (file lain) |
| `release.*` | **Tidak** | **Tidak** |

**Kenapa masalah**

`decision.json` diposisikan sebagai "keputusan gate" dan ikut di-checksum di tahap Release. Tetapi ia hanya mewakili 4 dari 9 gate. Sebagian memang sudah dipaksa oleh kegagalan step, tetapi **tidak tercatat sebagai evidence**, sehingga:

1. Manifest rilis tidak bisa menyatakan "semua gate lulus" — hanya "4 gate lulus".
2. Jika suatu saat step lint/test dibuat non-blocking, tidak ada yang menangkap regresi.

**Di mana bisa jadi masalah**

- Reviewer membuka `decision.json` dan melihat tidak ada bukti unit test lulus, padahal policy menuntut `min_pass_rate_percent: 100`.
- Deploy policy PASS tersimpan di file terpisah, sehingga dua sumber kebenaran bisa berbeda.

**Perbaikan:** tambahkan pembacaan `reports/test/junit.xml`, presence `gitleaks-results.sarif`, status lint (tulis marker file dari step Ruff), dan import `verify_deploy_hardening()` langsung ke `evaluate()`. Satu `decision.json` untuk semua.

**Kriteria lulus:** jumlah entry `checks` = jumlah gate di policy (atau ada mapping eksplisit yang menjelaskan pengecualian).

---

### P1-03 — `max_duration_days_*` dan `approved_at` tidak divalidasi

**Lokasi:** `scripts/evaluate_gate.py:29-47`, `policy/security-gate.yaml:55-59`

**Kondisi**

```python
expires_date = dt.date.fromisoformat(str(expires_raw))
if expires_date >= today:
    valid[str(entry["id"])] = entry
```

Hanya tanggal kedaluwarsa yang dicek. `approved_at` diabaikan, dan durasi waiver tidak dibatasi. `max_duration_days_staging: 30` / `production: 14` tidak dibaca di mana pun.

**Kenapa masalah**

Waiver adalah kontrol risiko, bukan tombol matikan. Tanpa batas durasi, satu waiver bisa ditulis dengan `expires_at: 2099-12-31` dan tetap dianggap sah — persis kebalikan dari prinsip "time-bound exception" yang ditulis di dokumen governance.

**Di mana bisa jadi masalah**

- CVE tanpa patch di-waive "sementara" tetapi tidak pernah ditinjau ulang. Setelah 6 bulan, komponen rentan masih berjalan.
- Saat audit: waiver 2 tahun dianggap valid oleh evaluator, dan tidak ada mekanisme yang menandainya.

**Perbaikan:** hitung `(expires_at - approved_at).days`, tolak jika melebihi batas environment; tolak jika `approved_at` di masa depan atau hilang.

**Kriteria lulus:** test dengan durasi 40 hari di staging → FAIL; 10 hari di production → FAIL; 10 hari di staging → PASS.

---

### P1-04 — cAdvisor berisiko gagal dengan konfigurasi sekarang

**Lokasi:** `docker-compose.yml:86-101`

**Kondisi**

```yaml
volumes:
  - /:/rootfs:ro
  - /var/run:/var/run:ro
  - /sys:/sys:ro
  - /var/lib/docker/:/var/lib/docker:ro
read_only: true
```

Tidak ada `privileged: true`, tidak ada `/dev/kmsg`, tidak ada `/dev/disk:ro`, dan `/var/run` di-mount read-only.

**Kenapa masalah**

Konfigurasi resmi cAdvisor mensyaratkan `--privileged` dan `--device=/dev/kmsg` untuk metrik yang lengkap. Dengan `cap_drop` implisit (tidak ada `cap_add`), rootfs read-only, dan `/var/run` read-only, container berisiko gagal start atau hanya menghasilkan metrik parsial (mis. tidak bisa membaca cgroup/kernel).

**Di mana bisa jadi masalah**

- Panel "Container CPU/Memory" di Grafana kosong saat demo.
- `docker compose ps` menunjukkan `cadvisor` restarting, dan orang berikutnya akan menghabiskan waktu men-debug ini di depan kelas.

**Perbaikan**

```yaml
cadvisor:
  privileged: true
  devices:
    - /dev/kmsg
  volumes:
    - /:/rootfs:ro
    - /var/run:/var/run:ro
    - /sys:/sys:ro
    - /var/lib/docker/:/var/lib/docker:ro
    - /dev/disk/:/dev/disk:ro
```

Catat di `docs/02-code-to-operate/runbook-and-evidence.md` bahwa `privileged` hanya untuk service monitoring, bukan `api`, dan pastikan `verify_deploy_policy.py` tetap hanya mengaudit `api` (sudah begitu).

**Kriteria lulus:** `curl localhost:8080/metrics | grep container_cpu` mengembalikan data.

---

### P1-05 — `verify_deploy_policy.py` terlalu lemah untuk disebut "policy admission"

**Lokasi:** `scripts/verify_deploy_policy.py:27-37`

**Kondisi**

```python
"dockerfile_non_root_user": (
    "USER 10001:10001" in dockerfile_text or "USER appuser" in dockerfile_text
),
```

Tujuh check, semuanya berbasis substring/pembacaan YAML statis. Tidak ada yang memeriksa container yang berjalan.

**Kenapa masalah**

1. **String matching bisa dipalsukan.** Baris komentar `# USER 10001:10001` akan lolos.
2. **`forbid_privileged` di policy tidak dicek** — script tidak membaca `privileged` sama sekali.
3. **`user:` di level compose tidak dicek** — image bisa saja root walau Dockerfile punya `USER`.
4. **Tidak memeriksa runtime.** Container bisa dijalankan dengan `--privileged` manual dan script tetap PASS.

**Di mana bisa jadi masalah**

- Seseorang menambahkan `privileged: true` ke service `api` untuk debug, lupa menghapus, dan gate tetap hijau.
- Saat presentasi, "policy admission" hanya berarti "grep file", yang mudah dipatahkan pertanyaan lanjutan.

**Perbaikan:** tambah check `privileged`, `user`, `network_mode: host`, `pid: host`; verifikasi `docker inspect` untuk `ReadonlyRootfs`, `CapDrop`, `User` pada container yang benar-benar berjalan; parse Dockerfile per-baris (abaikan komentar).

**Kriteria lulus:** menambahkan `privileged: true` ke `api` membuat script exit 1.

---

### P1-06 — SBOM hanya mencakup paket Python, base image tidak di-pin

**Lokasi:** `.github/workflows/devsecops.yml:89-92`, `Dockerfile:1`

**Kondisi**

`cyclonedx-py requirements requirements.txt` hanya membaca dependency Python. `FROM python:3.12-alpine` memakai tag mutable tanpa digest.

**Kenapa masalah**

SBOM yang tidak memuat paket OS (musl, openssl, zlib di Alpine) tidak bisa dipakai untuk menjawab "apakah komponen X ada di image saya?" — pertanyaan utama saat ada CVE baru. Tag mutable juga berarti build yang sama bisa menghasilkan isi berbeda.

**Di mana bisa jadi masalah**

- CVE pada `openssl` di Alpine diumumkan. SBOM tidak menyebutkannya, jadi tim harus scan ulang image alih-alih query SBOM.
- Rebuild 3 bulan kemudian menghasilkan image berbeda tanpa ada perubahan commit.

**Perbaikan:** gunakan `trivy image --format cyclonedx` untuk SBOM level image (mencakup OS + Python), atau gabungkan dua SBOM. Pin base image dengan digest (`python:3.12-alpine@sha256:...`) dan perbarui secara manual saat diperlukan.

**Kriteria lulus:** `jq '.components[].name' sbom.cdx.json` memuat paket OS, bukan hanya `fastapi`, `pymysql`, dst.

---

### P1-07 — Allowlist Gitleaks melebar ke seluruh `docs/`

**Lokasi:** `.gitleaks.toml:8-15`

**Kondisi**

```toml
[allowlist]
paths = [
  '''^\.env\.example$''',
  '''^docs/''',
]
regexes = ['''CHANGE_ME_.*''']
```

**Kenapa masalah**

`^docs/` mematikan secret scanning untuk seluruh direktori dokumentasi. Dokumentasi adalah tempat yang sangat umum untuk menempel contoh config, connection string, atau token "sementara". Regex `CHANGE_ME_.*` juga akan meng-ignore nilai nyata yang kebetulan diawali `CHANGE_ME_`.

**Di mana bisa jadi masalah**

- Seseorang menempel contoh koneksi asli di runbook untuk "memudahkan tim". Gitleaks tidak akan berbunyi, dan kredensial masuk ke history Git.
- Karena repo publik, ini langsung menjadi kebocoran.

**Perbaikan:** hapus `^docs/` dari allowlist; jika ada false positive spesifik, allowlist per-file atau per-fingerprint, bukan seluruh direktori.

**Kriteria lulus:** menaruh string mirip AWS key di `docs/` membuat Gitleaks gagal.

---

### P1-08 — Jalur production (`main`) belum pernah dieksekusi

**Lokasi:** `origin/main` @ `58bbee5`, `.github/workflows/devsecops.yml:197-201`

**Kondisi**

`main` masih berisi commit awal (hanya SQL, pbix, pptx, README). Belum ada PR dari `develop` ke `main`, sehingga:

- Job `release-assurance` belum pernah berjalan dengan `ENV_NAME=production`.
- Gate `--env production` (SCA HIGH+CRITICAL, Trivy HIGH+CRITICAL, signature wajib) belum pernah diuji.
- `policy/waivers.yaml` belum pernah diuji dengan waiver nyata.

**Kenapa masalah**

Policy yang belum pernah dieksekusi adalah asumsi. Perbedaan staging vs production adalah inti dari desain gate ini; jika jalur production belum pernah dijalankan, tidak ada bukti bahwa percabangan `if [ "${{ github.ref_name }}" = "main" ]` bekerja.

**Di mana bisa jadi masalah**

- Saat demo, semua screenshot hanya dari `develop`. Pertanyaan "mana bukti production-nya?" tidak terjawab.
- Bug pada kondisi `github.base_ref` (yang bernilai kosong pada event `push`) tidak akan terdeteksi sampai PR pertama ke `main`.

**Perbaikan:** setelah Fase 0 dan 1 selesai, buka PR `develop → main` dan tunjukkan run production hijau (atau merah karena signature belum ada — lalu perbaiki). Simpan screenshot sebagai evidence.

**Kriteria lulus:** minimal satu run sukses di `main` dengan `environment: production` di manifest.

---

### P2-01 — Drift dokumentasi: base image

**Lokasi:** `README.md:13` vs `Dockerfile:1`

README menyebut `python:3.12.8-slim-bookworm`; Dockerfile memakai `python:3.12-alpine`. Naskah video (`docs/video-presentation-script.md`) sudah benar menyebut Alpine. README yang salah.

**Kenapa masalah:** dokumen yang saling bertentangan melemahkan kredibilitas seluruh evidence. Reviewer yang menemukan satu drift akan meragukan klaim lain.

**Perbaikan:** samakan dengan Dockerfile, atau lebih baik: sebutkan digest yang dipakai.

---

### P2-02 — Link `file:///Users/...` tertinggal di dokumen

**Lokasi**
- `docs/01-plan/governance-and-gates.md:17`, `:26`
- `docs/02-code-to-operate/runbook-and-evidence.md:30`

**Kenapa masalah:** link absolut ke mesin pengembang tidak bisa dibuka siapa pun. Ini juga membocorkan struktur direktori lokal (`/Users/rafiputra/Code/Learn/...`) di repo publik — informasi kecil, tetapi tidak perlu.

**Perbaikan:** ganti dengan path relatif (`../policy/security-gate.yaml`).

---

### P2-03 — `APP_HOST` tidak dipakai

**Lokasi:** `.env.example:4`, `app/config.py:15`, `Dockerfile:25`

`Settings.app_host` didefinisikan dan `.env.example` menyarankan `0.0.0.0`, tetapi `CMD` uvicorn meng-hardcode `--host 0.0.0.0`. Konfigurasi yang tidak berpengaruh adalah jebakan: orang akan mengubahnya dan bingung kenapa tidak ada efek.

**Perbaikan:** hapus `app_host` dari config dan `.env.example`, atau pakai di CMD.

---

### P2-04 — Action di-pin by tag, tanpa `concurrency` dan `timeout-minutes`

**Lokasi:** `.github/workflows/devsecops.yml` (seluruh file)

**Kenapa masalah**

1. Tag action mutable (`@v4`, `@v2`) — supply chain risk. SHA pinning adalah rekomendasi standar untuk pipeline yang justru mengaudit supply chain.
2. Tanpa `concurrency`, dua push berurutan ke `develop` bisa berjalan bersamaan dan saling menimpa artifact.
3. Tanpa `timeout-minutes`, job yang hang (mis. `docker compose up` menunggu healthcheck) akan menggantung sampai batas default 6 jam.

**Perbaikan:** pin ke SHA (Dependabot bisa mengelola), tambah:

```yaml
concurrency:
  group: ${{ github.workflow }}-${{ github.ref }}
  cancel-in-progress: true
```

dan `timeout-minutes: 20` per job.

---

### P2-05 — Evidence tidak diringkas dan baseline tidak dijalankan di CI

**Lokasi:** `.github/workflows/devsecops.yml` (tidak ada `$GITHUB_STEP_SUMMARY`), `scripts/record_baseline.sh` (tidak dipanggil)

**Kenapa masalah**

"Evidence as Product" berarti bukti harus bisa dibaca tanpa mengunduh zip. Saat ini semua bukti terkubur di artifact. Menambahkan step summary berisi tabel gate (status, jumlah temuan, keputusan) membuat screenshot laporan jauh lebih kuat dan menghemat waktu saat presentasi.

**Perbaikan:** tulis Markdown ke `$GITHUB_STEP_SUMMARY` dari `decision.json`; jalankan `record_baseline.sh` di job 1 dan upload `reports/baseline/`.

---

### P2-06 — Hardening aplikasi: rate limit, `X-Request-ID`, `/metrics` publik

**Lokasi:** `app/main.py:78`, `:119-120`, endpoint `/metrics`

1. **Tidak ada rate limit.** `/api/v1/products/top` menjalankan join + `GROUP BY` atas `products` dan `orderdetails`. Permintaan berulang dapat membebani MySQL. Di lab dengan binding `127.0.0.1` risikonya kecil, tetapi ini endpoint publik pertama yang akan disalahgunakan jika diekspos.
2. **`X-Request-ID` diterima mentah dari client** dan dipakai di log serta response header. `json.dumps` mencegah injeksi newline ke log, tetapi penyerang tetap bisa memalsukan ID untuk mengacaukan korelasi log.
3. **`/metrics` tanpa autentikasi** membocorkan daftar path dan volume request. Wajar untuk Prometheus internal, tetapi sebaiknya dibatasi.

**Perbaikan:** validasi `X-Request-ID` dengan regex `^[A-Za-z0-9-]{1,64}$` (fallback ke UUID), tambah rate limit sederhana (mis. `slowapi` atau limit di reverse proxy), dan batasi `/metrics` ke network internal.

**Catatan:** binding `127.0.0.1` dan jaringan `backend` yang `internal` adalah kontrol kompensasi utama untuk paparan jaringan.

---

### P2-07 — Tidak ada pengukuran coverage

**Lokasi:** `pyproject.toml`, workflow job 2

**Kenapa masalah:** policy menuntut `min_pass_rate_percent: 100`, tetapi tidak ada ambang coverage. Test bisa lulus semua sambil tidak menyentuh jalur penting (mis. handler error DB, waiver, gate). Untuk tugas yang menekankan assurance, angka coverage adalah evidence murah.

**Perbaikan:** `pytest --cov=app --cov=scripts --cov-fail-under=80`, upload `coverage.xml`, catat di `decision.json`.

---

### P2-08 — Fallback password Grafana di compose

**Lokasi:** `docker-compose.yml:111`

```yaml
GF_SECURITY_ADMIN_PASSWORD: ${GF_SECURITY_ADMIN_PASSWORD:-CHANGE_ME_GRAFANA_LOCAL}
```

**Kenapa masalah:** default yang "kelihatan seperti placeholder" tetap merupakan password valid. Jika `.env` lupa diisi, Grafana berjalan dengan kredensial yang diketahui publik di repo. Ini bertentangan dengan prinsip yang sudah diterapkan dengan benar pada `MYSQL_PASSWORD` (memakai `:?`).

**Perbaikan:** `${GF_SECURITY_ADMIN_PASSWORD:?Set GF_SECURITY_ADMIN_PASSWORD in .env}`.

---

## 4. Usulan Perbaikan

### Fase 0 — Gate & Monitoring (½–1 hari)

| Langkah | File                                    | Perubahan                                                                                      | Bukti yang dihasilkan               |
| ------- | --------------------------------------- | ---------------------------------------------------------------------------------------------- | ----------------------------------- |
| 0.1     | `scripts/evaluate_gate.py`              | Trivy `MISSING` = FAIL; tambah JUnit, DAST, deploy, Gitleaks                                   | `decision.json` dengan 8–9 check    |
| 0.2     | `policy/security-gate.yaml` + evaluator | Selaraskan SCA (Opsi A: fail on any vuln + waiver)                                             | Tidak ada field mati                |
| 0.3     | `scripts/evaluate_gate.py`              | Validasi `approved_at` + durasi waiver                                                         | Test waiver 40 hari FAIL            |
| 0.4     | `.github/workflows/devsecops.yml`       | Simpan report ZAP ke `reports/dast/`; `concurrency`; `timeout-minutes`; step summary; baseline | Gate DAST nyata + halaman evidence  |
| 0.5     | `docker-compose.yml`                    | Volume `prometheus_data`; cAdvisor `privileged` + `/dev/kmsg`; password Grafana wajib          | `docker compose ps` semua `running` |
| 0.6     | `tests/test_policy_gate.py`             | 4 test baru (trivy missing, DAST High, waiver durasi, manifest)                                | Test suite menutupi regresi         |
| 0.7     | `README.md`, `docs/`                    | Perbaiki drift + link relatif                                                                  | Dokumen konsisten                   |

**Urutan:** 0.1–0.3 dulu (logika gate), lalu 0.4 (wiring), lalu 0.5 (runtime), lalu 0.6–0.7.

### Fase 1 — Integritas Rilis (1 hari)

| Langkah | Perubahan |
|---|---|
| 1.1 | `docker/build-push-action` → GHCR, output `digest`; permission `packages: write` |
| 1.2 | Trivy pakai `image-ref: ghcr.io/...@<digest>` |
| 1.3 | Job DAST pull `@<digest>` (tanpa `--build`) |
| 1.4 | `cosign sign` keyless + `attest-build-provenance` |
| 1.5 | Manifest dari `decision.json` + `image_digest` |
| 1.6 | `cosign verify` di deploy gate |
| 1.7 | PR `develop → main` untuk membuktikan jalur production |

### Fase 3 — Evidence Pack (½ hari)

| Langkah | Perubahan |
|---|---|
| 3.1 | `docs/evidence.md`: tabel 8 tahap → kontrol → file → artifact → slot screenshot |
| 3.2 | `scripts/collect_evidence.sh`: `gh run download` + `index.md` otomatis |
| 3.3 | Update naskah video: hapus klaim signature sebelum Fase 1 selesai |
| 3.4 | Screenshot checklist: Actions hijau, artifact, `docker compose ps`, Prometheus targets, Grafana, `operate-check` |

### Estimasi dampak

| Fase | Risiko jika tidak dikerjakan | Effort |
|---|---|---|
| 0 | Demo monitoring gagal; gate bisa lolos tanpa scan | ½–1 hari |
| 1 | Klaim Release tidak bisa dibuktikan; production tidak pernah teruji | 1 hari |
| 3 | Laporan sulit disusun; evidence tersebar | ½ hari |

---

## 5. Checklist Evidence untuk Laporan & Video

| Tahap | Bukti yang harus di-screenshot | Sumber |
|---|---|---|
| Plan | `docs/01-plan/threat-model.md`, `security-gate.yaml`, `environment.json` | repo + artifact |
| Code | `.pre-commit-config.yaml`, `app/queries.py`, hasil Gitleaks | repo + Actions |
| Build | Job 2 hijau, `bandit.json`, `pip-audit.json`, `sbom.cdx.json` | Actions artifact |
| Test | `junit.xml`, ZAP report, `decision.json` | Actions artifact |
| Release | `release-manifest.json`, `checksums.sha256`, `cosign verify` | Actions artifact |
| Deploy | `policy-check.json`, `docker-compose.yml`, `docker compose ps` | artifact + terminal |
| Operate | `operate_check.sh`, `runtime-check.json`, log JSON | terminal |
| Monitor | Prometheus `/targets`, Grafana dashboard, alert rules | browser |

---

## 6. Lampiran — File yang Diaudit

| File | Baris yang disorot |
|---|---|
| `.github/workflows/devsecops.yml` | 9-13, 94-106, 144-168, 197-240 |
| `policy/security-gate.yaml` | 20-23, 37-46, 55-59 |
| `scripts/evaluate_gate.py` | 29-47, 93-118, 131-154 |
| `scripts/verify_deploy_policy.py` | 27-37 |
| `docker-compose.yml` | 32-67, 69-101, 103-127, 136-138 |
| `Dockerfile` | 1, 18, 22-25 |
| `db/init/02-least-privilege.sh` | 5-10 |
| `.gitleaks.toml` | 8-15 |
| `app/main.py` | 76-121 |
| `app/config.py` | 14-16 |
| `.env.example` | 4 |
| `README.md` | 13 |
| `docs/01-plan/governance-and-gates.md` | 17, 26 |
| `docs/02-code-to-operate/runbook-and-evidence.md` | 30 |

**Perintah verifikasi cepat**

```bash
# P0-05: buktikan Prometheus memakai anonymous volume
docker compose --profile monitoring up -d prometheus
docker inspect "$(docker compose ps -q prometheus)" \
  --format '{{range .Mounts}}{{.Type}} {{.Name}} {{.Destination}}{{"\n"}}{{end}}'
# perhatikan: /prometheus bertipe volume dengan nama acak (anonymous)

# P0-03: buktikan gate fail-open
mv reports/image/trivy.json /tmp/trivy.json.bak
python scripts/evaluate_gate.py --env staging   # perhatikan: tetap PASS

# P1-05: buktikan policy check lemah
# tambahkan "privileged: true" ke service api, lalu:
python scripts/verify_deploy_policy.py          # perhatikan: tetap PASS

# P1-07: buktikan docs ikut dipindai
gitleaks detect --config .gitleaks.toml --no-git --verbose
# perhatikan: tidak ada allowlist direktori docs/ pada konfigurasi
```

## 7. Tindak Lanjut

Seluruh temuan P0 dan P1 sudah ditindaklanjuti pada branch `feat/gate-and-release-hardening`; satu item (P1-08) menunggu PR `develop` → `main` untuk pembuktian akhir.

| ID | Status | Perubahan |
| :--- | :--- | :--- |
| P0-01 | Selesai | Image dipush ke GHCR, digest dicatat, `cosign sign` keyless, dan `attest-build-provenance`. |
| P0-02 | Selesai | `release-manifest.json` dibaca dari `decision.json` dan `policy-check.json`, bukan hardcode. |
| P0-03 | Selesai | Report Trivy hilang menghasilkan `MISSING` dan gate `FAIL`. |
| P0-04 | Selesai | Report ZAP disalin ke `reports/dast/zap.json` dan dievaluasi (`fail_on_risk: High`). |
| P0-05 | Selesai | Volume `prometheus_data` ditambahkan untuk `/prometheus`. |
| P0-06 | Selesai | Policy SCA diubah menjadi `fail_on_any_vuln` agar dapat dieksekusi. |
| P1-01 | Selesai | Image dibangun sekali, disimpan sebagai tar, dan dimuat ulang oleh job DAST (`--no-build`). |
| P1-02 | Selesai | `decision.json` memuat 9 gate, termasuk lint, secret, unit test, DAST, dan deploy. |
| P1-03 | Selesai | `approved_at` dan durasi maksimum waiver divalidasi; waiver ditolak dicatat. |
| P1-04 | Selesai | cAdvisor memakai `privileged`, `/dev/kmsg`, dan `/dev/disk:ro`. |
| P1-05 | Selesai | Parser Dockerfile mengabaikan komentar; cek `privileged`, host namespace, dan `docker inspect` runtime. |
| P1-06 | Selesai | Base image di-pin dengan digest dan SBOM image dibuat via Trivy. |
| P1-07 | Selesai | Allowlist `docs/` dihapus dari `.gitleaks.toml`. |
| P1-08 | Sebagian | Jalur production siap; pembuktian akhir menunggu PR `develop` → `main`. |
| P2-01..P2-05 | Selesai | README, link relatif, `APP_HOST` dihapus, action di-pin SHA, `concurrency`/`timeout`, step summary, baseline di CI. |
| P2-06 | Selesai | `X-Request-ID` divalidasi dan rate limit per client diterapkan pada `/api/*`. |
| P2-07 | Selesai | Coverage diukur dan dijaga (`--cov-fail-under=75`, aktual 78%). |
| P2-08 | Selesai | Password Grafana wajib via `${GF_SECURITY_ADMIN_PASSWORD:?}`. |


---

*Audit dilakukan secara read-only. Perubahan tindak lanjut dicatat pada Bagian 7.*
