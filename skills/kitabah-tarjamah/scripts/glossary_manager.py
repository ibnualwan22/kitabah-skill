#!/usr/bin/env python3
"""
glossary_manager.py — Manajemen Glosarium & Konsistensi Istilah Lintas Bab.

Membantu menjaga konsistensi terminologi Indonesia -> Arab pada proyek dokumen panjang
(skripsi, tesis, disertasi, buku ajar). 100% Python standard library (zero pip).

Subperintah:
  init <glossary.json>                                  Salin glosarium bawaan PBA/BSA/Metodologi
  add <glossary.json> --id "..." --ar "..." [--domain]  Tambah/perbarui istilah
  scan <glossary.json> <source_id.md|docx>              Pindai istilah sumber & kandidat istilah baru
  verify <glossary.json> <source_id.md> <target_ar.md>  Verifikasi konsistensi terjemahan Arab
  export-md <glossary.json> [--out file.md]             Ekspor tabel glosarium dwi-bahasa (مسرد المصطلحات)
"""

from __future__ import annotations

import argparse
import collections
import json
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, List, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

SCRIPT_DIR = Path(__file__).resolve().parent
STARTER_GLOSSARY = SCRIPT_DIR.parent / "assets" / "starter-glossary-pba-bsa.json"
TASHKIL_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")

ID_STOPWORDS = {
    "yang", "dan", "di", "ke", "dari", "pada", "dalam", "untuk", "dengan", "atau",
    "adalah", "merupakan", "sebagai", "oleh", "ini", "itu", "tersebut", "akan",
    "telah", "dapat", "juga", "serta", "secara", "bahwa", "karena", "namun",
    "tetapi", "sehingga", "antara", "melalui", "terhadap", "lebih", "sangat",
    "tidak", "belum", "sudah", "harus", "bisa", "bagi", "agar", "supaya",
    "saat", "ketika", "jika", "bila", "apabila", "sedangkan", "sementara",
    "berdasarkan", "selain", "hanya", "masih", "baik", "maupun", "tentang",
    "mengenai", "berbagai", "beberapa", "semua", "setiap", "suatu", "sebuah",
    "para", "hal", "adanya", "melakukan", "menjadi", "memiliki", "digunakan",
}


def strip_tashkil(text: str) -> str:
    return TASHKIL_RE.sub("", text)


def normalize_arabic_stem(term: str) -> str:
    """Normalize tashkil, leading 'ال', and common Arabic case/plural inflections for flexible matching."""
    t = strip_tashkil(term).strip()
    # Remove parenthetical Latin annotations e.g. '(Kurikulum Merdeka)'
    t = re.sub(r"\([^)]*\)", "", t).strip()
    t = re.sub(r"[أإآ]", "ا", t)
    t = t.replace("ى", "ي").replace("ة", "ه")
    tokens = []
    for tok in t.split():
        # Strip attached conjunction/preposition prefixes only when word stays meaningful
        if len(tok) > 4 and tok[0] in ("و", "ف", "ب", "ل") and tok[1:3] == "ال":
            tok = tok[3:]
        elif tok.startswith("ال") and len(tok) > 3:
            tok = tok[2:]
        # Normalize ذو/ذا/ذي/ذات -> ذو
        if tok in ("ذو", "ذا", "ذي", "ذات"):
            tok = "ذو"
        # Normalize regular feminine plural suffix ات -> ه for stem alignment (مقابلات -> مقابله)
        elif len(tok) > 4 and tok.endswith("ات"):
            tok = tok[:-2] + "ه"
        tokens.append(tok)
    return " ".join(tokens)


def read_text_file(path: Path) -> str:
    if path.suffix.lower() == ".docx":
        ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
        lines: List[str] = []
        with zipfile.ZipFile(path, "r") as zf:
            if "word/document.xml" in zf.namelist():
                root = ET.fromstring(zf.read("word/document.xml"))
                for p in root.findall(".//w:body//w:p", ns):
                    t = "".join(x.text for x in p.findall(".//w:t", ns) if x.text).strip()
                    if t:
                        lines.append(t)
        return "\n".join(lines)
    return path.read_text(encoding="utf-8")


def load_glossary(path: Path) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"File glosarium tidak ditemukan: {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def save_glossary(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def cmd_init(args: argparse.Namespace) -> int:
    dst = Path(args.glossary)
    if dst.exists() and not args.force:
        print(f"Glosarium sudah ada di {dst}. Gunakan --force untuk menimpa.", file=sys.stderr)
        return 1
    if not STARTER_GLOSSARY.exists():
        print(f"Starter glossary tidak ditemukan di {STARTER_GLOSSARY}", file=sys.stderr)
        return 2
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(STARTER_GLOSSARY, dst)
    data = load_glossary(dst)
    print(f"Berhasil membuat glosarium proyek di {dst} ({len(data.get('terms', []))} istilah bawaan PBA/BSA/Metodologi).")
    return 0


