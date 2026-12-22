#!/usr/bin/env python3
"""
audit_arabic.py v2.0 — Audit Kualitas Arab Fusha Akademik + Bilingual QA Gate.

Memeriksa 9 dimensi secara otomatis (100% Python standard library, zero pip):
[Monolingual Arab]
1. Al-'Aranjiyyah (العَرَنْجِيَّة) & kalk sintaksis Indonesia/Inggris -> Arab
2. Klise AI Arab (بصمات الذكاء الاصطناعي) & pengulangan kopula
3. Kaidah Imla', Hamzah, & Gramatika Skripsi (العدد والمعدود، المعايير، التاء المربوطة)
4. Tanda Baca Arab resmi (، ؛ ؟), spasi tanda baca, & keseimbangan kurung (() «» ﴿﴾)
5. Konsistensi sistem angka (Barat 0-9 vs Timur ٠-٩)
6. Ritme kalimat (burstiness), duplikasi paragraf, & higienitas Unicode (tatweel, PDF forms, harakat berlebih)

[Bilingual QA Gate — aktif otomatis saat --source <sumber_id.md|docx> diberikan]
7. Kecocokan angka statistik, tahun, persentase, & halaman (sumber vs target)
8. Rasio panjang teks (anti-kalimat terpotong / omission & anti-padding)
9. Kecocokan struktur (heading, tabel, catatan kaki) & deteksi baris Indonesia yang belum diterjemahkan

Penggunaan:
    python3 audit_arabic.py hasil_ar.md --mode akademik --strict
    python3 audit_arabic.py hasil_ar.md --source sumber_id.md --mode akademik --strict
    python3 audit_arabic.py tesis_ar.docx --json
"""

from __future__ import annotations

import argparse
import collections
import json
import math
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

TASHKIL_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
DIACRITIC_MARK_RE = re.compile(r"[\u064B-\u065F\u0670]")
ARABIC_CHAR_RE = re.compile(r"[\u0600-\u06FF]")
ARABIC_WORD_RE = re.compile(r"[\u0621-\u064A\u0671]+")
# Exclude Quranic ornate parentheses (U+FD3E ﴿, U+FD3F ﴾) and Islamic ligatures (U+FDF0-U+FDFF e.g. ﷺ)
PRESENTATION_FORM_RE = re.compile(r"[\uFB50-\uFD3D\uFD40-\uFDEF\uFE70-\uFEFF]")
URL_RE = re.compile(r"https?://\S+|www\.\S+")
CODE_SPAN_RE = re.compile(r"`[^`]+`")
MARKDOWN_LINK_RE = re.compile(r"\[([^\]]+)\]\([^)]+\)")
EASTERN_TO_WESTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹٫", "01234567890123456789.")


@dataclass
class Issue:
    category: str       # aranjiyyah | ai_cliche | imla | punctuation | numerals | rhythm | bilingual | hygiene
    severity: str       # HIGH | MEDIUM | LOW
    line: int
    match: str
    message: str
    suggestion: str


def strip_tashkil(text: str) -> str:
    return TASHKIL_RE.sub("", text)


def normalize_digits_ascii(text: str) -> str:
    return text.translate(EASTERN_TO_WESTERN)


