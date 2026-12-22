---
name: kitabah-tarjamah
description: >-
  Menerjemahkan dan menyunting karya tulis ilmiah berbahasa Indonesia (skripsi,
  tesis, disertasi, artikel jurnal, abstrak, dan proposal) ke dalam Bahasa Arab
  Fusha resmi yang rapi, akademis, bebas 'Aranjiyyah (calques), dan bertingkat
  humanize tinggi — dengan keahlian khusus pada bidang Bahasa Arab (BSA),
  Pendidikan Bahasa Arab (PBA/TAFL), dan metodologi penelitian. Mendukung 4 mode
  (akademik, turats, abstrak, surgical edit), Bilingual QA Gate, pipeline chunk
  & Translation Memory untuk tesis/disertasi utuh, manajemen glosarium antar-bab,
  serta konversi/ekspor Word (.docx) RTL. Gunakan skill ini untuk penerjemahan
  Indonesia ke Arab akademik, penyuntingan bedah presisi naskah Arab, audit
  kualitas bahasa/sitasi, atau pembuatan dokumen .docx RTL.
license: MIT
compatibility: >-
  Cross-platform Agent Skill (Antigravity, Claude Code, Cursor, Codex).
  Helper scripts require Python 3.9+ (standard library only, zero pip dependencies).
metadata:
  author: kitabah-skill
  version: "2.0.0"
  domain: "Indonesian-to-Arabic Academic Translation & Editing (PBA, BSA, Thesis & Dissertation)"
  academic_grounding: "Sulaiman (2023), Mahjoub, Al-Mar'ashli (2016), Al-Ghamdi (Al-'Aranjiyyah)"
---

# Kitabah Tarjamah v2.0 — Terjemahan & Penyuntingan Ilmiah Indonesia → Arab Fusha

Skill ini memandu agen menerjemahkan dan menyunting karya tulis ilmiah Indonesia (skripsi, tesis, disertasi, artikel jurnal, proposal, dan abstrak) menjadi **Bahasa Arab Fusha akademik yang autentik, jernih, presisi secara metodologis, bebas *'Aranjiyyah*, serta setia pada data dan *voice* penulis**.

---

## 1. Empat Mode Kerja (Pilih Sesuai Tugas)

Tentukan mode sejak awal berdasarkan permintaan pengguna atau jenis naskah (default: **`akademik`**). Rujuk detail dan contoh tiap mode di [references/modes-and-registers.md](./references/modes-and-registers.md).

| Mode | Pemicu / Konteks | Prinsip Bahasa & Aksi |
| :--- | :--- | :--- |
| **`akademik`** *(default)* | Skripsi, tesis, disertasi, bab metodologi, hasil & pembahasan, PBA, jurnal pendidikan | Fusha akademik kontemporer yang *razin* (رصين), lugas, dominan kalimat fi'liyyah aktif, satu istilah per konsep, bebas *'Aranjiyyah* |
| **`turats`** | Kajian teks klasik, nahwu-sharaf, balaghah, filologi, tafsir, hadis, fikih, ushul, adab | Fusha ilmiah kesarjanaan *muhaqqiqin*, menjaga terminologi kitab *turats* autentik & adab periwayatan |
| **`abstrak`** | Abstrak (*mulakhkhash* / ملخص البحث), artikel jurnal terakreditasi, ringkasan eksekutif | Sangat padat (*إيجاز بلا إخلال*, 150–300 kata), langsung menembak tujuan–metode–temuan–simpulan + 4–6 kata kunci |
| **`edit`** *(Surgical Edit)* | Menyunting, memoles, atau mengaudit draf Arab yang **sudah ada** tanpa merusak gaya asli penulis | **Editor, bukan *rewriter*:** pertahankan struktur & *voice* asli, perbaiki hanya cacat nyata (`Blocking/Major/Minor`), sertakan tabel `Before \| After \| Reason` |

---

## 2. Alur Kerja 4 Tahap (Untuk Terjemahan Baru)

> Jika pengguna meminta penyuntingan draf Arab yang sudah jadi, gunakan **Mode `edit` (Bagian 3)** — jangan lakukan *full rewrite* tanpa diminta.

### Tahap 1 — Persiapan Sumber, Chunking (Naskah Panjang), & Kunci Glosarium
1. **Jika sumber berupa file `.docx`**: ekstrak dahulu ke Markdown terstruktur agar heading, tabel, dan catatan kaki terjaga:
   ```bash
   python3 scripts/docx_extract.py <input_id.docx> --out <draft_id.md>
   ```
2. **Jika naskah panjang (> 2.500 kata / multi-bab / skripsi–disertasi utuh)**: pecah ke chunk yang bisa di-resume agar tidak ada kalimat hilang atau istilah melenceng:
   ```bash
   python3 scripts/doc_pipeline.py chunk <draft_id.md> --out-dir work/
   python3 scripts/doc_pipeline.py plan work/
   ```
