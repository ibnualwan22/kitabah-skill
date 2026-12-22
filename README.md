# Kitabah Skill (`kitabah-tarjamah` v2.0)

**Skill AI Agent lintas platform (Antigravity, Claude Code, Cursor, Codex)** untuk menerjemahkan dan menyunting karya tulis ilmiah berbahasa Indonesia (**skripsi, tesis, disertasi, makalah, artikel jurnal, proposal, dan abstrak**) ke dalam **Bahasa Arab Fusha resmi yang rapi, akademis, bebas *'Aranjiyyah*, dan alami**.

Dirancang khusus dengan kekuatan terminologi di bidang **Bahasa Arab (BSA / Linguistik & Sastra Arab)**, **Pendidikan Bahasa Arab (PBA / TAFL)**, dan **Metodologi Penelitian Ilmiah** (bersandar pada kaidah *Mahmud Jalaluddin Sulaiman*, *Wajih Mahjoub*, *Yusuf Al-Mar'ashli*, dan *Ahmad Al-Ghamdi*).

---

## Unduh Langsung (Direct Download)

Klik tautan di bawah untuk **langsung mengunduh** file `.zip` tanpa membuka halaman pratinjau GitHub:

| Paket | Platform Tujuan | Unduh Langsung |
| :--- | :--- | :--- |
| **`kitabah-tarjamah-gemini.zip`** | **Google Gemini** (`Keterampilan` / *Skills* → Upload, 100% Markdown murni) | [⬇️ Unduh (.zip)](https://github.com/ibnualwan22/kitabah-skill/raw/main/dist/kitabah-tarjamah-gemini.zip) |
| **`kitabah-tarjamah.zip`** | **Claude Skills** (paket lengkap + skrip Python & aset) | [⬇️ Unduh (.zip)](https://github.com/ibnualwan22/kitabah-skill/raw/main/dist/kitabah-tarjamah.zip) |
| **`chatbot-knowledge-pack.zip`** | **ChatGPT Custom GPT / Projects**, **Claude Projects**, & **Gemini Gems** | [⬇️ Unduh (.zip)](https://github.com/ibnualwan22/kitabah-skill/raw/main/dist/chatbot-knowledge-pack.zip) |

*(Untuk chat gratis tanpa unggah `.zip`, cukup salin isi [`dist/PORTABLE-PROMPT.md`](dist/PORTABLE-PROMPT.md).)*

---

## Fitur Utama (v2.0)

1. **4 Mode Kerja Fleksibel**:
   - **`akademik`** *(default)* — Fusha akademik kontemporer yang *razin* (رصين) untuk skripsi, tesis, disertasi, dan jurnal PBA modern.
   - **`turats`** — Fusha kesarjanaan klasik (*muhaqqiqin*) untuk kajian kitab nahwu, sharaf, balaghah, tafsir, hadis, fikih, dan adab.
   - **`abstrak`** — Padat presisi (*إيجاز بلا إخلال*, 150–300 kata) khusus *mulakhkhash* (ملخص البحث) dan abstrak jurnal.
   - **`edit` (*Surgical Edit*)** — Penyuntingan bedah presisi pada draf Arab yang **sudah ada**: *editor, bukan rewriter*! Mempertahankan *voice* penulis, hanya mengoreksi cacat nyata (`Blocking / Major / Minor`), melampirkan tabel `Before | After | Reason`, serta mencegah *over-polishing*.
2. **Alur Kerja Terjemahan 4 Tahap + Dokumen Utuh 80–300 Halaman**:
   - **Tahap 1 — Persiapan, Chunking & Glosarium**: Ekstrak `.docx`, pecah naskah panjang ke chunk yang bisa di-resume (*structure-safe*, tidak pernah membelah tabel), kunci 143+ istilah PBA/BSA/Metodologi, dan cek *Translation Memory*.
   - **Tahap 2 — Sintaksis Arab & Amanah Ilmiah**: Hapus *Al-'Aranjiyyah*, *false friends* Indonesia–Arab, jaga satu istilah per konsep (*كلمة واحدة للمفهوم*), kala kata kerja akademik, *hedging* pada interpretasi (bukan data), cek negasi & modalitas, serta anti-fabrikasi ayat Al-Qur'an, hadis, dan kitab *turats*.
   - **Tahap 3 — Humanisasi Terkalibrasi**: Sapu klise AI Arab sambil menghindari *over-polishing* (diksi puitis berlebihan, *forced synonym cycling*, dan spam harakat pada kata umum).
   - **Tahap 4 — Bilingual QA Gate & Ekspor Word RTL**: Audit 9 dimensi (termasuk pencocokan angka, rasio panjang, struktur heading/tabel/footnote lintas sumber–target), verifikasi glosarium, *strict merge*, dan ekspor/hardening `.docx` RTL 6 lapis OOXML Microsoft Word.
3. **5 Skrip Python *Zero-Dependency*** *(100% Python 3.9+ standard library, tanpa `pip install`)*:
   - `audit_arabic.py` — Audit Arab 6 dimensi + **Bilingual QA Gate (`--source`)** (angka, rasio panjang, struktur 1:1, kurung berpasangan, duplikasi paragraf, baris belum diterjemahkan, higienitas Unicode, dan gramatika skripsi).
   - `doc_pipeline.py` — Pipeline dokumen panjang: `chunk` (aman tabel/kode + `manifest.json` sha256), `plan`, `record`, `merge --strict`, serta **Translation Memory** (`tm-learn` & `tm-lookup`).
   - `glossary_manager.py` — Inisialisasi 145 istilah bawaan PBA/BSA/Metodologi, tambah istilah khusus, pindai dokumen sumber, verifikasi konsistensi lintas bab, dan ekspor *Daftar Istilah* (`مسرد المصطلحات`).
   - `docx_extract.py` — Ekstrak `.docx` Indonesia (heading, paragraf, bold/italic, tabel, catatan kaki/akhir) ke Markdown siap terjemah.
   - `docx_rtl_builder.py` — Konversi Markdown Arab ke `.docx` RTL akademik (margin jilid kanan 4 cm, font Arab, tabel RTL `<w:bidiVisual/>`, catatan kaki native Word, penomoran halaman, opsi angka Barat/Timur) **atau** *RTL hardening* 6 lapis OOXML pada `.docx` yang sudah ada.

---

## Struktur Repositori

```text
kitabah-skill/
├── .agents/
│   └── skills.json                                # Auto-discovery untuk Google Antigravity
├── skills/
│   └── kitabah-tarjamah/
│       ├── SKILL.md                               # Instruksi utama (4 mode + 4 tahap pipeline)
│       ├── references/
│       │   ├── anti-aranjiyyah.md                 # Kaidah anti-'Aranjiyyah & false friends ID->AR
│       │   ├── humanize-arabic-academic.md        # Humanisasi terkalibrasi & anti-over-polishing
│       │   ├── modes-and-registers.md             # Panduan mode akademik, turats, abstrak, & edit
│       │   ├── orthography-and-citations.md       # Imla', hamzah, sitasi Arab, singkatan footnote, gramatika
│       │   ├── academic-qa-checklist.md           # Checklist QA 3 lapis, hedging, negasi & modalitas
│       │   └── glossary-pba-bsa-methodology.md    # Bank istilah resmi PBA, BSA, & Metodologi
│       ├── scripts/
│       │   ├── audit_arabic.py                    # Audit Arab + Bilingual QA Gate (--source)
│       │   ├── doc_pipeline.py                    # Resumable chunk, plan, record, strict merge, & TM
│       │   ├── glossary_manager.py                # Manajemen glosarium lintas bab
│       │   ├── docx_extract.py                    # Ekstrak .docx Indonesia -> Markdown
│       │   └── docx_rtl_builder.py                # Buat & harden .docx RTL Microsoft Word
│       └── assets/
│           ├── starter-glossary-pba-bsa.json      # 145 istilah bawaan PBA/BSA/Metodologi
│           └── thesis-chapter-template.md         # Template struktur bab skripsi/tesis Arab
├── dist/
│   ├── kitabah-tarjamah-gemini.zip                # Paket Skill 100% Markdown murni khusus Google Gemini (Keterampilan -> Upload)
│   ├── kitabah-tarjamah.zip                       # Paket Skill lengkap (+ skrip Python) untuk Claude Skills / GitHub Releases
│   ├── chatbot-knowledge-pack.zip                 # Paket berkas datar untuk Custom GPT / Gemini Gem / Claude Project
│   └── PORTABLE-PROMPT.md                         # Prompt all-in-one (<=8.000 kar) untuk ChatGPT/Gemini/Claude
├── examples/
│   ├── sample-id-pba.md                           # Contoh sumber teks skripsi PBA Indonesia
│   └── sample-ar-bad-vs-good.md                   # Perbandingan terjemahan AI mentah vs kitabah-tarjamah
├── scripts/
│   ├── install.sh                                 # Installer global untuk WSL / Linux / macOS
│   ├── install.ps1                                # Installer global untuk Windows PowerShell
│   └── package_dist.py                            # Pembungkus ulang paket dist/ setelah skill diedit
└── README.md
```

---

## Cara Pakai untuk Pengguna Umum (ChatGPT, Claude, & Gemini)

Pengguna awam (mahasiswa, dosen, atau peneliti) **tidak perlu mengerti terminal atau Python**. Cukup gunakan paket di folder `dist/`:

### 1. ChatGPT (Custom GPT — Bisa Dibagikan Lewat 1 Link Publik)
1. Buka **ChatGPT → Explore GPTs → Create** (atau gunakan fitur **Projects**).
2. Salin seluruh isi [`dist/PORTABLE-PROMPT.md`](dist/PORTABLE-PROMPT.md) ke kolom **Instructions** *(sudah dirancang di bawah batas 8.000 karakter Custom GPT)*.
3. Unduh & ekstrak [`dist/chatbot-knowledge-pack.zip`](https://github.com/ibnualwan22/kitabah-skill/raw/main/dist/chatbot-knowledge-pack.zip) lalu unggah berkas `01–08` (referensi & glosarium) serta `audit_arabic.py` & `docx_rtl_builder.py` ke bagian **Knowledge**.
4. Aktifkan **Code Interpreter & Data Analysis** agar ChatGPT juga dapat menjalankan audit otomatis dan membuat file Word (`.docx`) RTL siap unduh.

### 2. Claude (Web / Desktop)
- **Via Claude Skills (paling praktis):** unduh & unggah langsung [`dist/kitabah-tarjamah.zip`](https://github.com/ibnualwan22/kitabah-skill/raw/main/dist/kitabah-tarjamah.zip) melalui **Settings → Capabilities → Skills**.
- **Via Claude Projects:** tempel [`dist/PORTABLE-PROMPT.md`](dist/PORTABLE-PROMPT.md) ke **Project Instructions**, lalu unduh & unggah isi [`dist/chatbot-knowledge-pack.zip`](https://github.com/ibnualwan22/kitabah-skill/raw/main/dist/chatbot-knowledge-pack.zip) ke **Project Knowledge**.

### 3. Google Gemini (Keterampilan / Skills — Paling Praktis!)
- **Via menu `Keterampilan` (*Skills*):**
  1. Buka **Gemini → Jelajahi / Keterampilan → Buat → Upload**.
  2. Unduh & unggah langsung **[`dist/kitabah-tarjamah-gemini.zip`](https://github.com/ibnualwan22/kitabah-skill/raw/main/dist/kitabah-tarjamah-gemini.zip)** *(paket khusus 100% Markdown murni tanpa skrip `.py`, agar langsung berjalan penuh tanpa diblokir sandbox keamanan Gemini)*.
- **Via Gems (opsional):** buat **New Gem**, tempel [`dist/PORTABLE-PROMPT.md`](dist/PORTABLE-PROMPT.md) di *Instructions*, dan unggah berkas `01–08` dari [`dist/chatbot-knowledge-pack.zip`](https://github.com/ibnualwan22/kitabah-skill/raw/main/dist/chatbot-knowledge-pack.zip) di *Knowledge*.

### 4. Chat Gratis Biasa (Tanpa Setup / Tanpa Akun Berbayar)
Buka chat baru di ChatGPT / Claude / Gemini gratis, **salin-tempel isi [`dist/PORTABLE-PROMPT.md`](dist/PORTABLE-PROMPT.md)** di pesan pertama, lalu kirim paragraf skripsi/tesis yang ingin diterjemahkan atau disunting.

*(Jika Anda memodifikasi isi skill di masa depan, jalankan `python3 scripts/package_dist.py` untuk memperbarui ketiga file `.zip` di `dist/` secara otomatis.)*

---

## Cara Memasang di AI Coding Agent (Fitur Penuh)

### 1. Google Antigravity
- **Level Workspace (otomatis):** Saat membuka folder `kitabah-skill`, Antigravity langsung memuat skill lewat `.agents/skills.json`.
- **Level Global (aktif di semua proyek):**
  - Linux / WSL / macOS: `bash scripts/install.sh antigravity`
  - Windows PowerShell: `.\scripts\install.ps1 -Target antigravity`

### 2. Claude Code, Cursor, Codex, atau Semua Sekaligus
```bash
# Pilih target: antigravity | claude | cursor | codex | all
bash scripts/install.sh all
```
Atau pasang langsung dari GitHub:
```bash
npx skills add ibnualwan22/kitabah-skill --global
```

---

## Contoh Perintah ke AI Agent

- **Terjemahan Skripsi / Tesis Utuh (Mode `akademik`):**
  > *"Gunakan skill `kitabah-tarjamah` untuk menerjemahkan `tesis-id.docx` ke Bahasa Arab Fusha mode `akademik`, pecah per chunk dengan `doc_pipeline.py`, kunci glosarium di `glossary.json`, jalankan Bilingual QA Gate (`audit_arabic.py --source`), lalu ekspor ke `tesis-ar.docx`."*
- **Suntingan Bedah Presisi Tanpa Menulis Ulang Total (Mode `edit`):**
  > *"Gunakan skill `kitabah-tarjamah` mode `edit` (surgical edit) untuk mengaudit dan menyunting draf Arab saya di `bab2-ar.md` terhadap `bab2-id.md`. Pertahankan gaya asli saya, perbaiki hanya cacat makna/istilah/imla', dan tampilkan tabel `Before | After | Reason`."*
- **Abstrak Jurnal (Mode `abstrak`):**
  > *"Terjemahkan abstrak tesis ini dengan `kitabah-tarjamah` mode `abstrak` (150–250 kata, angka Arab-Timur ٠-٩) dan pastikan lulus `--strict`."*
- **Kajian Kitab / Nahwu / Balaghah (Mode `turats`):**
  > *"Terjemahkan subbab analisis balaghah ini menggunakan `kitabah-tarjamah` mode `turats` dan beri catatan verifikasi jika ada kutipan kitab klasik yang perlu dicocokkan."*

---

## Penggunaan Skrip Secara Langsung (CLI)

```bash
# 1. Audit Arab + Bilingual QA Gate (sumber Indonesia vs terjemahan Arab)
python3 skills/kitabah-tarjamah/scripts/audit_arabic.py hasil_ar.md --source sumber_id.md --mode akademik --strict

# 2. Pipeline skripsi/tesis panjang (chunk -> plan -> record -> merge -> Translation Memory)
python3 skills/kitabah-tarjamah/scripts/doc_pipeline.py chunk tesis-id.md --out-dir work/
python3 skills/kitabah-tarjamah/scripts/doc_pipeline.py plan work/
python3 skills/kitabah-tarjamah/scripts/doc_pipeline.py record work/ chunk0001 --status done
python3 skills/kitabah-tarjamah/scripts/doc_pipeline.py merge work/ --out tesis-ar.md --strict
python3 skills/kitabah-tarjamah/scripts/doc_pipeline.py tm-learn tm.json bab1-id.md bab1-ar.md
python3 skills/kitabah-tarjamah/scripts/doc_pipeline.py tm-lookup tm.json bab5-id.md

# 3. Manajemen glosarium lintas bab
python3 skills/kitabah-tarjamah/scripts/glossary_manager.py init glossary.json
python3 skills/kitabah-tarjamah/scripts/glossary_manager.py scan glossary.json bab1-id.md
python3 skills/kitabah-tarjamah/scripts/glossary_manager.py verify glossary.json bab1-id.md bab1-ar.md --strict

# 4. Ekstrak .docx Indonesia & bangun / harden .docx RTL Arab
python3 skills/kitabah-tarjamah/scripts/docx_extract.py bab1-id.docx --out bab1-id.md
python3 skills/kitabah-tarjamah/scripts/docx_rtl_builder.py --from-md bab1-ar.md bab1-ar.docx --font "Traditional Arabic" --size 16
python3 skills/kitabah-tarjamah/scripts/docx_rtl_builder.py --harden draf_word.docx final_rtl.docx
```

---

## Kredit & Inspirasi Open-Source (MIT)

Skill ini memadukan dan mengkustomisasi praktik terbaik dari ekosistem *Agent Skills* open-source untuk kebutuhan khusus terjemahan & penyuntingan ilmiah **Indonesia → Arab Fusha (PBA/BSA/Skripsi–Disertasi)**:
- `specailm5/arabic-academic-skill` (MIT) — kaidah penulisan akademik berbasis *Sulaiman, Mahjoub, Al-Mar'ashli*, aturan *satu istilah per konsep*, *hedging*, sitasi & singkatan footnote Arab, dan prinsip *«التحرير لا إعادة الكتابة»*.
- `specailm5/arabic-writing-skill` — pendekatan anti-*Al-'Aranjiyyah* (Ahmad Al-Ghamdi) dan pemeriksaan kalk sintaksis otomatis.
- `abduallahJamal/qalam-skills` (MIT) — arsitektur *Bilingual QA Gate*, *resumable structure-safe chunking*, *strict merge*, *Translation Memory*, dan protokol *editor-not-rewriter*.
- `gencharitaci/humanize-skills` & `blader/humanizer` — kerangka *Two-Pass Humanization* dan katalog anti-klise AI.
- `Wooinxlkz/Arabic-formal-writer` — disiplin ortografi, hamzah, dan konsistensi angka.
- `muhmoosa/claude-arabic-docs` — arsitektur *hardening* 6 lapisan OOXML RTL untuk Microsoft Word.