def read_input_text(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        return extract_text_from_docx(path)
    return path.read_text(encoding="utf-8")


def extract_text_from_docx(path: Path) -> str:
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    lines: List[str] = []
    with zipfile.ZipFile(path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            return ""
        root = ET.fromstring(zf.read("word/document.xml"))
        for p in root.findall(".//w:body//w:p", ns):
            texts = [t.text for t in p.findall(".//w:t", ns) if t.text]
            joined = "".join(texts).strip()
            if joined:
                lines.append(joined)
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Rule Catalogs (matched against tashkil-stripped Arabic text)
# ---------------------------------------------------------------------------

ARANJIYYAH_RULES: List[Tuple[str, str, str, str]] = [
    (
        r"(?:تم|تمت|يتم|تتم)\s+[\u0621-\u064A]+(?:\s+[\u0621-\u064A]+){0,6}\s+(?:من\s+قبل|بواسطة)\b",
        "HIGH",
        "Pasif berpelaku ('تم + مصدر + من قبل/بواسطة'): kalk langsung dari struktur asing/Indonesia.",
        "Ubah menjadi kalimat fi'liyyah aktif dengan menyebut pelakunya langsung (mis. 'أجرى الباحث...' / 'جمع الباحث...').",
    ),
    (
        r"\bبواسطة\s+(?:الباحث|الباحثة|الكاتب|المؤلف|المعلم|المعلمة|الطلاب|الخبراء|المحكمين)\b",
        "HIGH",
        "Penggunaan 'بواسطة' untuk pelaku manusia (kalk 'oleh / by').",
        "Gunakan kalimat aktif atau susun ulang dengan fi'il langsung.",
    ),
    (
        r"\bحيث\s+أن\b",
        "HIGH",
        "Kesalahan kaidah Nahwu: hamzah 'إنّ' wajib di-kasrah setelah 'حيث'.",
        "Perbaiki menjadi 'حيث إنّ' (atau cukup gunakan 'إذ').",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وفب])?(?:الغير|للغير)\s+[\u0621-\u064A]+",
        "HIGH",
        "Kesalahan idhafah: 'غير' tidak boleh dimasuki 'ال' ('الغير / للغير ...').",
        "Pindahkan 'ال' ke mudhaf ilaih (mis. 'غير المباشر'، 'غير الناطقين'، 'لغير الناطقين'، 'للناطقين بغيرها').",
    ),
    (
        r"\bنفس\s+ال[\u0621-\u064A]+",
        "HIGH",
        "Kalk posisi taukid: 'نفس الـ...' mendahului isim yang dikuatkan.",
        "Letakkan 'نفس' sesudah isim dengan dhamir (mis. 'المنهج نفسه'، 'المشكلة عينها').",
    ),
    (
        r"\bكافة\s+ال[\u0621-\u064A]+",
        "HIGH",
        "Penggunaan 'كافة' sebagai mudhaf di awal frasa (menyalahi Fusha baku).",
        "Gunakan 'جميع الـ...' di awal, atau letakkan 'كافةً' sebagai hal di akhir ('الطلاب كافةً').",
    ),
    (
        r"\b(?:البعض|الكل)\s+من\b",
        "HIGH",
        "Memasukkan 'ال' pada 'بعض' atau 'كل' ('البعض من / الكل من').",
        "Hapus 'ال': gunakan 'بعض الباحثين' atau 'كل ...'.",
    ),
    (
        r"\b(?:تواجد|يتواجد|تتواجد|متواجد|متواجدة)\b",
        "HIGH",
        "Penggunaan 'تواجد' untuk makna 'berada/hadir' (pergeseran makna non-Fusha).",
        "Gunakan 'وُجد / يوجد / وجود / حضور / حاضر'.",
    ),
    (
        r"\bيجدر\s+الإشارة\b",
        "HIGH",
        "Kesalahan mudzakkar-mu'annats ('الإشارة' mu'annats) sekaligus frasa basa-basi.",
        "Hapus seluruh frasa basa-basi ini dan langsung masuk ke poinnya.",
    ),
    (
        r"\b(?:أكد|أكدت|يؤكد|تؤكد)\s+على\b",
        "MEDIUM",
        "Fi'il 'أكد' bersifat transitif langsung tanpa huruf jar 'على'.",
        "Hapus 'على': tulis 'أكد الباحث أهمية...' / 'تؤكد النتائج أن...'.",
    ),
    (
        r"\b(?:أثر|أثرت|يؤثر|تؤثر)\s+على\b",
        "MEDIUM",
        "Fi'il 'أثّر' dalam Fusha baku berpasangan dengan 'في', bukan 'على'.",
        "Ganti 'على' menjadi 'في' ('أثّر في التحصيل الدراسي').",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وفس])?(?:قام|قامت|يقوم|تقوم|قاموا|لقيام|القيام|للقيام|قيام)\s+(?:[\u0621-\u064A]+\s+){0,2}ب[\u0621-\u064A]{3,}\b",
        "MEDIUM",
        "Kata kerja bantu kosong ('قام/القيام بـ + مصدر'): melemahkan keaslian sintaksis Arab.",
        "Ganti langsung dengan fi'il atau mashdar intinya (mis. 'للقيام باستخدام' -> 'لاستخدام'؛ 'قام بتحليل' -> 'حلّل').",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وف])?(?:بشكل|بصورة)\s+(?:أكثر\s+[\u0621-\u064A]+|[\u0621-\u064A]+(?:ي|ية|يا|ياً|ا|اً|متزامن|مباشر|ملحوظ|كبير|فعال|عميق|شامل|دقيق|واضح|عام|خاص|ملموس|مستمر|جيد|سريع|كامل|شفهي|كتابي|مكتوب|موضوعي|عملي|نظري))(?![\u0621-\u064A])",
        "MEDIUM",
        "Kalk adverbia ('بشكل/بصورة + صفة') dari pola 'secara ... / -ly'.",
        "Ganti dengan Maf'ul Muthlaq, Hal, atau preposisi asli (mis. 'مشافهةً وكتابةً'، 'انتقاءً موجَّهاً'، 'تحسّناً ملحوظاً').",
    ),
    (
        r"(?<![\u0621-\u064A])ك(?:أداة|وسيلة|طريقة|جزء|نموذج|معيار|أساس|هدف|مصدر|منهج|إطار|عامل|عنصر)\b",
        "MEDIUM",
        "Penggunaan 'كـ' (kaf tasybih) untuk peran fungsional (kalk dari 'sebagai / as a').",
        "Ganti dengan Hal, Maf'ul bihi tsani, atau 'بوصفه' (mis. 'توظيف اللغة أداةً للتواصل' bukan 'كأداة').",
    ),
    (
        r"\bالأكثر\s+(?:أهمية|خطورة|وضوحا|تأثيرا|شيوعا|انتشارا|سهولة|صعوبة|قوة|دقة|ذكاء|جمالا)\b",
        "MEDIUM",
        "Bentuk superlatif kalk ('الأكثر + مصدر') padahal isim tafdhil langsung tersedia.",
        "Gunakan pola 'أفعل' langsung (mis. 'الأهم / أهمّ'، 'الأوضح'، 'الأسهل'، 'الأصعب'، 'الأدق'، 'الأقوى').",
    ),
    (
        r"\b(?:كونه|كونها|لكونه|لكونها)\b",
        "LOW",
        "Penghubung 'كونه/كونها' (kalk 'being that') berpotensi membuat kalimat berat.",
        "Pertimbangkan 'إذ هو...'، 'لأنه...'، atau 'بوصفه...' agar alur lebih ringan.",
    ),
    (
        r"\b(?:على\s+صعيد|في\s+إطار|في\s+هذا\s+الصدد|بالنسبة\s+ل)\b",
        "LOW",
        "Frasa perangkai birokratis/terjemahan yang mudah menumpuk.",
        "Gunakan preposisi langsung ('في'، 'عن') atau 'أما ... فـ' bila tidak esensial.",
    ),
    (
        r"\b(?:ضوء\s+أخضر|غسيل\s+دماغ|تبنى\s+فكرة|يعكس\s+مشاعر)\b",
        "MEDIUM",
        "Idiom terjemahan harfiah dari bahasa Barat.",
        "Ganti dengan ungkapan Fusha autentik sesuai konteks ilmiah.",
    ),
    (
        r"\bطالما\s+أن\b",
        "MEDIUM",
        "'طالما' dalam Fusha bermakna 'sering/lama sekali', bukan 'selama/karena'.",
        "Gunakan 'ما دام / ما دامت' (selama) atau 'إذ إن' (karena).",
    ),
]

