#!/usr/bin/env python3
"""
package_dist.py — Bangun paket distribusi siap pakai untuk seluruh platform.

Menghasilkan di folder `dist/`:
1. `dist/kitabah-tarjamah-gemini.zip`
   Arsip Skill 100% Markdown murni (TANPA skrip .py/.sh dan TANPA perintah eksekusi)
   khusus agar lolos filter keamanan & langsung berjalan di **Google Gemini (Keterampilan -> Upload)**
   maupun chatbot non-eksekusi lainnya.
2. `dist/kitabah-tarjamah.zip`
   Arsip lengkap Agent Skill (SKILL.md + references/ + scripts/*.py + assets/)
   untuk **Claude Skills (dengan Code Execution)**, GitHub Releases, dan pemasangan lokal.
3. `dist/chatbot-knowledge-pack.zip`
   Berkas datar (00-08 + skrip .py) siap unggah ke Knowledge pada **ChatGPT Custom GPT**,
   **Gemini Gems**, atau **Claude Projects**.
4. Validasi panjang `dist/PORTABLE-PROMPT.md` (<= 8.000 karakter untuk Custom GPT).

Penggunaan:
    python3 scripts/package_dist.py
"""

from __future__ import annotations

import re
import sys
import zipfile
from pathlib import Path

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = REPO_ROOT / "skills" / "kitabah-tarjamah"
DIST_DIR = REPO_ROOT / "dist"
PORTABLE_PROMPT = DIST_DIR / "PORTABLE-PROMPT.md"
CUSTOM_GPT_MAX_CHARS = 8000

