#!/usr/bin/env python3
"""
package_dist.py — Bangun paket distribusi siap pakai untuk orang umum & platform chatbot.

Menghasilkan di folder `dist/`:
1. `dist/kitabah-tarjamah.zip`
   Arsip resmi Agent Skill (berstruktur `kitabah-tarjamah/SKILL.md`, `references/`,
   `scripts/`, `assets/`) siap diunggah ke Claude.ai / Claude Desktop Skills atau
   dibagikan lewat GitHub Releases.
2. `dist/chatbot-knowledge-pack.zip`
   Kumpulan berkas datar (`PORTABLE-PROMPT.md`, semua `references/*.md`,
   `starter-glossary-pba-bsa.json`, `audit_arabic.py`, `docx_rtl_builder.py`)
   siap diunggah ke Knowledge pada ChatGPT Custom GPT, Gemini Gem, atau Claude Project.
3. Validasi panjang `dist/PORTABLE-PROMPT.md` (<= 8.000 karakter agar 100% aman
   untuk batas kolom Instructions di ChatGPT Custom GPT).

Penggunaan:
    python3 scripts/package_dist.py
"""

from __future__ import annotations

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
    print(f"[OK] Skill ZIP dibuat -> {out_zip} ({count} berkas, {out_zip.stat().st_size:,} byte)")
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
    z1 = build_skill_zip()
    z2 = build_knowledge_pack_zip()
    # Quick integrity test on both archives
    for zpath in (z1, z2):
        with zipfile.ZipFile(zpath, "r") as zf:
            bad = zf.testzip()
            if bad is not None:
                print(f"Error: Arsip korup pada {zpath} ({bad})", file=sys.stderr)
                return 1
    print("[OK] Integritas seluruh arsip distribusi terverifikasi!")
    return 0


if __name__ == "__main__":
    sys.exit(main())