AI_CLICHE_RULES: List[Tuple[str, str, str, str]] = [
    (
        r"(?<![\u0621-\u064A])(?:[وفس])?(?:يلعب|تلعب|لعب|لعبت)\s+(?:[\u0621-\u064A]+\s+){0,5}دورا\s+(?:محوريا|حاسما|بارزا|هاما|مهما|رئيسيا|كبيرا|حيويا)\b",
        "HIGH",
        "Klise AI Arab tingkat tinggi ('يلعب دوراً محورياً/حاسماً/بارزاً').",
        "Ganti dengan fi'il konkret: 'يُسهم في'، 'يؤثّر في'، 'يضطلع بـ'، 'له أثر ظاهر في'.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وفبلك])?(?:حجر\s+الزاوية|شريان\s+الحياة|نسيج\s+متكامل|لوحة\s+فسيفسائية|شهادة\s+حية)\b",
        "HIGH",
        "Metafora usang khas teks AI terjemahan ('حجر الزاوية / نسيج متكامل / ...').",
        "Ganti dengan deskripsi akademis konkret tentang fungsi atau kedudukannya.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وف])?(?:في\s+عالمنا\s+المعاصر|في\s+عالم\s+اليوم|في\s+عصرنا\s+الحالي|في\s+ظل\s+التطورات\s+المتلاحقة|تطورا\s+متسارعا)\b",
        "HIGH",
        "Pembuka klise AI ('في عالمنا المعاصر / في عالم اليوم / التطورات المتلاحقة').",
        "Hapus kalimat pemanasan ini dan langsung masuk ke fenomena/masalah riset secara spesifik.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وف])?بمثابة\b",
        "HIGH",
        "Pleonasme dan klise AI ('بمثابة' / 'يُعدّ ... بمثابة').",
        "Hapus 'بمثابة' dan gunakan kalimat ismiyyah langsung atau 'بوصفه'.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وف])?(?:يكتسي|تكتسي)\s+أهمية\s+(?:بالغة|كبيرة|قصوى)\b",
        "HIGH",
        "Klise hiperbolis khas AI ('يكتسي أهمية بالغة').",
        "Nyatakan alasan konkret mengapa hal tersebut penting, mis. 'تبرز أهمية ... في...'.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وف])?(?:لا\s+يخفى\s+على\s+أحد|مما\s+لا\s+شك\s+فيه|لا\s+شك\s+أن|من\s+المهم\s+أن\s+نلاحظ)\b",
        "HIGH",
        "Klaim retoris kosong / basa-basi terjemahan mesin.",
        "Hapus dan langsung sajikan bukti, rujukan, atau fakta empirisnya.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وفبل])?(?:الغوص\s+في|التعمق\s+في\s+استكشاف)\b",
        "HIGH",
        "Kalk dari kata AI Inggris 'delve into' ('الغوص في').",
        "Gunakan 'بحثَ'، 'درسَ'، 'استقصى'، 'حلّل تحليلاً معمّقاً'.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وفس])?(?:يسلط|تسلط|سلط|سلطت)\s+(?:[\u0621-\u064A]+\s+){0,4}الضوء\s+على\b",
        "HIGH",
        "Klise AI dari 'shed light on' ('تسلّط الضوء على').",
        "Gunakan 'تتناول الدراسة'، 'يكشف البحث عن'، 'يُبرز'، 'يُعنى بـ'.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وف])?(?:في\s+نهاية\s+المطاف|يمهد\s+الطريق|تمهد\s+الطريق|يفتح\s+آفاقا\s+جديدة|تفتح\s+آفاقا\s+جديدة)\b",
        "HIGH",
        "Klise jurnalistik/AI ('في نهاية المطاف / يمهد الطريق / يفتح آفاقاً جديدة').",
        "Gunakan 'يُفضي إلى'، 'يُهيّئ لـ'، 'في المحصّلة'، atau pernyataan hasil yang lugas.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:وفي\s+الختام|في\s+الختام|وختاما\s+يمكن\s+القول|خلاصة\s+القول|إجمالا\s+يمكننا)\b",
        "HIGH",
        "Penutup paragraf formulaik khas AI ('وفي الختام / خلاصة القول').",
        "Akhiri dengan sintesis temuan langsung atau implikasi ilmiah tanpa aba-aba klise.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:ليس|لا\s+[\u0621-\u064A]+)\s+فقط\b.{1,90}\bبل\s+أيضا\b",
        "HIGH",
        "Kalk sintaksis 'not only ... but also' ('ليس/لا ... فقط ... بل أيضاً').",
        "Susun ulang secara Arab autentik: 'لا يتأثر ... فحسب، بل...' atau 'لا يقف عند ... بل يتعدّاه إلى...'.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:[وف])?(?:من\s+الجدير\s+بالذكر|تجدر\s+الإشارة\s+إلى|من\s+المثير\s+للاهتمام|ركيزة\s+أساسية|في\s+خضم|يمثل\s+تجسيدا|تمثل\s+تجسيدا)\b",
        "MEDIUM",
        "Frasa penyangga/klise AI yang sering menumpuk.",
        "Hapus frasa penyangga atau ganti dengan pernyataan substantif langsung.",
    ),
]

IMLA_RULES: List[Tuple[str, str, str, str]] = [
    (
        r"(?<![\u0621-\u064A])(?:ال)?(?:اكاديمي[\u0621-\u064A]*|احصائي[\u0621-\u064A]*|اسلوب[\u0621-\u064A]*|اهداف|اهمية|ايضا|انشاء|انتاج|اجراءات?|اداء|اداة|ادوات|اطار|اساس(?:ي[\u0621-\u064A]*)?|اكثر|اقل|اخرى|ايجابي[\u0621-\u064A]*|اشكالية|اثبات|اظهار|اشارة|افادة)(?![\u0621-\u064A])",
        "HIGH",
        "Hamzah qath' (أ/إ) hilang pada kata akademik baku.",
        "Bubuhkan hamzah qath' dengan tepat (mis. 'أكاديمي'، 'إحصائي'، 'أسلوب'، 'أهداف'، 'أهمية'، 'أيضاً'، 'إجراءات'، 'إطار').",
    ),
    (
        r"(?<![\u0621-\u064A])(?:ال)?(?:إختبار[\u0621-\u064A]*|إستخدام[\u0621-\u064A]*|إستماع|إعتبار[\u0621-\u064A]*|إعتماد[\u0621-\u064A]*|إتجاه[\u0621-\u064A]*|إكتساب|إستبانة|إستبيان|إستنتاج[\u0621-\u064A]*|إستيعاب|إستقراء|إسم|إثنان|إثنتان|إبن|إبنة)(?![\u0621-\u064A])",
        "HIGH",
        "Kesalahan hamzah: kata ini menggunakan hamzah washl (ا tanpa kepala hamzah).",
        "Hapus kepala hamzah (mis. 'اختبار'، 'استخدام'، 'استماع'، 'اعتماد'، 'اتجاه'، 'اكتساب'، 'استبانة'، 'اسم').",
    ),
    (
        r"(?<![\u0621-\u064A])إنشاء\s+الله(?![\u0621-\u064A])",
        "HIGH",
        "Kesalahan imla' fatal: 'إنشاء الله' (bermakna 'menciptakan').",
        "Tulis terpisah: 'إن شاء الله'.",
    ),
    (
        r"(?<![\u0621-\u064A])(?:لاكن|هاذا|هاذه|ذالك|المعاير)(?![\u0621-\u064A])",
        "HIGH",
        "Kesalahan imla' / jam' taksir baku (mis. 'المعاير' -> 'المعايير'، 'لاكن' -> 'لكن').",
        "Perbaiki menjadi bentuk bakunya ('لكن'، 'هذا'، 'هذه'، 'ذلك'، 'المعايير').",
    ),
    (
        r"(?<![\u0621-\u064A])إلي(?![\u0621-\u064A])",
        "HIGH",
        "Salah tulis 'إلي' memakai ya' bertitik.",
        "Perbaiki menjadi 'إلى' (alif maqshurah tanpa titik).",
    ),
    (
        r"(?<![\u0621-\u064A])علي\s+(?:ال[\u0621-\u064A]+|أن|أنها|أنه|هذا|هذه|ذلك|تلك|أساس|مستوى|ضوء|وفق|سبيل|الرغم|عينة|يد|وجه|مدى|نحو)(?![\u0621-\u064A])",
        "HIGH",
        "Huruf jar 'على' ditulis keliru dengan ya' bertitik ('علي').",
        "Perbaiki menjadi 'على' (alif maqshurah tanpa titik).",
    ),
    (
        r"(?<![\u0621-\u064A])(?:ال)?(?:دراسه|لغه|عربيه|مهاره|طريقه|نتيجه|مشكله|مدرسه|جامعه|منهجيه|تربويه|علميه|فاعليه|اهميه|علاقه|مقارنه|ملاحظه|مقابله|استبانه|عينه|نظريه|عمليه|رساله|اطروحه)(?![\u0621-\u064A])",
        "HIGH",
        "Kesalahan ta' marbuthah (ة) ditulis sebagai ha' (ه).",
        "Ganti 'ه' akhir menjadi 'ة' bertitik dua (mis. 'دراسة'، 'لغة'، 'مهارة'، 'عربية'، 'نتيجة').",
    ),
    (
        r"(?<![\u0621-\u064A])(?:ثلاثة|أربعة|خمسة|ستة|سبعة|ثمانية|تسعة|عشرة)\s+(?:طالبا|معلما|كتابا|بحثا|سؤالا|هدفا|فصلا|عنصرا)(?![\u0621-\u064A])",
        "HIGH",
        "Kesalahan kaidah 'adad-ma'dud (3-10): ma'dud wajib jamak majrur, bukan mufrad manshub.",
        "Ubah ma'dud ke bentuk jamak majrur (mis. 'خمسة طلابٍ'، 'ثلاثة أهدافٍ'، 'أربعة فصولٍ').",
    ),
    (
        r"[\u0621-\u064A،؛:.]\s+و\s+[\u0621-\u064A]",
        "MEDIUM",
        "Huruf waw athaf ('و') terpisah spasi dari kata sesudahnya.",
        "Tempelkan 'و' langsung ke kata berikutnya tanpa spasi (mis. 'البحث والتطوير').",
    ),
]


