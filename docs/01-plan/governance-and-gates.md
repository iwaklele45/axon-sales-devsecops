# Tata Kelola, Shared Responsibility, Security Gate, dan Waiver

## 1. Model Tanggung Jawab Bersama (RACI Sederhana)

| Aktivitas / Keputusan | Product / Dosen | Developer | Platform / CI | Security / Reviewer | Operator |
| :--- | :---: | :---: | :---: | :---: | :---: |
| Menetapkan toleransi risiko & baseline | A | C | C | R | I |
| Secure coding, unit test, perbaikan temuan | I | R/A | C | C | I |
| Menyediakan golden path pipeline & hardening template | I | C | R/A | C | C |
| Menulis threat model, rule gate, review waiver | I | C | C | R/A | I |
| Monitoring runtime, rotasi secret, respons insiden | I | C | C | C | R/A |

*(R = Responsible, A = Accountable, C = Consulted, I = Informed)*

## 2. Security Gate Policy

Definisi mesin berada pada [`policy/security-gate.yaml`](../../policy/security-gate.yaml). Evaluator tunggal ada di [`scripts/evaluate_gate.py`](../../scripts/evaluate_gate.py), dan keputusan akhir ditulis ke `reports/gate/decision.json`.

Prinsip:

- **Fail-fast pada Shift-Left**: kebocoran secret, error lint, atau temuan SAST *High/Critical* menghentikan pipeline sebelum image dipromosikan.
- **Fail-closed pada evidence**: report yang tidak ada dianggap `MISSING` dan membuat gate `FAIL`. Scanner yang tidak berjalan tidak boleh terlihat seperti scanner yang tidak menemukan apa pun.
- **Berbasis konteks risiko**: temuan SCA, CVE image, dan DAST dievaluasi terhadap keterpaparan dan kontrol kompensasi melalui waiver berbatas waktu.

### Gate yang dievaluasi

| Gate | Sumber evidence | Gagal jika |
| :--- | :--- | :--- |
| `secret_scan_gitleaks` | `reports/secret/gitleaks.json` | marker hilang atau status bukan PASS |
| `lint_ruff` | `reports/lint/ruff.json` | marker hilang atau status bukan PASS |
| `sast_bandit` | `reports/sast/bandit.json` | ada temuan HIGH/CRITICAL yang tidak di-waive |
| `sca_pip_audit` | `reports/sca/pip-audit.json` | ada advisory yang tidak di-waive |
| `sbom_cyclonedx` | `sbom/sbom.cdx.json` | SBOM hilang atau bukan CycloneDX |
| `unit_and_integration` | `reports/test/junit.xml` | pass rate < 100% atau tidak ada test |
| `container_image_trivy` | `reports/image/trivy.json` | CVE sesuai ambang environment atau report hilang |
| `dast_zap` | `reports/dast/zap.json` | ada alert `High` atau report hilang |
| `deploy_hardening_policy` | `reports/deploy/policy-check.json` | salah satu kontrol hardening gagal |

Tahap Release diverifikasi terpisah oleh [`scripts/verify_release.py`](../../scripts/verify_release.py): digest valid, signature (wajib di production), provenance, dan checksums.

### Staging (`develop`) vs Production (`main`)

- `develop`: seluruh gate di atas wajib lulus; SCA gagal pada advisory apa pun yang tidak di-waive; image CVE ambang `CRITICAL`.
- `main`: seluruh gate `develop` **plus** image CVE ambang `HIGH` + `CRITICAL`, signature wajib, provenance wajib, dan manifest rilis harus lolos verifikasi.

## 3. Mekanisme Waiver Berbasis Risiko

Jika sebuah temuan (misalnya CVE yang belum punya patch upstream atau tidak reachable) menghambat rilis, pengecualian **tidak boleh dilakukan dengan mematikan scanner**. Pengecualian wajib dicatat pada [`policy/waivers.yaml`](../../policy/waivers.yaml) dengan syarat:

1. **ID Temuan** (mis. `CVE-XXXX-YYYY` atau rule ID seperti `B608`).
2. **Alasan teknis & analisis keterpaparan**.
3. **Kontrol kompensasi** (mis. input tervalidasi, network isolated, read-only rootfs).
4. **Risk owner** (nama/peran penanggung jawab).
5. **`approved_at` dan `expires_at`** — evaluator menolak waiver yang:
   - tidak memiliki owner atau kontrol kompensasi,
   - sudah kedaluwarsa,
   - disetujui di masa depan,
   - durasinya melebihi 30 hari (staging) atau 14 hari (production).

Waiver yang ditolak dicatat di `decision.json` pada field `rejected_waivers` beserta alasannya.
