#!/usr/bin/env python3
"""
docx_extract.py — Ekstrak naskah Indonesia dari file Word (.docx) ke Markdown terstruktur.

Mempertahankan heading (#..######), paragraf, cetak tebal/miring, daftar (bullet/nomor),
tabel Markdown, serta catatan kaki (footnotes) dan catatan akhir (endnotes) memakai
sintaks [^1]. 100% Python standard library (tanpa pip / python-docx).

Penggunaan:
    python3 docx_extract.py bab1-id.docx --out bab1-id.md
    python3 docx_extract.py skripsi.docx
"""

from __future__ import annotations

import argparse
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W_NS}


def qname(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def load_style_map(zf: zipfile.ZipFile) -> Dict[str, str]:
    """Map styleId -> human-readable style name from word/styles.xml."""
    mapping: Dict[str, str] = {}
    if "word/styles.xml" not in zf.namelist():
        return mapping
    root = ET.fromstring(zf.read("word/styles.xml"))
    for st in root.findall("w:style", NS):
        sid = st.attrib.get(qname("styleId"), "")
        name_el = st.find("w:name", NS)
        sname = name_el.attrib.get(qname("val"), sid) if name_el is not None else sid
        if sid:
            mapping[sid] = sname
    return mapping


def detect_heading_level(p: ET.Element, style_map: Dict[str, str]) -> Optional[int]:
    ppr = p.find("w:pPr", NS)
    if ppr is None:
        return None
    pstyle = ppr.find("w:pStyle", NS)
    if pstyle is not None:
        sid = pstyle.attrib.get(qname("val"), "")
        sname = style_map.get(sid, sid).lower()
        if sname == "title" or sid.lower() == "title":
            return 1
        m = re.match(r"heading\s*([1-6])", sname) or re.match(r"heading([1-6])", sid.lower())
        if m:
            return int(m.group(1))
        m_id = re.match(r"judul\s*([1-6])", sname)
        if m_id:
            return int(m_id.group(1))
    outline = ppr.find("w:outlineLvl", NS)
    if outline is not None:
        try:
            lvl = int(outline.attrib.get(qname("val"), "9"))
            if 0 <= lvl <= 5:
                return lvl + 1
        except ValueError:
            pass
    return None


def extract_notes(zf: zipfile.ZipFile, xml_path: str, tag_name: str) -> Dict[str, str]:
    """Extract footnotes or endnotes keyed by note id."""
    notes: Dict[str, str] = {}
    if xml_path not in zf.namelist():
        return notes
    root = ET.fromstring(zf.read(xml_path))
    for note in root.findall(f"w:{tag_name}", NS):
        nid = note.attrib.get(qname("id"), "")
        ntype = note.attrib.get(qname("type"), "")
        if ntype in ("separator", "continuationSeparator") or nid in ("-1", "0"):
            continue
        paras: List[str] = []
        for p in note.findall("w:p", NS):
            txt = extract_paragraph_inline(p, {})
            if txt.strip():
                paras.append(txt.strip())
        if nid and paras:
            notes[nid] = " ".join(paras)
    return notes


def is_flag_on(rpr: Optional[ET.Element], tag: str) -> bool:
    if rpr is None:
        return False
    el = rpr.find(f"w:{tag}", NS)
    if el is None:
        return False
    val = el.attrib.get(qname("val"), "true").lower()
    return val not in ("0", "false", "off")


def extract_paragraph_inline(
    p: ET.Element,
    note_ref_map: Dict[Tuple[str, str], int],
    note_counter: Optional[List[int]] = None,
    used_notes: Optional[List[Tuple[int, str, str]]] = None,
) -> str:
    parts: List[str] = []
    for child in p:
        tag = child.tag
        if tag == qname("r"):
            rpr = child.find("w:rPr", NS)
            bold = is_flag_on(rpr, "b") or is_flag_on(rpr, "bCs")
            italic = is_flag_on(rpr, "i") or is_flag_on(rpr, "iCs")

            run_chunks: List[str] = []
            for sub in child:
                if sub.tag == qname("t") and sub.text:
                    run_chunks.append(sub.text)
                elif sub.tag == qname("tab"):
                    run_chunks.append(" ")
                elif sub.tag == qname("br"):
                    run_chunks.append("\n")
                elif sub.tag == qname("footnoteReference") and note_counter is not None and used_notes is not None:
                    nid = sub.attrib.get(qname("id"), "")
                    if nid:
                        key = ("footnote", nid)
                        if key not in note_ref_map:
                            note_counter[0] += 1
                            note_ref_map[key] = note_counter[0]
                            used_notes.append((note_counter[0], "footnote", nid))
                        run_chunks.append(f"[^{note_ref_map[key]}]")
                elif sub.tag == qname("endnoteReference") and note_counter is not None and used_notes is not None:
                    nid = sub.attrib.get(qname("id"), "")
                    if nid:
                        key = ("endnote", nid)
                        if key not in note_ref_map:
                            note_counter[0] += 1
                            note_ref_map[key] = note_counter[0]
                            used_notes.append((note_counter[0], "endnote", nid))
                        run_chunks.append(f"[^{note_ref_map[key]}]")

            chunk = "".join(run_chunks)
            if not chunk:
                continue
            # Avoid wrapping pure whitespace or bare footnote markers in bold/italic
            if chunk.strip() and not re.fullmatch(r"\[\^\d+\]", chunk.strip()):
                lead = chunk[: len(chunk) - len(chunk.lstrip())]
                trail = chunk[len(chunk.rstrip()) :]
                core = chunk.strip()
                if bold and italic:
                    chunk = f"{lead}***{core}***{trail}"
                elif bold:
                    chunk = f"{lead}**{core}**{trail}"
                elif italic:
                    chunk = f"{lead}*{core}*{trail}"
            parts.append(chunk)
        elif tag == qname("hyperlink"):
            # Flatten hyperlink inner runs
            inner = extract_paragraph_inline(child, note_ref_map, note_counter, used_notes)
            if inner:
                parts.append(inner)
    # Merge adjacent duplicate emphasis markers like **a****b** -> **ab**
    joined = "".join(parts)
    joined = re.sub(r"\*\*\s*\*\*", " ", joined)
    joined = re.sub(r"(?<!\*)\*\s*\*(?!\*)", " ", joined)
    return joined.strip()


def extract_table(
    tbl: ET.Element,
    note_ref_map: Dict[Tuple[str, str], int],
    note_counter: List[int],
    used_notes: List[Tuple[int, str, str]],
) -> List[str]:
    rows_data: List[List[str]] = []
    for tr in tbl.findall("w:tr", NS):
        row_cells: List[str] = []
        for tc in tr.findall("w:tc", NS):
            cell_paras = []
            for p in tc.findall("w:p", NS):
                txt = extract_paragraph_inline(p, note_ref_map, note_counter, used_notes)
                if txt:
                    cell_paras.append(txt.replace("\n", " "))
            cell_text = " ".join(cell_paras).replace("|", "\\|").strip()
            row_cells.append(cell_text)
        if row_cells:
            rows_data.append(row_cells)

    if not rows_data:
        return []

    max_cols = max(len(r) for r in rows_data)
    md_rows: List[str] = []
    for idx, r in enumerate(rows_data):
        padded = r + [""] * (max_cols - len(r))
        md_rows.append("| " + " | ".join(padded) + " |")
        if idx == 0:
            md_rows.append("| " + " | ".join(["---"] * max_cols) + " |")
    return md_rows


def extract_docx_to_markdown(path: Path) -> Tuple[str, dict]:
    with zipfile.ZipFile(path, "r") as zf:
        if "word/document.xml" not in zf.namelist():
            raise ValueError(f"File bukan DOCX valid (tidak ada word/document.xml): {path}")

        style_map = load_style_map(zf)
        footnotes = extract_notes(zf, "word/footnotes.xml", "footnote")
        endnotes = extract_notes(zf, "word/endnotes.xml", "endnote")

        doc_root = ET.fromstring(zf.read("word/document.xml"))
        body = doc_root.find("w:body", NS)
        if body is None:
            return "", {"paragraphs": 0, "headings": 0, "tables": 0, "notes": 0, "words": 0}

        blocks: List[str] = []
        note_ref_map: Dict[Tuple[str, str], int] = {}
        note_counter = [0]
        used_notes: List[Tuple[int, str, str]] = []

        stats = {"paragraphs": 0, "headings": 0, "tables": 0, "notes": 0, "words": 0}

        for elem in body:
            if elem.tag == qname("p"):
                text = extract_paragraph_inline(elem, note_ref_map, note_counter, used_notes)
                if not text:
                    continue
                stats["words"] += len(text.split())
                hlvl = detect_heading_level(elem, style_map)
                ppr = elem.find("w:pPr", NS)
                is_list = ppr is not None and ppr.find("w:numPr", NS) is not None

                if hlvl is not None:
                    # Strip redundant bold markers on entire heading
                    clean_h = re.sub(r"^\*\*(.*)\*\*$", r"\1", text.strip())
                    blocks.append(f"{'#' * hlvl} {clean_h}")
                    stats["headings"] += 1
                elif is_list:
                    blocks.append(f"- {text}")
                    stats["paragraphs"] += 1
                else:
                    blocks.append(text)
                    stats["paragraphs"] += 1
            elif elem.tag == qname("tbl"):
                tbl_lines = extract_table(elem, note_ref_map, note_counter, used_notes)
                if tbl_lines:
                    blocks.append("\n".join(tbl_lines))
                    stats["tables"] += 1

        # Append footnote / endnote definitions at bottom
        if used_notes:
            note_lines: List[str] = []
            for num, kind, nid in used_notes:
                pool = footnotes if kind == "footnote" else endnotes
                body_txt = pool.get(nid, "").strip()
                if body_txt:
                    note_lines.append(f"[^{num}]: {body_txt}")
                    stats["notes"] += 1
            if note_lines:
                blocks.append("\n".join(note_lines))

        return "\n\n".join(blocks) + "\n", stats


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Ekstrak dokumen Word (.docx) Indonesia menjadi Markdown terstruktur siap terjemah."
    )
    parser.add_argument("input_docx", help="Path file .docx sumber")
    parser.add_argument("--out", default="", help="Path file Markdown keluaran (kosong = stdout)")
    args = parser.parse_args()

    in_path = Path(args.input_docx)
    if not in_path.exists():
        print(f"Error: File tidak ditemukan: {in_path}", file=sys.stderr)
        return 2

    md_text, stats = extract_docx_to_markdown(in_path)
    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(md_text, encoding="utf-8")
        print(
            f"Ekstraksi selesai -> {out_path} | "
            f"{stats['headings']} heading, {stats['paragraphs']} paragraf, "
            f"{stats['tables']} tabel, {stats['notes']} catatan kaki, ~{stats['words']} kata."
        )
    else:
        print(md_text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