def check_balanced_brackets(text: str) -> List[Issue]:
    openers = {"(": ")", "[": "]", "{": "}", "«": "»", "﴿": "﴾"}
    closers = {v: k for k, v in openers.items()}
    stack: List[Tuple[str, int]] = []
    issues: List[Issue] = []
    in_code = False
    for line_no, raw in enumerate(text.splitlines(), start=1):
        if raw.strip().startswith("```"):
            in_code = not in_code
            continue
        if in_code:
            continue
        cleaned = URL_RE.sub("", CODE_SPAN_RE.sub("", raw))
        for ch in cleaned:
            if ch in openers:
                stack.append((ch, line_no))
            elif ch in closers:
                if not stack:
                    issues.append(
                        Issue("punctuation", "HIGH", line_no, ch, f"Kurung tutup '{ch}' tidak memiliki pasangan pembuka.", "Periksa dan seimbangkan pasangan tanda kurung.")
                    )
                else:
                    op, op_line = stack.pop()
                    if openers[op] != ch:
                        issues.append(
                            Issue("punctuation", "HIGH", line_no, f"{op}...{ch}", f"Kurung '{ch}' tidak cocok dengan pembuka '{op}' (baris {op_line}).", "Samakan pasangan tanda kurung.")
                        )
    for op, op_line in stack[:5]:
        issues.append(
            Issue("punctuation", "HIGH", op_line, op, f"Kurung pembuka '{op}' tidak pernah ditutup.", f"Tutup dengan '{openers[op]}'.")
        )
    return issues


def extract_significant_numbers(text: str) -> List[str]:
    """Extract statistically/academically meaningful numbers (>=2 digits or decimals), ignoring footnote markers & list indices."""
    # Remove markdown links, footnote tags [^1], and heading outline numbers like 2.1.1.1
    cleaned = MARKDOWN_LINK_RE.sub(r"\1", URL_RE.sub("", text))
    cleaned = re.sub(r"\[\^\d+\]", "", cleaned)
    cleaned = re.sub(r"^#{1,6}\s+[\d.]+", "", cleaned, flags=re.MULTILINE)
    cleaned = re.sub(r"^\s*[\d٠-٩]+[.)]\s+", "", cleaned, flags=re.MULTILINE)
    cleaned = normalize_digits_ascii(cleaned)
    nums: List[str] = []
    for m in re.finditer(r"(?<![A-Za-z0-9.])\d+(?:\.\d+)?(?![A-Za-z0-9.])", cleaned):
        val = m.group(0)
        # Keep decimals (0.05, 84.5) and multi-digit numbers (36, 192, 2023); skip single digits 0-9 often spelled out as words/ordinals
        if "." in val or len(val) >= 2:
            nums.append(val)
    return nums


def structure_counts(text: str) -> dict:
    lines = text.splitlines()
    headings = sum(1 for l in lines if re.match(r"^#{1,6}\s+\S", l.strip()))
    # Count contiguous markdown tables
    tables = 0
    in_tbl = False
    for l in lines:
        is_t = l.strip().startswith("|")
        if is_t and not in_tbl:
            tables += 1
            in_tbl = True
        elif not is_t:
            in_tbl = False
    footnotes_refs = len(set(re.findall(r"\[\^([^\]]+)\](?!:)", text)))
    footnotes_defs = len(set(re.findall(r"^\[\^([^\]]+)\]:", text, flags=re.MULTILINE)))
    words = len(re.findall(r"[\w\u0621-\u064A]+", text))
    return {
        "headings": headings,
        "tables": tables,
        "footnote_refs": footnotes_refs,
        "footnote_defs": footnotes_defs,
        "words": words,
    }