GEMINI_SKILL_MD = """---
name: kitabah-tarjamah
description: >-
  Menerjemahkan dan menyunting karya tulis ilmiah berbahasa Indonesia (skripsi,
  tesis, disertasi, artikel jurnal, abstrak, dan proposal) ke dalam Bahasa Arab
  Fusha resmi yang rapi, akademis, bebas 'Aranjiyyah (calques), dan alami —
  dengan keahlian khusus pada bidang Bahasa Arab (BSA), Pendidikan Bahasa Arab
  (PBA/TAFL), dan metodologi penelitian. Mendukung 4 mode (akademik, turats,
  abstrak, dan surgical edit) serta audit bilingual mandiri tanpa skrip eksternal.
license: MIT
metadata:
  author: kitabah-skill
  version: "2.0.0-gemini"
  edition: "Prompt-Only Pure Markdown (No Executable Scripts)"
  domain: "Indonesian-to-Arabic Academic Translation & Editing (PBA, BSA, Thesis & Dissertation)"
---

# Kitabah Tarjamah — Terjemahan & Penyuntingan Ilmiah Indonesia → Arab Fusha

Skill ini memandu penerjemahan dan penyuntingan karya tulis ilmiah berbahasa Indonesia (skripsi, tesis, disertasi, makalah, artikel jurnal, proposal, dan abstrak — termasuk dari teks maupun foto/gambar halaman naskah) ke dalam **Bahasa Arab Fusha akademik yang autentik, jernih, presisi secara metodologis, bebas *'Aranjiyyah*, serta setia pada data dan *voice* penulis**.

---

## 1. Empat Mode Kerja (Default: `akademik`)

Tentukan mode berdasarkan permintaan pengguna atau jenis naskah. Detail lengkap tersedia di [references/modes-and-registers.md](./references/modes-and-registers.md).

| Mode | Konteks / Jenis Naskah | Prinsip Bahasa & Aksi |
| :--- | :--- | :--- |
| **`akademik`** *(default)* | Skripsi, tesis, disertasi, Bab I–V, kajian PBA, metodologi, hasil & pembahasan | Fusha akademik kontemporer yang *razin* (رصين), lugas, dominan kalimat *fi'liyyah* aktif, satu istilah per konsep, bebas *'Aranjiyyah* |
| **`turats`** | Kajian kitab klasik, nahwu-sharaf, balaghah, filologi, tafsir, hadis, fikih, adab | Fusha ilmiah kesarjanaan *muhaqqiqin*, menjaga terminologi turats autentik & adab periwayatan |
| **`abstrak`** | Abstrak (*mulakhkhash* / ملخص البحث), artikel jurnal terakreditasi | Sangat padat (*إيجاز بلا إخلال*, 150–300 kata), langsung memadatkan tujuan–metode–temuan angka–simpulan + 4–6 kata kunci |
| **`edit`** *(Surgical Edit)* | Menyunting/mengaudit draf Arab yang **sudah ada** tanpa merusak gaya asli penulis | **Editor, bukan *rewriter*:** pertahankan struktur & *voice* asli, perbaiki hanya cacat nyata (`Blocking/Major/Minor`), sertakan tabel `Before \\| After \\| Reason` |

---

## 2. Alur Kerja Terjemahan 4 Tahap

### Tahap 1 — Baca Sumber Utuh & Kunci Glosarium
1. Jika input berupa **gambar/foto naskah**, baca seluruh teksnya secara teliti (termasuk judul bab, subjudul, sitasi, angka statistik, tabel, dan catatan kaki) dan perbaiki salah ketik jelas pada teks sumber bila ada (sambil mencatatnya singkat).
2. Petakan istilah kunci naskah berdasarkan [references/glossary-pba-bsa-methodology.md](./references/glossary-pba-bsa-methodology.md) dan kunci **satu padanan Arab baku untuk setiap konsep** (*كلمة واحدة للمفهوم*).
3. Tetapkan konvensi secara konsisten di seluruh teks:
   - **Sistem angka**: pilih SATU saja — Arab-Barat (`0-9`) atau Arab-Timur (`٠-٩`), jangan dicampur.
   - **Sebutan penulis**: gaya impersonal (`تشير النتائج` / `تتناول الدراسة`) atau `الباحث` / `الباحثة`; hindari `أنا` / `نحن`.

### Tahap 2 — Terjemahan Bermakna Berbasis Sintaksis Arab & Amanah Ilmiah
Patuhi kaidah di [references/anti-aranjiyyah.md](./references/anti-aranjiyyah.md) dan [references/orthography-and-citations.md](./references/orthography-and-citations.md):
1. **Susun ulang dengan logika kalimat Arab** (*إعادة الصياغة بالعقلية العربية*), bukan terjemahan kata per kata.
2. **Hapus *Al-'Aranjiyyah***:
   - Dilarang pasif berpelaku (`تم + مصدر + من قِبل / بواسطة`); gunakan *fi'il* aktif atau *mabni lil-majhul* asli tanpa pelaku.
   - Dilarang `الغير / للغير + كلمة` (gunakan `للناطقين بغيرها` / `غير المباشر`), `نفس الـ...` (gunakan `المشكلة نفسها`), `حيث أن` (gunakan `حيث إنّ`), `كافة الـ...` (`جميع الـ...` / `... كافةً`), `كـ` fungsional (`كأداة` ❌ → `أداةً للتواصل` ✅), obral `قام/القيام بـ`, dan `بشكل/بصورة + صفة` (ganti dengan *maf'ul muthlaq* atau *hal*).
   - Hindari *'athf 'ala al-mudhaf* di judul (`حقيقة وأهداف تعليم العربية` ❌ → `ماهية تعليم العربية وأهدافه` ✅), dan jangan beri tanda titik di akhir judul.
3. **Waspadai *False Friends* Indonesia–Arab**: *kalimat* = `جملة` (bukan `كلمة`), *masyarakat* = `مجتمع` (bukan `مشاركة`), *hasil belajar* = `التحصيل الدراسي`, *Tinjauan Pustaka* teoritis = `مراجعة الأدبيات` (bedakan dari *Penelitian Terdahulu* = `الدراسات السابقة`), *calon mahasiswa* = `الطالب المقبل على الدراسة الجامعية` (bukan `الطلاب المحتملين`), *tugas akademik* = `التكاليف الأكاديمية`.
4. **Presisi kala kata kerja, *hedging*, negasi, & modalitas**:
   - *Madhi* untuk prosedur & temuan yang sudah dilakukan; *Mudhari'* untuk teori & fakta umum.
   - *Hedging* (`تشير النتائج إلى`، `يُرجَّح`) dipakai pada interpretasi/pembahasan, **bukan** pada angka hasil.
   - Pastikan tidak ada negasi (`لا، لم، لن، ليس`) atau modalitas (`يجب` = harus, `ينبغي` = perlu, `يجوز/يمكن` = boleh/dapat) yang hilang atau tertukar.
5. **Anti-Fabrikasi Mutlak**:
   - Pertahankan 100% angka statistik, tahun, halaman, nama penulis, dan struktur tabel persis sesuai sumber.
   - **Ayat Al-Qur'an (`﴿...﴾`), Hadis, & kutipan kitab *turats***: jangan menerjemahkan balik terjemahan Indonesia seolah-olah itu lafaz Arab aslinya; cantumkan catatan `[تنبيه تحريري: يُرجى مطابقة النص العربي الأصلي مع المصدر]`.

### Tahap 3 — Humanisasi Terkalibrasi (Alami, Anti-*Over-Polishing*)
Patuhi [references/humanize-arabic-academic.md](./references/humanize-arabic-academic.md):
1. Sapu bersih klise AI Arab (`يلعب دوراً محورياً`, `حجر الزاوية`, `في عالمنا المعاصر`, `يُعدّ بمثابة`, `يكتسي أهمية بالغة`, `لا يخفى على أحد`, `مما لا شك فيه`, `الغوص في`, `تسلّط الضوء على`, `وفي الختام`, `ليس/لا ... فقط ... بل أيضاً`, `من الجدير بالذكر`, `وفي هذا السياق`).
2. **Satu istilah per konsep**: hindari memutar sinonim secara agresif (*forced synonym cycling*).
3. **Hindari *over-polishing* puitis**: pilih diksi akademik lugas dan jernih dibanding ungkapan dramatis artifisial.
4. **Harakat hemat realistis**: jangan menaruh syaddah pada kata umum yang jelas dibaca (`المتعلم`, `المعلم`); bubuhkan harakat hanya pada *mabni lil-majhul* (`يُوجَّه`, `تُصاغ`), pembeda makna (`مِنْ ثَمَّ`, `تعلّم`), dan *tanwin fath* yang konsisten.
5. **Variasikan ritme kalimat**: padukan kalimat ringkas (8–14 kata) dengan kalimat analitis majemuk (20–30 kata) tanpa membuka dua paragraf berturut-turut dengan penghubung yang sama.

### Tahap 4 — Audit Mandiri Bilingual (Sebelum Menyerahkan Hasil)
Sebelum menulis jawaban final, jalankan pemeriksaan mandiri sesuai [references/academic-qa-checklist.md](./references/academic-qa-checklist.md):
- [ ] Semua kalimat, heading, tabel, catatan kaki, dan angka sumber hadir 1:1 tanpa terpotong.
- [ ] 0 *'Aranjiyyah*, 0 klise AI Arab, 0 salah hamzah (*qath'* vs *washl*), 0 salah `ة/ه` atau `ى/ي`, `و` menempel kata berikutnya.
- [ ] Tanda baca Arab resmi (`،` `؛` `؟`) tanpa spasi sebelumnya; semua kurung `() «» ﴿﴾` berpasangan; konsisten 1 sistem angka.
- [ ] *'Adad-ma'dud* (3–10 jamak majrur seperti `خمسة طلابٍ`) dan *jam' taksir* (`المعايير`) tepat.

---

## 3. Mode `edit` (*Surgical Edit* — Penyuntingan Bedah Presisi)

Saat pengguna mengirim draf Arab yang sudah ada untuk disunting:
1. Pertahankan *voice*, alur, dan kalimat yang sudah benar.
2. Perbaiki **hanya** cacat yang dapat dibela (`Blocking`: salah makna/negasi/data; `Major`: *'Aranjiyyah*, salah istilah bab, salah *imla'*; `Minor`: tanda baca/spasi).
3. Sajikan teks hasil suntingan bersih diikuti tabel `No | Sebelum | Sesudah | Tingkat | Alasan`.

---

## 4. Format Penyajian Jawaban

1. **Teks Arab Final** — disajikan bersih siap salin (tanpa *blockquote* miring agar rapi saat ditempel ke Word).
2. **Ringkasan Singkat (Bahasa Indonesia)** — mode yang dipakai, daftar singkat istilah kunci yang dibakukan, serta catatan verifikasi kutipan bila ada.

---

## 5. Peta Referensi Bundel

- [references/anti-aranjiyyah.md](./references/anti-aranjiyyah.md)
- [references/humanize-arabic-academic.md](./references/humanize-arabic-academic.md)
- [references/modes-and-registers.md](./references/modes-and-registers.md)
- [references/orthography-and-citations.md](./references/orthography-and-citations.md)
- [references/academic-qa-checklist.md](./references/academic-qa-checklist.md)
- [references/glossary-pba-bsa-methodology.md](./references/glossary-pba-bsa-methodology.md)
- [assets/thesis-chapter-template.md](./assets/thesis-chapter-template.md)
"""