def cmd_add(args: argparse.Namespace) -> int:
    path = Path(args.glossary)
    if path.exists():
        data = load_glossary(path)
    else:
        data = {"meta": {"name": "Project Glossary", "version": "1.0.0"}, "terms": []}

    id_key = args.id.strip().lower()
    alts = [a.strip() for a in args.alt.split(",")] if args.alt else []
    updated = False
    for entry in data["terms"]:
        if entry["id"].strip().lower() == id_key:
            entry["ar"] = args.ar.strip()
            entry["domain"] = args.domain.strip()
            if alts:
                entry["alt"] = alts
            if args.notes:
                entry["notes"] = args.notes.strip()
            updated = True
            break

    if not updated:
        new_entry = {
            "id": id_key,
            "ar": args.ar.strip(),
            "alt": alts,
            "domain": args.domain.strip(),
        }
        if args.notes:
            new_entry["notes"] = args.notes.strip()
        data["terms"].append(new_entry)

    save_glossary(path, data)
    action = "Diperbarui" if updated else "Ditambahkan"
    print(f"{action}: «{id_key}» -> «{args.ar.strip()}» [{args.domain}] pada {path}")
    return 0


def find_source_matches(source_text: str, terms: List[dict]) -> List[Tuple[dict, int]]:
    """Longest-first non-overlapping match so 'kurikulum merdeka' does not double-match 'kurikulum'."""
    sorted_terms = sorted(terms, key=lambda t: len(t["id"]), reverse=True)
    working_text = source_text.lower()
    matches: List[Tuple[dict, int]] = []
    for entry in sorted_terms:
        pat = r"(?<![a-zA-Z0-9-])" + re.escape(entry["id"].lower()) + r"(?![a-zA-Z0-9-])"
        found = list(re.finditer(pat, working_text))
        if found:
            matches.append((entry, len(found)))
            # Mask matched spans with spaces to prevent shorter sub-phrases from double-matching
            working_text = re.sub(pat, lambda m: " " * len(m.group(0)), working_text)
    return matches


def extract_candidate_ngrams(source_text: str, existing_ids: set, top_n: int = 12) -> List[Tuple[str, int]]:
    # Find repeated 2-word Indonesian phrases not in glossary
    words = re.findall(r"[a-zA-Z][a-zA-Z-]{2,}", source_text.lower())
    bigrams: collections.Counter = collections.Counter()
    for i in range(len(words) - 1):
        w1, w2 = words[i], words[i + 1]
        if w1 in ID_STOPWORDS or w2 in ID_STOPWORDS:
            continue
        phrase = f"{w1} {w2}"
        if phrase in existing_ids or any(phrase in ex for ex in existing_ids):
            continue
        bigrams[phrase] += 1
    return [(p, c) for p, c in bigrams.most_common(top_n) if c >= 2]


def cmd_scan(args: argparse.Namespace) -> int:
    glossary = load_glossary(Path(args.glossary))
    source_text = read_text_file(Path(args.source))
    terms = glossary.get("terms", [])
    matches = find_source_matches(source_text, terms)

    print(f"# Peta Istilah Wajib — Sumber: {args.source}")
    print(f"Total istilah glosarium yang terdeteksi: **{len(matches)}**\n")
    if matches:
        print("| Istilah Indonesia | Padanan Arab Baku | Alternatif Diizinkan | Bidang | Frek |")
        print("| :--- | :--- | :--- | :--- | :---: |")
        for entry, count in matches:
            alt_str = " / ".join(entry.get("alt", [])) or "-"
            print(f"| {entry['id']} | {entry['ar']} | {alt_str} | {entry.get('domain', '-')} | {count} |")
    else:
        print("_Tidak ada istilah glosarium yang cocok pada dokumen sumber._")

    existing_ids = {t["id"].lower() for t in terms}
    candidates = extract_candidate_ngrams(source_text, existing_ids)
    if candidates:
        print("\n## Kandidat Istilah Berulang (Belum Terdaftar di Glosarium)")
        for phrase, cnt in candidates:
            print(f"- `{phrase}` ({cnt}x)")
    return 0