def run_bilingual_checks(source_text: str, target_text: str) -> Tuple[List[Issue], dict]:
    issues: List[Issue] = []
    src_s = structure_counts(source_text)
    tgt_s = structure_counts(target_text)

    # 1. Length ratio (ID -> AR typically 0.72 - 1.45 because Arabic agglutinates prepositions/pronouns)
    ratio = round(tgt_s["words"] / max(1, src_s["words"]), 2)
    if tgt_s["words"] == 0:
        issues.append(Issue("bilingual", "HIGH", 1, "ratio=0.0", "Teks target kosong.", "Pastikan terjemahan lengkap."))
    elif ratio < 0.58:
        issues.append(
            Issue(
                "bilingual",
                "HIGH",
                1,
                f"ratio={ratio} ({tgt_s['words']}/{src_s['words']} kata)",
                f"Rasio panjang target/sumber terlalu rendah ({ratio}): kemungkinan ada kalimat atau paragraf yang terpotong/terlewat.",
                "Bandingkan paragraf demi paragraf terhadap naskah Indonesia untuk memastikan tidak ada bagian hilang.",
            )
        )
    elif ratio > 1.75:
        issues.append(
            Issue(
                "bilingual",
                "MEDIUM",
                1,
                f"ratio={ratio} ({tgt_s['words']}/{src_s['words']} kata)",
                f"Rasio panjang target/sumber terlalu tinggi ({ratio}): kemungkinan ada pengulangan atau penambahan penjelasan di luar sumber.",
                "Periksa dan pangkas kalimat tambahan yang tidak terdapat pada naskah sumber.",
            )
        )

    # 2. Structure matching (headings, tables, footnotes)
    if src_s["headings"] != tgt_s["headings"]:
        issues.append(
            Issue(
                "bilingual",
                "HIGH",
                1,
                f"heading {src_s['headings']} -> {tgt_s['headings']}",
                f"Jumlah heading tidak cocok antara sumber ({src_s['headings']}) dan target ({tgt_s['headings']}).",
                "Pastikan semua bab/subbab sumber dipertahankan secara 1:1.",
            )
        )
    if src_s["tables"] != tgt_s["tables"]:
        issues.append(
            Issue(
                "bilingual",
                "HIGH",
                1,
                f"tabel {src_s['tables']} -> {tgt_s['tables']}",
                f"Jumlah tabel tidak cocok antara sumber ({src_s['tables']}) dan target ({tgt_s['tables']}).",
                "Pastikan seluruh tabel pada naskah sumber ikut diterjemahkan utuh.",
            )
        )
    if src_s["footnote_refs"] != tgt_s["footnote_refs"]:
        issues.append(
            Issue(
                "bilingual",
                "HIGH",
                1,
                f"footnote {src_s['footnote_refs']} -> {tgt_s['footnote_refs']}",
                f"Jumlah catatan kaki tidak cocok antara sumber ({src_s['footnote_refs']}) dan target ({tgt_s['footnote_refs']}).",
                "Periksa penanda catatan kaki [^N] agar tidak ada rujukan yang terhapus.",
            )
        )

    # 3. Numeric fidelity (significant multi-digit & decimal numbers)
    src_nums = collections.Counter(extract_significant_numbers(source_text))
    tgt_nums = collections.Counter(extract_significant_numbers(target_text))
    missing_nums = list((src_nums - tgt_nums).elements())
    extra_nums = list((tgt_nums - src_nums).elements())
    if missing_nums:
        issues.append(
            Issue(
                "bilingual",
                "HIGH",
                1,
                ", ".join(missing_nums[:8]),
                f"Angka dari sumber hilang atau berubah di terjemahan: {', '.join(missing_nums[:8])}.",
                "Verifikasi setiap angka statistik, tahun, persentase, dan nomor halaman terhadap naskah Indonesia.",
            )
        )
    if extra_nums:
        issues.append(
            Issue(
                "bilingual",
                "MEDIUM",
                1,
                ", ".join(extra_nums[:8]),
                f"Ditemukan angka tambahan di terjemahan yang tidak ada di sumber: {', '.join(extra_nums[:8])}.",
                "Pastikan tidak ada angka yang terfabrikasi atau keliru ketik.",
            )
        )

    # 4. Untranslated Indonesian/Latin lines remaining in Arabic target
    in_code = False
    for idx, raw_line in enumerate(target_text.splitlines(), start=1):
        s = raw_line.strip()
        if s.startswith("```"):
            in_code = not in_code
            continue
        if in_code or not s or s.startswith(("|", "---", "![")) or "](http" in s:
            continue
        clean = URL_RE.sub("", CODE_SPAN_RE.sub("", s))
        latin_cnt = len(re.findall(r"[A-Za-z]", clean))
        arabic_cnt = len(ARABIC_CHAR_RE.findall(clean))
        if latin_cnt >= 25 and arabic_cnt < 5:
            issues.append(
                Issue(
                    "bilingual",
                    "HIGH",
                    idx,
                    s[:70],
                    "Baris terdeteksi masih berbahasa Latin/Indonesia (belum diterjemahkan).",
                    "Terjemahkan baris ini ke Bahasa Arab Fusha.",
                )
            )

    meta = {
        "source_words": src_s["words"],
        "target_words": tgt_s["words"],
        "length_ratio": ratio,
        "headings_match": src_s["headings"] == tgt_s["headings"],
        "tables_match": src_s["tables"] == tgt_s["tables"],
        "footnotes_match": src_s["footnote_refs"] == tgt_s["footnote_refs"],
        "missing_numbers": missing_nums,
        "extra_numbers": extra_nums,
    }
    return issues, meta