def sanitize_ref_for_gemini(text: str) -> str:
    """Remove references to local Python CLI scripts so Gemini never flags executable code."""
    text = re.sub(
        r"Versi terstruktur JSON untuk skrip `glossary_manager\.py` tersedia di \[.*?\]\(.*?\)\.",
        "Gunakan tabel istilah di bawah ini secara konsisten lintas bab.",
        text,
    )
    text = re.sub(
        r"Sudah diaudit dengan `python3 scripts/audit_arabic\.py.*?` dan lulus dengan skor ≥ 85\.",
        "Sudah melewati pemeriksaan mandiri seluruh butir di `references/academic-qa-checklist.md` (0 'Aranjiyyah, 0 klise AI, 0 salah imla').",
        text,
    )
    return text


def build_gemini_zip() -> Path:
    """Build a 100% pure-Markdown skill ZIP with ZERO scripts or executable files for Gemini Skills."""
    out_zip = DIST_DIR / "kitabah-tarjamah-gemini.zip"
    ref_files = sorted((SKILL_DIR / "references").glob("*.md"))
    template_file = SKILL_DIR / "assets" / "thesis-chapter-template.md"

    count = 0
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("kitabah-tarjamah/SKILL.md", GEMINI_SKILL_MD.encode("utf-8"))
        count += 1
        for rf in ref_files:
            cleaned = sanitize_ref_for_gemini(rf.read_text(encoding="utf-8"))
            zf.writestr(f"kitabah-tarjamah/references/{rf.name}", cleaned.encode("utf-8"))
            count += 1
        zf.writestr(
            "kitabah-tarjamah/assets/thesis-chapter-template.md",
            template_file.read_text(encoding="utf-8").encode("utf-8"),
        )
        count += 1

    # Strict verification: ZERO .py, .sh, .ps1, .json files inside Gemini ZIP
    with zipfile.ZipFile(out_zip, "r") as zf:
        for name in zf.namelist():
            if not name.endswith(".md"):
                raise ValueError(f"Non-Markdown file found in Gemini ZIP: {name}")
    print(f"[OK] Gemini Pure-Markdown Skill ZIP dibuat -> {out_zip} ({count} berkas .md murni, {out_zip.stat().st_size:,} byte)")
    return out_zip


