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

## 2. Security Gate Policy (Ringkasan)

Definisi mesin berada pada [security-gate.yaml](file:///Users/rafiputra/Code/Learn/AXON-sales-report/policy/security-gate.yaml). Prinsipnya:
- **Fail-fast pada Shift-Left**: Kebocoran secret, error sintaks, atau temuan SAST *High/Critical* langsung menghentikan pipeline sebelum image dipromosikan.
- **Berbasis Konteks Risiko**: Setiap temuan SCA/Image CVE dievaluasi terhadap keterpaparan (*reachability*), *exploitability*, dan kontrol kompensasi.
- **Staging (`develop`) vs Production (`main`)**:
  - `develop`: Wajib lulus secret scan, lint, unit/integration test, SAST, SBOM generation, dan DAST passive baseline.
  - `main`: Wajib lulus seluruh gate `develop` **plus** SCA & image scan tanpa temuan `CRITICAL` (atau memiliki waiver aktif & belum kedaluwarsa), verifikasi signature/digest, dan manifest deployment hardened.

## 3. Mekanisme Waiver Berbasis Risiko

Jika sebuah temuan (misalnya CVE pada dependensi yang belum memiliki patch upstream atau tidak reachable) menghambat rilis, pengecualian **tidak boleh dilakukan dengan mematikan scanner**. Pengecualian wajib dicatat pada [waivers.yaml](file:///Users/rafiputra/Code/Learn/AXON-sales-report/policy/waivers.yaml) dengan syarat:
1. **ID Temuan** (mis. `CVE-XXXX-YYYY` atau rule ID).
2. **Alasan Teknis & Analisis Keterpaparan** (mengapa risiko dapat diterima sementara).
3. **Kontrol Kompensasi** (mis. input tervalidasi, network isolated, read-only rootfs).
4. **Risk Owner** (nama/peran penanggung jawab).
5. **Tanggal Kedaluwarsa (`expires_at`)** maksimal 30 hari untuk staging atau 14 hari untuk production. Waiver yang kedaluwarsa otomatis ditolak oleh evaluator gate.