def audit_text(
    text: str,
    mode: str = "akademik",
    expected_numerals: str = "auto",
    source_text: Optional[str] = None,
) -> dict:
    issues: List[Issue] = []
    lines = text.splitlines()

    copula_hits = 0
    addon_connector_hits = 0
    min_khilal_hits = 0
    tamma_passive_hits = 0
    emdash_hits = 0
    tatweel_lines: List[int] = []
    pres_form_lines: List[int] = []

    western_digit_lines: List[Tuple[int, str]] = []
    eastern_digit_lines: List[Tuple[int, str]] = []

    arabic_words_total = 0
    diacritized_words_total = 0
    prose_paragraphs: List[Tuple[int, str]] = []
    current_para_lines: List[str] = []
    current_para_start = 1

    in_code_block = False

    for idx, raw_line in enumerate(lines, start=1):
        stripped = raw_line.strip()
        if stripped.startswith("```"):
            in_code_block = not in_code_block
            continue
        if in_code_block:
            continue

        # Unicode hygiene checks
        if "\u0640" in raw_line and not stripped.startswith("|"):
            tatweel_lines.append(idx)
        if PRESENTATION_FORM_RE.search(raw_line):
            pres_form_lines.append(idx)

        # Heading terminal punctuation check
        hm = re.match(r"^(#{1,6})\s+(.+)$", stripped)
        if hm and ARABIC_CHAR_RE.search(hm.group(2)):
            htitle = hm.group(2).strip()
            if htitle.endswith((".", "،", ";", "؛")):
                issues.append(
                    Issue(
                        "hygiene",
                        "LOW",
                        idx,
                        htitle[-15:],
                        "Judul/subjudul Arab diakhiri tanda baca titik/koma.",
                        "Hapus tanda titik/koma di akhir judul bab atau subbab.",
                    )
                )

        line_clean = URL_RE.sub("", MARKDOWN_LINK_RE.sub(r"\1", CODE_SPAN_RE.sub("", raw_line)))
        has_arabic = bool(ARABIC_CHAR_RE.search(line_clean))
        if not has_arabic:
            if current_para_lines:
                prose_paragraphs.append((current_para_start, " ".join(current_para_lines)))
                current_para_lines = []
            continue

        norm = strip_tashkil(line_clean)
        words_in_line = ARABIC_WORD_RE.findall(norm)
        arabic_words_total += len(words_in_line)

        # Count diacritized words outside Quranic quotes ﴿...﴾ for over-vocalization check
        no_quran = re.sub(r"﴿[^﴾]*﴾", "", line_clean)
        for tok in no_quran.split():
            if ARABIC_CHAR_RE.search(tok) and DIACRITIC_MARK_RE.search(tok):
                diacritized_words_total += 1

        if (
            not stripped.startswith("#")
            and not stripped.startswith("|")
            and not stripped.startswith(">")
            and not stripped.startswith("[^")
            and not stripped.startswith("**الكلمات المفتاحية")
            and not stripped.startswith("الكلمات المفتاحية")
            and not re.match(r"^[-*•]\s+", stripped)
            and not re.match(r"^\d+[.)]\s+", stripped)
        ):
            if not current_para_lines:
                current_para_start = idx
            current_para_lines.append(stripped)
        else:
            if current_para_lines:
                prose_paragraphs.append((current_para_start, " ".join(current_para_lines)))
                current_para_lines = []

        # 1. 'Aranjiyyah rules
        for pattern, sev, msg, sug in ARANJIYYAH_RULES:
            for m in re.finditer(pattern, norm):
                issues.append(Issue("aranjiyyah", sev, idx, m.group(0), msg, sug))

        # 2. AI Cliché rules
        for pattern, sev, msg, sug in AI_CLICHE_RULES:
            for m in re.finditer(pattern, norm):
                issues.append(Issue("ai_cliche", sev, idx, m.group(0), msg, sug))

        # Density counters
        copula_hits += len(re.findall(r"\b(?:يعد|تعد|يعتبر|تعتبر|يمثل|تمثل|يشكل|تشكل)\b", norm))
        addon_connector_hits += len(
            re.findall(r"\b(?:علاوة\s+على\s+ذلك|فضلا\s+عن\s+ذلك|بالإضافة\s+إلى\s+ذلك|إضافة\s+إلى\s+ذلك)\b", norm)
        )
        min_khilal_hits += len(re.findall(r"\bمن\s+خلال\b", norm))
        tamma_passive_hits += len(
            re.findall(r"(?<![\u0621-\u064A])(?:[وف])?(?:تم|تمت|يتم|تتم)\s+[\u0621-\u064A]{3,}\b", norm)
        )
        emdash_hits += line_clean.count("—")

        # 3. Imla' & academic grammar rules
        for pattern, sev, msg, sug in IMLA_RULES:
            for m in re.finditer(pattern, norm):
                issues.append(Issue("imla", sev, idx, m.group(0), msg, sug))

        # 4. Arabic punctuation checks
        if not stripped.startswith("|"):
            no_latin_parens = re.sub(r"\([^)\u0600-\u06FF]*[A-Za-z][^)\u0600-\u06FF]*\)", "(LATIN)", line_clean)
            for m in re.finditer(r"[\u0600-\u06FF]\s*[,;?]", no_latin_parens):
                bad_p = m.group(0)[-1]
                ar_map = {",": "،", ";": "؛", "?": "؟"}
                issues.append(
                    Issue(
                        "punctuation",
                        "MEDIUM",
                        idx,
                        m.group(0),
                        f"Tanda baca Latin '{bad_p}' dipakai di dalam teks Arab.",
                        f"Ganti dengan tanda baca Arab resmi '{ar_map[bad_p]}'.",
                    )
                )
            for m in re.finditer(r"[\u0600-\u06FF]\s+[،؛؟](?!\S)", line_clean):
                issues.append(
                    Issue(
                        "punctuation",
                        "LOW",
                        idx,
                        m.group(0),
                        "Ada spasi sebelum tanda baca Arab.",
                        "Tempelkan tanda baca ke kata sebelumnya, lalu beri 1 spasi sesudahnya.",
                    )
                )

        # 5. Numeral system detection
        num_probe = re.sub(r"\[\^\d+\]", "", line_clean)
        num_probe = re.sub(r"^\s*\d+[.)]\s+", "", num_probe)
        num_probe = re.sub(r"\([A-Za-z][^)\u0600-\u06FF]*\)", "", num_probe)
        for m in re.finditer(r"\b[0-9]+(?:[.,][0-9]+)?\b", num_probe):
            western_digit_lines.append((idx, m.group(0)))
        for m in re.finditer(r"[\u0660-\u0669]+(?:[.,٫][\u0660-\u0669]+)?", num_probe):
            eastern_digit_lines.append((idx, m.group(0)))

    if current_para_lines:
        prose_paragraphs.append((current_para_start, " ".join(current_para_lines)))

    # Balanced brackets check
    issues.extend(check_balanced_brackets(text))

    # Duplicate paragraphs check
    seen_paras: dict = {}
    for p_line, p_text in prose_paragraphs:
        if len(p_text) < 60:
            continue
        key = re.sub(r"\s+", " ", p_text.strip())
        if key in seen_paras:
            issues.append(
                Issue(
                    "hygiene",
                    "HIGH",
                    p_line,
                    p_text[:55] + "...",
                    f"Paragraf terduplikasi (identik dengan paragraf pada baris {seen_paras[key]}).",
                    "Hapus paragraf yang berulang.",
                )
            )
        else:
            seen_paras[key] = p_line

    # Unicode hygiene findings
    if tatweel_lines:
        issues.append(
            Issue(
                "hygiene",
                "LOW",
                tatweel_lines[0],
                f"tatweel 'ـ' ({len(tatweel_lines)} baris)",
                "Ditemukan karakter tatweel/kasyidah ('ـ') di dalam prosa.",
                "Hapus karakter tatweel agar tampilan Word/PDF & pencarian kata tetap bersih.",
            )
        )
    if pres_form_lines:
        issues.append(
            Issue(
                "hygiene",
                "HIGH",
                pres_form_lines[0],
                f"Presentation Forms ({len(pres_form_lines)} baris)",
                "Ditemukan karakter Arabic Presentation Forms (U+FB50-U+FEFF, biasanya sisa salin-tempel PDF).",
                "Normalisasi teks ke Unicode NFKC standar agar tidak pecah di Word/browser.",
            )
        )

    # Over-vocalization warning (in akademik/abstrak mode; turats may legitimately carry more harakat)
    diacritic_ratio = diacritized_words_total / max(1, arabic_words_total)
    if mode in ("akademik", "abstrak") and arabic_words_total >= 80 and diacritic_ratio > 0.25:
        issues.append(
            Issue(
                "hygiene",
                "LOW",
                1,
                f"harakat {diacritic_ratio * 100:.0f}% kata",
                f"Kepadatan harakat/syaddah cukup tinggi ({diacritic_ratio * 100:.0f}% kata) untuk prosa akademik modern.",
                "Kurangi harakat pada kata umum yang jelas dibaca (mis. 'المتعلم'، 'المعلم'); sisakan pada mabni lil-majhul & tanwin.",
            )
        )

    # Post-scan density checks
    pages_est = max(1.0, arabic_words_total / 300.0)
    if copula_hits > max(2, math.ceil(pages_est * 2.5)):
        issues.append(
            Issue(
                "ai_cliche",
                "MEDIUM",
                1,
                f"يعد/يعتبر/يمثل/يشكل ({copula_hits}x)",
                f"Obral kata kopula ({copula_hits}x dalam {arabic_words_total} kata): ciri khas tulisan AI Arab.",
                "Kurangi hingga <= 2x per 300 kata; gunakan jumlah ismiyyah langsung atau fi'il yang spesifik.",
            )
        )
    if addon_connector_hits > max(1, math.floor(arabic_words_total / 800)):
        issues.append(
            Issue(
                "ai_cliche",
                "MEDIUM",
                1,
                f"علاوة/فضلاً/بالإضافة إلى ذلك ({addon_connector_hits}x)",
                f"Penghubung aditif mekanis muncul {addon_connector_hits}x dalam {arabic_words_total} kata.",
                "Batasi maksimal 1x per 800 kata; gunakan kohesi semantik, 'فـ', 'و', atau 'كما'.",
            )
        )
    if min_khilal_hits > max(2, math.ceil(pages_est * 2)):
        issues.append(
            Issue(
                "aranjiyyah",
                "MEDIUM",
                1,
                f"من خلال ({min_khilal_hits}x)",
                f"Penggunaan 'من خلال' berlebihan ({min_khilal_hits}x dalam {arabic_words_total} kata).",
                "Ganti sebagian dengan huruf jar 'بـ'، 'عبر'، atau ubah menjadi fi'il transitif langsung.",
            )
        )
    if tamma_passive_hits > max(1, math.ceil(pages_est * 1.5)):
        issues.append(
            Issue(
                "aranjiyyah",
                "MEDIUM",
                1,
                f"تم/يتم + مصدر ({tamma_passive_hits}x)",
                f"Obral pasif buatan 'تم/يتم + مصدر' ({tamma_passive_hits}x dalam {arabic_words_total} kata).",
                "Ganti dengan fi'il aktif atau pasif morfologis asli (mabni lil-majhul, mis. 'يُوجَّه'، 'تُصاغ'، 'تتواءم').",
            )
        )
    if emdash_hits > max(2, math.ceil(arabic_words_total / 400)):
        issues.append(
            Issue(
                "punctuation",
                "LOW",
                1,
                f"Em-dash '—' ({emdash_hits}x)",
                f"Penggunaan em-dash ({emdash_hits}x) berlebihan (sidik jari tipikal AI).",
                "Ganti sebagian dengan koma Arab '،' atau tanda pisah pendek '- ... -'.",
            )
        )

    # Numeral consistency checks
    if expected_numerals == "western" and eastern_digit_lines:
        first_line, sample = eastern_digit_lines[0]
        issues.append(
            Issue(
                "numerals",
                "MEDIUM",
                first_line,
                sample,
                f"Ditemukan {len(eastern_digit_lines)} angka Arab-Timur (٠-٩) padahal mode yang diminta adalah Barat (0-9).",
                "Seragamkan seluruh angka menjadi 0-9.",
            )
        )
    elif expected_numerals == "eastern" and western_digit_lines:
        first_line, sample = western_digit_lines[0]
        issues.append(
            Issue(
                "numerals",
                "MEDIUM",
                first_line,
                sample,
                f"Ditemukan {len(western_digit_lines)} angka Barat (0-9) padahal mode yang diminta adalah Arab-Timur (٠-٩).",
                "Seragamkan seluruh angka menjadi ٠-٩.",
            )
        )
    elif expected_numerals == "auto" and western_digit_lines and eastern_digit_lines:
        issues.append(
            Issue(
                "numerals",
                "HIGH",
                min(western_digit_lines[0][0], eastern_digit_lines[0][0]),
                f"{western_digit_lines[0][1]} vs {eastern_digit_lines[0][1]}",
                f"Sistem angka bercampur: {len(western_digit_lines)} angka Barat (0-9) dan {len(eastern_digit_lines)} angka Timur (٠-٩).",
                "Pilih SATU sistem angka saja dan terapkan konsisten di seluruh dokumen.",
            )
        )

    # 6. Rhythm, Burstiness, & Paragraph Opener Repetition
    sentences: List[str] = []
    para_openers: List[Tuple[int, str]] = []
    for p_line, p_text in prose_paragraphs:
        norm_p = strip_tashkil(p_text)
        p_words = ARABIC_WORD_RE.findall(norm_p)
        if len(p_words) >= 2:
            para_openers.append((p_line, f"{p_words[0]} {p_words[1]}"))
        for s in re.split(r"[.؟!]+(?:\s+|$)", norm_p):
            s_words = ARABIC_WORD_RE.findall(s)
            if len(s_words) >= 4:
                sentences.append(" ".join(s_words))

    sent_lengths = [len(s.split()) for s in sentences]
    mean_len = sum(sent_lengths) / len(sent_lengths) if sent_lengths else 0.0
    std_len = (
        math.sqrt(sum((x - mean_len) ** 2 for x in sent_lengths) / len(sent_lengths))
        if len(sent_lengths) >= 2
        else 0.0
    )

    if len(sent_lengths) >= 6 and std_len < 4.0:
        issues.append(
            Issue(
                "rhythm",
                "MEDIUM",
                1,
                f"std={std_len:.1f}, mean={mean_len:.1f} kata",
                "Ritme panjang kalimat terlalu seragam (low burstiness) — cenderung terasa seperti pola AI.",
                "Variasikan kalimat analitis ringkas (8-13 kata) dengan kalimat periodik majemuk (22-32 kata).",
            )
        )

    for i in range(1, len(para_openers)):
        if para_openers[i][1] == para_openers[i - 1][1]:
            issues.append(
                Issue(
                    "rhythm",
                    "LOW",
                    para_openers[i][0],
                    para_openers[i][1],
                    f"Dua paragraf berturut-turut dibuka dengan frasa identik ('{para_openers[i][1]}').",
                    "Variasikan pembuka paragraf dengan kata kerja aktif atau sudut pandang gagasan yang berbeda.",
                )
            )

    if mode == "abstrak" and arabic_words_total > 320:
        issues.append(
            Issue(
                "rhythm",
                "MEDIUM",
                1,
                f"{arabic_words_total} kata",
                f"Mode 'abstrak' terlalu panjang ({arabic_words_total} kata; idealnya 150-300 kata).",
                "Padatkan kalimat latar belakang dan fokus langsung pada tujuan, metode, temuan kunci, dan simpulan.",
            )
        )

    # Bilingual QA Gate (if --source supplied)
    bilingual_meta = None
    if source_text is not None:
        bi_issues, bilingual_meta = run_bilingual_checks(source_text, text)
        issues.extend(bi_issues)

    penalties_by_cat = {
        "aranjiyyah": 0,
        "ai_cliche": 0,
        "imla": 0,
        "punctuation": 0,
        "numerals": 0,
        "rhythm": 0,
        "hygiene": 0,
        "bilingual": 0,
    }
    caps = {
        "aranjiyyah": 30,
        "ai_cliche": 30,
        "imla": 25,
        "punctuation": 10,
        "numerals": 10,
        "rhythm": 15,
        "hygiene": 15,
        "bilingual": 35,
    }
    weight = {"HIGH": 8, "MEDIUM": 3, "LOW": 1}
    for iss in issues:
        penalties_by_cat[iss.category] = min(
            caps[iss.category], penalties_by_cat[iss.category] + weight[iss.severity]
        )

    score = max(0, 100 - sum(penalties_by_cat.values()))
    high_count = sum(1 for i in issues if i.severity == "HIGH")
    med_count = sum(1 for i in issues if i.severity == "MEDIUM")
    low_count = sum(1 for i in issues if i.severity == "LOW")

    verdict = "EXCELLENT" if (score >= 90 and high_count == 0) else (
        "GOOD" if (score >= 85 and high_count == 0) else (
            "NEEDS_REVISION" if score >= 65 else "POOR"
        )
    )

    result = {
        "mode": mode,
        "score": score,
        "verdict": verdict,
        "stats": {
            "arabic_words": arabic_words_total,
            "paragraphs": len(prose_paragraphs),
            "sentences": len(sent_lengths),
            "mean_sentence_words": round(mean_len, 1),
            "sentence_burstiness_std": round(std_len, 1),
            "diacritized_word_pct": round(diacritic_ratio * 100, 1),
            "western_numerals": len(western_digit_lines),
            "eastern_numerals": len(eastern_digit_lines),
        },
        "summary": {
            "HIGH": high_count,
            "MEDIUM": med_count,
            "LOW": low_count,
            "total": len(issues),
        },
        "penalties": penalties_by_cat,
        "issues": [asdict(i) for i in issues],
    }
    if bilingual_meta is not None:
        result["bilingual"] = bilingual_meta
    return result