def build_skill_zip() -> Path:
    out_zip = DIST_DIR / "kitabah-tarjamah.zip"
    count = 0
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(SKILL_DIR.rglob("*")):
            if path.is_dir() or "__pycache__" in path.parts or path.name.endswith(".pyc"):
                continue
            arcname = Path("kitabah-tarjamah") / path.relative_to(SKILL_DIR)
            zf.write(path, arcname.as_posix())
            count += 1
    print(f"[OK] Full Skill ZIP dibuat -> {out_zip} ({count} berkas, {out_zip.stat().st_size:,} byte)")
    return out_zip


def build_knowledge_pack_zip() -> Path:
    out_zip = DIST_DIR / "chatbot-knowledge-pack.zip"
    files_to_pack = [
        (PORTABLE_PROMPT, "00-PORTABLE-PROMPT-COPY-PASTE.md"),
        (SKILL_DIR / "references" / "anti-aranjiyyah.md", "01-anti-aranjiyyah.md"),
        (SKILL_DIR / "references" / "humanize-arabic-academic.md", "02-humanize-arabic-academic.md"),
        (SKILL_DIR / "references" / "modes-and-registers.md", "03-modes-and-registers.md"),
        (SKILL_DIR / "references" / "orthography-and-citations.md", "04-orthography-and-citations.md"),
        (SKILL_DIR / "references" / "academic-qa-checklist.md", "05-academic-qa-checklist.md"),
        (SKILL_DIR / "references" / "glossary-pba-bsa-methodology.md", "06-glossary-pba-bsa-methodology.md"),
        (SKILL_DIR / "assets" / "starter-glossary-pba-bsa.json", "07-starter-glossary-pba-bsa.json"),
        (SKILL_DIR / "assets" / "thesis-chapter-template.md", "08-thesis-chapter-template.md"),
        (SKILL_DIR / "scripts" / "audit_arabic.py", "audit_arabic.py"),
        (SKILL_DIR / "scripts" / "docx_rtl_builder.py", "docx_rtl_builder.py"),
    ]
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for src, flat_name in files_to_pack:
            if not src.exists():
                raise FileNotFoundError(f"Berkas wajib tidak ditemukan: {src}")
            zf.write(src, flat_name)
    print(f"[OK] Chatbot Knowledge Pack dibuat -> {out_zip} ({len(files_to_pack)} berkas, {out_zip.stat().st_size:,} byte)")
    return out_zip