3. **Kunci glosarium & cek *Translation Memory***:
   ```bash
   python3 scripts/glossary_manager.py init glossary.json          # sekali di awal proyek
   python3 scripts/glossary_manager.py scan glossary.json <draft_id.md>
   python3 scripts/doc_pipeline.py tm-lookup tm.json <draft_id.md> # opsional jika tm.json ada
   ```
   Rujuk [references/glossary-pba-bsa-methodology.md](./references/glossary-pba-bsa-methodology.md) untuk istilah resmi PBA, BSA, metodologi penelitian, dan kelembagaan pendidikan Indonesia.
4. **Konfirmasi seperlunya (ringkas, 1 baris asumsi default jika tidak disebut)**:
   - Sistem angka: Arab-Barat (`0-9`) atau Arab-Timur (`٠-٩`) — wajib konsisten 100% dalam 1 dokumen.
   - Sebutan penulis: gaya impersonal (`تُشير النتائج` / `تتناول الدراسة`) atau `الباحث` / `الباحثة` — jangan memakai `أنا` atau `نحن` kecuali pedoman kampus mengizinkan.

### Tahap 2 — Terjemahan Bermakna Berbasis Sintaksis Arab & Amanah Ilmiah
Patuhi panduan inti di [references/anti-aranjiyyah.md](./references/anti-aranjiyyah.md), [references/orthography-and-citations.md](./references/orthography-and-citations.md), dan [references/academic-qa-checklist.md](./references/academic-qa-checklist.md):

1. **Pahami gagasan utuh per paragraf, lalu susun dengan logika kalimat Arab** (*إعادة الصياغة بالعقلية العربية*), bukan terjemahan kata per kata.
2. **Satu istilah untuk satu konsep (*كلمة واحدة للمفهوم*)**: jangan memutar-mutar sinonim untuk istilah teknis yang sama (`التحصيل الدراسي` tetap `التحصيل الدراسي`, jangan berganti-ganti menjadi `الأداء` lalu `النتيجة`).
3. **Kalimat aktif & bebas *'Aranjiyyah***: dilarang menulis `تم + مصدر + من قِبل/بواسطة`, `الغير/للغير + كلمة`, `نفس الـ...`, `حيث أن`, `كـ` fungsional (`كأداة`), dan obral `بشكل + صفة`.
4. **Presisi kala kata kerja, *hedging*, negasi, & modalitas**:
   - *Madhi* untuk prosedur dan temuan yang telah dilaksanakan; *Mudhari'* untuk prinsip teori/fakta umum; *Mustaqbal* untuk proposal.
   - *Hedging* hanya pada **interpretasi/pembahasan** (`تشير النتائج إلى`، `يُرجَّح`), **bukan pada fakta data**.
   - Periksa ulang setiap **negasi** (`لا، لم، لن، ليس`) dan **modalitas** (`يجب` = harus, `ينبغي` = perlu/seyogianya, `يجوز/يمكن` = boleh/dapat) agar makna ilmiah tidak pernah terbalik.
5. **Anti-Fabrikasi Mutlak**:
   - Seluruh angka statistik, tahun, halaman, nama penulis, dan struktur tabel harus persis sama dengan sumber.
   - **Ayat Al-Qur'an (`﴿...﴾`), Hadis, & kutipan kitab *turats***: jangan pernah menerjemahkan balik terjemahan Indonesia seolah-olah itu lafaz Arab aslinya! Jika naskah sumber tidak menyertakan teks Arab asli, ubah ke parafrase tidak langsung atau sertakan catatan `[تنبيه تحريري: يُرجى مطابقة النص العربي الأصلي مع المصدر]`.

### Tahap 3 — Humanisasi Terkalibrasi (Natural, Bukan *Over-Polished*)
Terapkan [references/humanize-arabic-academic.md](./references/humanize-arabic-academic.md):
1. **Surface Pass**: hapus klise AI Arab (*يلعب دوراً محورياً، حجر الزاوية، في عالمنا المعاصر، يُعدّ بمثابة، وفي الختام، تسلّط الضوء، الغوص في، علاوة على ذلك* beruntun) dan basa-basi pembuka (*جدير بالذكر، لا يخفى على أحد، وفي هذا السياق*).
2. **Anti-*Over-Polishing***: jangan memaksakan diksi super-puitis yang artifisial, jangan memutar sinonim secara agresif (*forced synonym cycling*), jangan menaruh harakat/syaddah pada kata biasa yang tidak rancu (tulis `المتعلم` dan `المعلم` polos, beri harakat hanya pada *mabni lil-majhul* seperti `يُوجَّه`/`تُصاغ` atau kata rawan *ilbas* seperti `مِنْ ثَمَّ`).
3. **Structural Pass**: padukan kalimat ringkas (8–14 kata) dengan kalimat analitis majemuk (20–32 kata), jaga kohesi semantik tanpa menumpuk penghubung mekanis di setiap awal paragraf.