def print_report(report: dict, source_label: str) -> None:
    s = report["stats"]
    sm = report["summary"]
    print("=" * 72)
    print(f"AUDIT ARAB AKADEMIK v2.0 (kitabah-tarjamah) — {source_label}")
    print("=" * 72)
    print(f"Mode      : {report['mode']}")
    print(f"Skor      : {report['score']}/100  [{report['verdict']}]")
    print(
        f"Statistik : {s['arabic_words']} kata Arab | {s['paragraphs']} paragraf | "
        f"{s['sentences']} kalimat (rerata {s['mean_sentence_words']} kata, std {s['sentence_burstiness_std']}) | "
        f"harakat {s['diacritized_word_pct']}%"
    )
    print(f"Angka     : Barat={s['western_numerals']} | Timur={s['eastern_numerals']}")
    if "bilingual" in report:
        b = report["bilingual"]
        print(
            f"Bilingual : rasio={b['length_ratio']} ({b['target_words']}/{b['source_words']} kata) | "
            f"heading={'OK' if b['headings_match'] else 'BEDA'} | "
            f"tabel={'OK' if b['tables_match'] else 'BEDA'} | "
            f"footnote={'OK' if b['footnotes_match'] else 'BEDA'}"
        )
    print(
        f"Temuan    : HIGH={sm['HIGH']} | MEDIUM={sm['MEDIUM']} | LOW={sm['LOW']} (Total: {sm['total']})"
    )
    print("-" * 72)
    if not report["issues"]:
        print("BERSIH! Lulus seluruh audit bahasa, imla', higienitas Unicode, dan (jika aktif) Bilingual QA Gate.")
    else:
        for idx, iss in enumerate(report["issues"], start=1):
            print(
                f"{idx:2d}. [{iss['severity']}] ({iss['category']}) Baris {iss['line']}: «{iss['match']}»"
            )
            print(f"    Masalah : {iss['message']}")
            print(f"    Saran   : {iss['suggestion']}")
    print("=" * 72)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Audit kualitas Bahasa Arab Fusha akademik + Bilingual QA Gate (sumber vs target)."
    )
    parser.add_argument("file", help="Path file teks Arab target (.md, .txt, atau .docx)")
    parser.add_argument(
        "--source",
        default="",
        help="Path file sumber Indonesia (.md, .txt, atau .docx) untuk mengaktifkan Bilingual QA Gate",
    )
    parser.add_argument(
        "--mode",
        choices=["akademik", "turats", "abstrak", "edit"],
        default="akademik",
        help="Mode penulisan akademik (default: akademik)",
    )
    parser.add_argument(
        "--numerals",
        choices=["auto", "western", "eastern"],
        default="auto",
        help="Kebijakan sistem angka (default: auto = larang campur aduk)",
    )
    parser.add_argument("--json", action="store_true", help="Keluarkan laporan dalam format JSON")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Kembalikan exit code 1 jika skor < 85 atau masih ada temuan HIGH",
    )
    args = parser.parse_args()

    path = Path(args.file)
    if not path.exists():
        print(f"Error: File target tidak ditemukan: {path}", file=sys.stderr)
        return 2

    src_text: Optional[str] = None
    if args.source:
        src_path = Path(args.source)
        if not src_path.exists():
            print(f"Error: File sumber tidak ditemukan: {src_path}", file=sys.stderr)
            return 2
        src_text = read_input_text(src_path)

    text = read_input_text(path)
    report = audit_text(text, mode=args.mode, expected_numerals=args.numerals, source_text=src_text)

    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print_report(report, str(path))

    if args.strict and (report["score"] < 85 or report["summary"]["HIGH"] > 0):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