def verify_portable_prompt() -> None:
    if not PORTABLE_PROMPT.exists():
        raise FileNotFoundError(f"PORTABLE-PROMPT.md tidak ditemukan: {PORTABLE_PROMPT}")
    text = PORTABLE_PROMPT.read_text(encoding="utf-8")
    char_len = len(text)
    status = "OK" if char_len <= CUSTOM_GPT_MAX_CHARS else "MELEBIHI BATAS"
    print(f"[{status}] PORTABLE-PROMPT.md: {char_len:,} / {CUSTOM_GPT_MAX_CHARS:,} karakter (Custom GPT Instructions limit)")
    if char_len > CUSTOM_GPT_MAX_CHARS:
        raise ValueError(
            f"PORTABLE-PROMPT.md ({char_len} karakter) melebihi batas Custom GPT ({CUSTOM_GPT_MAX_CHARS} karakter)!"
        )


def main() -> int:
    DIST_DIR.mkdir(parents=True, exist_ok=True)
    verify_portable_prompt()
    z0 = build_gemini_zip()
    z1 = build_skill_zip()
    z2 = build_knowledge_pack_zip()
    for zpath in (z0, z1, z2):
        with zipfile.ZipFile(zpath, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                print(f"Error: Arsip korup pada {zpath} ({bad})", file=sys.stderr)
                return 1
    print("[OK] Integritas seluruh arsip distribusi terverifikasi!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