### Tahap 4 — Bilingual QA Gate, Penggabungan, & Ekspor DOCX RTL
**Wajib jalankan audit otomatis** sebelum menyerahkan hasil akhir:
1. **Bilingual QA Gate** (memeriksa 6 dimensi kualitas Arab **sekaligus** 7 pemeriksaan lintas sumber–target: kecocokan angka, rasio panjang anti-terpotong, struktur heading/tabel/footnote, kurung berpasangan, duplikasi paragraf, baris Indonesia tersisa, dan higienitas Unicode):
   ```bash
   python3 scripts/audit_arabic.py <hasil_ar.md> --source <draft_id.md> --mode akademik --strict
   ```
   - Target wajib: **skor ≥ 85/100** dan **0 temuan `HIGH`**. Perbaiki semua temuan lalu audit ulang.
2. **Verifikasi glosarium**:
   ```bash
   python3 scripts/glossary_manager.py verify glossary.json <draft_id.md> <hasil_ar.md> --strict
   ```
3. **Jika memakai chunk pipeline (naskah panjang)**: catat tiap chunk yang lulus, gabungkan dengan `--strict`, lalu simpan pasangan yang disetujui ke *Translation Memory*:
   ```bash
   python3 scripts/doc_pipeline.py record work/ chunk0001 --status done
   python3 scripts/doc_pipeline.py merge work/ --out <final_ar.md> --strict
   python3 scripts/doc_pipeline.py tm-learn tm.json <draft_id.md> <final_ar.md>
   ```
4. **Ekspor atau *hardening* Word (`.docx`) RTL**:
   ```bash
   python3 scripts/docx_rtl_builder.py --from-md <final_ar.md> <final_ar.docx> --font "Traditional Arabic" --size 16
   # Atau perkuat 6 lapisan OOXML RTL pada file .docx yang sudah ada:
   python3 scripts/docx_rtl_builder.py --harden <input_ar.docx> <output_rtl.docx>
   ```

---

## 3. Alur Mode `edit` (*Surgical Edit* — Penyuntingan Bedah Presisi)

Gunakan alur ini ketika pengguna sudah memiliki draf Arab (hasil tulis sendiri atau hasil terjemahan yang ingin disempurnakan tanpa kehilangan *voice* asli atau memicu lonjakan detektor AI):

1. **Prinsip Utama**: *«Anda adalah editor akademik, bukan penulis ulang (rewriter).»* Setiap perubahan **harus bisa dibela** sebagai perbaikan **ketepatan makna, kebenaran kaidah/imla', kesesuaian istilah, atau penghapusan 'Aranjiyyah/klise nyata**. Alasan *"saya lebih suka ungkapan lain"* **bukan** alasan untuk membongkar kalimat yang sudah benar.
2. **Baca 3 Lapis** (detail di [references/academic-qa-checklist.md](./references/academic-qa-checklist.md)):
   - *Pass A (Target-only)*: baca draf Arab apa adanya untuk menandai kalimat tersendat, ambigu, atau *tsiqal*.
   - *Pass B (Source-aligned, jika ada sumber Indonesia)*: periksa 6 cacat kritis (makna berubah/terbalik, kalimat hilang, tambahan tak berdasar, istilah meleset, rujukan dhamir kabur, geser register).
   - *Pass C (Audit skrip)*: jalankan `audit_arabic.py <draf_ar.md>` (ditambah `--source` bila ada naskah Indonesia).
3. **Klasifikasikan Temuan**: `Blocking` (salah makna/data/kaidah fatal) · `Major` (*'Aranjiyyah*, istilah salah bab, salah *imla'*) · `Minor` (tanda baca, spasi, variasi halus) · `Note` (pilihan gaya opsional — biarkan peneliti memutuskan).
4. **Format Penyajian Mode `edit`**:
   - Teks Arab hasil suntingan bedah (hanya menyentuh titik yang perlu diperbaiki).
   - Tabel log perubahan ringkas: `No | Sebelum | Sesudah | Tingkat | Alasan`.
   - Nyatakan secara jujur hal apa yang **tidak** diverifikasi (mis. keaslian data lapangan atau kecocokan halaman buku fisik).

---

## 4. Peta Berkas Referensi & Skrip

- **Anti-'Aranjiyyah & *False Friends* ID→AR**: [references/anti-aranjiyyah.md](./references/anti-aranjiyyah.md)
- **Humanisasi & Kalibrasi Anti-*Over-Polishing***: [references/humanize-arabic-academic.md](./references/humanize-arabic-academic.md)
- **4 Mode Kerja (`akademik`, `turats`, `abstrak`, `edit`)**: [references/modes-and-registers.md](./references/modes-and-registers.md)
- **Imla', Sitasi Arab, Singkatan Footnote, & Gramatika Skripsi**: [references/orthography-and-citations.md](./references/orthography-and-citations.md)
- **Checklist QA Akademik & Terjemahan 3 Lapis**: [references/academic-qa-checklist.md](./references/academic-qa-checklist.md)
- **Glosarium PBA, BSA, & Metodologi**: [references/glossary-pba-bsa-methodology.md](./references/glossary-pba-bsa-methodology.md)
- **Aset**: [assets/starter-glossary-pba-bsa.json](./assets/starter-glossary-pba-bsa.json) · [assets/thesis-chapter-template.md](./assets/thesis-chapter-template.md)
