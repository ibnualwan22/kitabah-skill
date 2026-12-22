# Checklist QA Akademik & Terjemahan 3 Lapis

Disarikan dari kaidah metodologi penulisan ilmiah Arab (*Mahmud Jalaluddin Sulaiman, Wajih Mahjoub, Yusuf Al-Mar'ashli*) serta protokol *Translation QA* profesional (`qalam-skills`). Gunakan panduan ini pada **Tahap 4** terjemahan dan saat menjalankan **Mode `edit` (*Surgical Edit*)**.

---

## 1. Protokol Baca 3 Lapis (*Three-Pass QA*)

Jangan langsung membandingkan kata per kata sejak kalimat pertama; jalankan 3 lintasan berikut:

1. **Pass A — Baca Teks Arab Saja (*Target-Only Read*):**
   - Baca terjemahan Arab tanpa melihat sumber Indonesia.
   - Tandai setiap tempat di mana mata/lisan tersendat (*tsiqal*), rujukan dhamir kabur, kalimat terlalu panjang (>45 kata dengan 5 huruf `و` berantai), atau terasa bau terjemahan.
2. **Pass B — Baca Sejajar Sumber ↔ Target (*Aligned Fidelity Read*):**
   Periksa **6 kelas cacat utama** per paragraf:
   - **Makna berubah/terbalik** — klaim menjadi lebih kuat, lebih lemah, atau terbalik.
   - **Terpotong (*Omission*)** — klausa, syarat, pengecualian, atau contoh hilang.
   - **Tambahan tak berdasar (*Addition*)** — kalimat pembuka, penekanan, atau penutup yang tidak ada di sumber.
   - **Istilah meleset / tidak konsisten** — melanggar glosarium atau menukar konsep metodologis (mis. *Tinjauan Pustaka* teoritis diterjemahkan `الدراسات السابقة` alih-alih `مراجعة الأدبيات`).
   - **Rujukan rusak** — dhamir ambigu, nomor tabel/bab/catatan kaki tidak cocok.
   - **Geser register** — teks formal berubah santai, atau sebaliknya.
3. **Pass C — Spot Check Kritis (*High-Risk Elements*):**
   Periksa khusus 6 titik rawan berikut:
   - **Negasi (`لا، لم، لن، ليس، غير`)**: satu huruf `لا` yang hilang membalik seluruh temuan ilmiah!
   - **Modalitas**: bedakan tegas `يجب` (*harus/wajib*), `ينبغي` (*perlu/seyogianya*), dan `يجوز / يمكن` (*boleh/dapat*).
   - **Kuantifier**: jangan menyamakan `معظم` (*sebagian besar*), `كثير من` (*banyak*), `بعض` (*sebagian*), dan `جميع` (*seluruh*).
   - **Syarat & pengecualian**: `إذا` (*jika*) vs `ما لم` (*kecuali jika*) vs `فقط إذا` (*hanya jika*).
   - **Angka & satuan**: verifikasi 100% angka, taraf signifikansi (`0.05`), ukuran sampel (`N`), persentase, tahun, dan nomor halaman.
   - **Batas antar-chunk** (untuk skripsi/tesis panjang): cek paragraf terakhir chunk `N` dan paragraf pertama chunk `N+1` untuk memastikan tidak ada kalimat terlewat.

---

## 2. Kaidah Ketepatan Akademik (*Sulaiman, Mahjoub, Al-Mar'ashli*)

### A. Satu Istilah untuk Satu Konsep (*كلمة واحدة للمفهوم*)
> «تتطلب الدقة تجنب استخدام الكلمات غير محددة الدلالة، وتجنب استعمال المترادفات والمجازات» (سليمان، ص 12).
- Jika suatu bab menetapkan `التحصيل الدراسي` untuk *hasil belajar*, jangan menggantinya di paragraf berikutnya menjadi `الأداء` lalu `النتيجة` semata demi variasi.
- Konsistensi terminologi **selalu mengalahkan** variasi sinonim dalam karya ilmiah.

### B. *Hedging* (التحوّط) pada Interpretasi, Bukan pada Data
- **Data/Hasil empiris:** nyatakan lugas & terukur (`بلغ متوسط المجموعة التجريبية 84.5`، `أظهر اختبار (ت) فروقاً دالة إحصائياً عند مستوى 0.05`).
- **Interpretasi/Pembahasan:** gunakan *hedging* ilmiah proporsional:
  - ❌ Berlebihan: `يثبت البحث قطعاً أن...` / `جميع الطلاب...`
  - ❌ Terlalu lembek: `قد يشير ربما إلى احتمال...`
  - ✅ Presisi: `تشير النتائج إلى...` / `يُرجَّح أن يُعزى ذلك إلى...` / `72% من أفراد العينة...`

### C. Kala Kata Kerja Akademik
| Bagian Naskah | Kala Baku | Contoh |
| :--- | :--- | :--- |
| Prosedur & temuan yang sudah dikerjakan (Bab III, IV, Abstrak hasil) | **الماضي** | `اعتمد الباحث`، `جُمعت البيانات`، `أظهرت النتائج` |
| Teori, definisi, kaidah, fakta umum (Bab II) | **المضارع** | `تتصل الكفاية اللغوية بـ`، `يُعرّف ... بأنه` |
| Proposal / rencana penelitian yang belum dilaksanakan | **المضارع / المستقبل** | `يسعى البحث إلى`، `سيعتمد الباحث المنهج...` *(jangan campur `سـ` dan `سوف` sembarangan)* |

### D. Tinjauan Pustaka vs Penelitian Terdahulu vs Judul Bab
- **Tinjauan Pustaka / Landasan Teori konseptual** → `مراجعة الأدبيات` / `الإطار النظري` (BUKAN `الدراسات السابقة` jika isinya teori!).
- **Penelitian Terdahulu** (review skripsi/tesis/jurnal terdahulu + celah riset/*fajwah*) → `الدراسات السابقة`.
- **Judul Bab/Subbab Arab**:
  - Tidak diakhiri tanda titik `.` atau koma `،`.
  - Hindari menumpuk dua *mudhaf* sebelum satu *mudhaf ilaih* (`حقيقة وأهداف تعليم...` ❌ → `ماهية تعليم ... وأهدافه` ✅).
  - Sejajarkan bentuk antar-subjudul yang setara (semuanya isim/mashdar, bukan campur fi'il & isim).

### E. Kaidah Tabel & Gambar Ilmiah
- Setiap tabel wajib bernomor dan berjudul (`جدول (1): ...`), mencantumkan satuan ukur di kepala kolom, seragam jumlah angka desimalnya, dan **dirujuk serta ditafsirkan di dalam teks** (`كما يظهر في الجدول (1)`).
- Teks pembahasan **menafsirkan pola/temuan utama tabel**, bukan menyalin ulang setiap sel angka secara mentah.

---

## 3. Klasifikasi Tingkat Keparahan Temuan (Mode `edit` & QA)

| Tingkat | Definisi | Contoh |
| :--- | :--- | :--- |
| **`Blocking`** | Salah makna, negasi hilang, data/angka berubah, fabrikasi kutipan, kesalahan kaidah fatal | Kata `لا` hilang; `p < 0.05` berubah jadi `0.5`; mengarang lafaz hadis |
| **`Major`** | Terbaca janggal/salah bagi penguji Arab meski makna masih terselamat | `للغير ناطقين`، `تم+مصدر+من قبل`، `الدراسات السابقة` untuk bab teori, salah hamzah/ta' marbuthah |
| **`Minor`** | Tanda baca, spasi, inkonsistensi kecil, kepadatan penghubung | Koma Latin `,` di prosa Arab, dua paragraf berurutan dibuka frasa sama |
| **`Note`** | Pilihan gaya (*stylistic preference*) — keputusan diserahkan ke peneliti | Pemilihan sinonim yang sama-sama fasih, atau perubahan struktur opsional |