def cmd_verify(args: argparse.Namespace) -> int:
    glossary = load_glossary(Path(args.glossary))
    source_text = read_text_file(Path(args.source))
    target_text = read_text_file(Path(args.target))

    target_norm = normalize_arabic_stem(target_text)
    matches = find_source_matches(source_text, glossary.get("terms", []))

    passed: List[Tuple[dict, str]] = []
    missing: List[dict] = []

    for entry, _ in matches:
        candidates_ar = [entry["ar"]] + entry.get("alt", [])
        found_form = None
        for cand in candidates_ar:
            cand_norm = normalize_arabic_stem(cand)
            if cand_norm and cand_norm in target_norm:
                found_form = cand
                break
        if found_form:
            passed.append((entry, found_form))
        else:
            missing.append(entry)

    total = len(matches)
    rate = (len(passed) / total * 100.0) if total else 100.0
    print("=" * 72)
    print(f"VERIFIKASI KONSISTENSI GLOSARIUM — {args.target}")
    print("=" * 72)
    print(f"Istilah Sumber Terdeteksi : {total}")
    print(f"Konsisten / Terpenuhi     : {len(passed)} ({rate:.1f}%)")
    print(f"Perlu Dicek / Tidak Cocok : {len(missing)}")
    print("-" * 72)
    if missing:
        print("Istilah sumber yang padanan bakunya belum terdeteksi di naskah Arab:")
        for e in missing:
            alts = f" (alt: {', '.join(e.get('alt', []))})" if e.get("alt") else ""
            print(f"  - «{e['id']}»  -->  seharusnya: «{e['ar']}»{alts}")
    else:
        print("SEMUA ISTILAH GLOSARIUM KONSISTEN!")
    print("=" * 72)
    if args.strict and missing:
        return 1
    return 0


def cmd_export_md(args: argparse.Namespace) -> int:
    glossary = load_glossary(Path(args.glossary))
    by_domain: Dict[str, List[dict]] = collections.defaultdict(list)
    for t in glossary.get("terms", []):
        by_domain[t.get("domain", "umum")].append(t)

    lines = [
        "# مسرد المصطلحات (Daftar Istilah Proyek)",
        "",
        f"> Sumber glosarium: `{args.glossary}` ({len(glossary.get('terms', []))} entri)",
        "",
    ]
    for domain, items in sorted(by_domain.items()):
        lines.append(f"## Bidang: {domain.upper()}")
        lines.append("")
        lines.append("| Bahasa Indonesia | اللغة العربية (Baku) | Alternatif |")
        lines.append("| :--- | :--- | :--- |")
        for item in sorted(items, key=lambda x: x["id"]):
            alts = "، ".join(item.get("alt", [])) or "-"
            lines.append(f"| {item['id']} | {item['ar']} | {alts} |")
        lines.append("")

    output = "\n".join(lines)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output, encoding="utf-8")
        print(f"Glosarium berhasil diekspor ke {out_path}")
    else:
        print(output)
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Manajemen Glosarium Indonesia -> Arab untuk karya ilmiah.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init", help="Inisialisasi file glosarium proyek dari preset PBA/BSA/Metodologi")
    p_init.add_argument("glossary", help="Path file glossary.json tujuan")
    p_init.add_argument("--force", action="store_true", help="Timpa jika file sudah ada")
    p_init.set_defaults(func=cmd_init)

    p_add = sub.add_parser("add", help="Tambah atau perbarui satu istilah pada glosarium")
    p_add.add_argument("glossary", help="Path file glossary.json")
    p_add.add_argument("--id", required=True, help="Istilah Bahasa Indonesia")
    p_add.add_argument("--ar", required=True, help="Padanan Bahasa Arab baku")
    p_add.add_argument("--domain", default="khusus", help="Bidang keilmuan (pba, bsa, metodologi, struktur, khusus)")
    p_add.add_argument("--alt", default="", help="Alternatif padanan Arab dipisahkan koma")
    p_add.add_argument("--notes", default="", help="Catatan pemakaian opsional")
    p_add.set_defaults(func=cmd_add)

    p_scan = sub.add_parser("scan", help="Pindai naskah Indonesia terhadap glosarium")
    p_scan.add_argument("glossary", help="Path file glossary.json")
    p_scan.add_argument("source", help="File sumber Indonesia (.md, .txt, atau .docx)")
    p_scan.set_defaults(func=cmd_scan)

    p_verify = sub.add_parser("verify", help="Verifikasi konsistensi glosarium antara naskah Indonesia & Arab")
    p_verify.add_argument("glossary", help="Path file glossary.json")
    p_verify.add_argument("source", help="File sumber Indonesia (.md, .txt, atau .docx)")
    p_verify.add_argument("target", help="File hasil terjemahan Arab (.md, .txt, atau .docx)")
    p_verify.add_argument("--strict", action="store_true", help="Exit code 1 bila ada istilah tidak konsisten")
    p_verify.set_defaults(func=cmd_verify)

    p_exp = sub.add_parser("export-md", help="Ekspor glosarium menjadi tabel Markdown")
    p_exp.add_argument("glossary", help="Path file glossary.json")
    p_exp.add_argument("--out", default="", help="Path output Markdown (kosong = stdout)")
    p_exp.set_defaults(func=cmd_export_md)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
