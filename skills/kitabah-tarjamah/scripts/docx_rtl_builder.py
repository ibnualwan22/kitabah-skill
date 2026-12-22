#!/usr/bin/env python3
"""
docx_rtl_builder.py — Pembuat & Penguat (Hardener) Dokumen Word (.docx) RTL Akademik Arab.

100% Python standard library (zero pip dependencies). Menghasilkan OOXML valid
sesuai standar ECMA-376 dengan 6 lapisan RTL agar rapi saat dibuka di Microsoft Word
(Windows & Mac), Google Docs, dan LibreOffice Writer.

Dua mode operasi:
1. --from-md <input.md> <output.docx>
   Konversi Markdown Arab (heading, paragraf, bold/italic, kutipan ayat/hadis, daftar,
   tabel RTL, dan catatan kaki [^1]) menjadi file .docx tesis/skripsi RTL siap cetak.
2. --harden <input.docx> <output.docx>
   Memperkuat file .docx yang sudah ada dengan 6 lapisan OOXML RTL Microsoft Word
   (settings.xml themeFontLang, styles.xml docDefaults, document.xml bidi/rtl,
   section bidi/rtlGutter, table bidiVisual, dan footnotes.xml RTL).

Contoh:
    python3 docx_rtl_builder.py --from-md bab1-ar.md bab1-ar.docx --font "Traditional Arabic" --size 16
    python3 docx_rtl_builder.py --from-md abstrak-ar.md abstrak-ar.docx --numerals eastern
    python3 docx_rtl_builder.py --harden pandoc_out.docx final_rtl.docx
"""

from __future__ import annotations

import argparse
import datetime
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from xml.sax.saxutils import escape

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
XML_NS = "http://www.w3.org/XML/1998/namespace"
NS = {"w": W_NS, "r": R_NS}

ET.register_namespace("w", W_NS)
ET.register_namespace("r", R_NS)

ARABIC_RE = re.compile(r"[\u0600-\u06FF]")
URL_RE = re.compile(r"(https?://\S+|www\.\S+)")
WESTERN_TO_EASTERN = str.maketrans("0123456789", "٠١٢٣٤٥٦٧٨٩")
EASTERN_TO_WESTERN = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")


def cm_to_twips(cm: float) -> int:
    return int(round(cm * 566.929))


def normalize_numerals_safe(text: str, mode: str) -> str:
    """Convert digits safely without touching URLs, footnote tags [^1], or Latin math/citations."""
    if mode == "keep":
        return text
    trans = WESTERN_TO_EASTERN if mode == "eastern" else EASTERN_TO_WESTERN

    # Protect URLs, footnote refs, Latin statistical equations (t = 4.38, p < 0.05), and Latin parentheticals
    token_re = re.compile(
        r"(https?://\S+|www\.\S+|\[\^\d+\]|"
        r"\([A-Za-z][^)\u0621-\u064A]*\)|"
        r"\b[A-Za-z]+\s*[=<>≤≥]+\s*[0-9]+(?:[.,][0-9]+)?)"
    )
    pieces = token_re.split(text)
    out: List[str] = []
    for idx, piece in enumerate(pieces):
        if idx % 2 == 1:
            out.append(piece)  # protected token
        else:
            out.append(piece.translate(trans))
    return "".join(out)


def parse_inline_segments(text: str) -> List[Tuple[str, bool, bool, Optional[str]]]:
    """
    Parse Markdown inline formatting into list of (content, bold, italic, footnote_key).
    Supports ***bold-italic***, **bold**, *italic*, `code`, and [^key].
    """
    pattern = re.compile(
        r"(\[\^([^\]]+)\]|\*\*\*([^*]+)\*\*\*|\*\*([^*]+)\*\*|\*([^*]+)\*|`([^`]+)`)"
    )
    segments: List[Tuple[str, bool, bool, Optional[str]]] = []
    pos = 0
    for m in pattern.finditer(text):
        if m.start() > pos:
            segments.append((text[pos : m.start()], False, False, None))
        if m.group(2) is not None:
            segments.append(("", False, False, m.group(2)))
        elif m.group(3) is not None:
            segments.append((m.group(3), True, True, None))
        elif m.group(4) is not None:
            segments.append((m.group(4), True, False, None))
        elif m.group(5) is not None:
            segments.append((m.group(5), False, True, None))
        elif m.group(6) is not None:
            segments.append((m.group(6), False, False, None))
        pos = m.end()
    if pos < len(text):
        segments.append((text[pos:], False, False, None))
    return segments


def build_runs_xml(
    text: str,
    font_ar: str,
    font_latin: str,
    size_pt: float,
    footnote_id_map: Dict[str, int],
    force_bold: bool = False,
    color_hex: Optional[str] = None,
) -> str:
    """Build ECMA-376 ordered <w:r> elements for inline Markdown text with proper RTL tags."""
    half_pts = int(round(size_pt * 2))
    latin_half_pts = max(20, int(round((size_pt - 3) * 2))) if size_pt >= 15 else half_pts
    runs: List[str] = []

    for content, bold, italic, fn_key in parse_inline_segments(text):
        if fn_key is not None and fn_key in footnote_id_map:
            fid = footnote_id_map[fn_key]
            runs.append(
                f'<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/>'
                f'<w:vertAlign w:val="superscript"/></w:rPr>'
                f'<w:footnoteReference w:id="{fid}"/></w:r>'
            )
            continue

        if not content:
            continue

        is_bold = force_bold or bold
        # Keep RTL run flag on Arabic/neutral runs; omit <w:rtl/> on purely Latin runs so English reads LTR cleanly
        is_pure_latin = bool(re.search(r"[A-Za-z]", content)) and not bool(ARABIC_RE.search(content))

        rpr_parts = [
            f'<w:rFonts w:ascii="{escape(font_latin)}" w:hAnsi="{escape(font_latin)}" '
            f'w:cs="{escape(font_ar)}"/>'
        ]
        if is_bold:
            rpr_parts.append("<w:b/><w:bCs/>")
        if italic:
            rpr_parts.append("<w:i/><w:iCs/>")
        if color_hex:
            rpr_parts.append(f'<w:color w:val="{color_hex}"/>')
        rpr_parts.append(f'<w:sz w:val="{latin_half_pts}"/><w:szCs w:val="{half_pts}"/>')
        if not is_pure_latin:
            rpr_parts.append("<w:rtl/><w:cs/>")
        rpr_parts.append('<w:lang w:val="en-US" w:bidi="ar-SA"/>')

        safe_text = escape(content)
        runs.append(
            f'<w:r><w:rPr>{"".join(rpr_parts)}</w:rPr>'
            f'<w:t xml:space="preserve">{safe_text}</w:t></w:r>'
        )

    return "".join(runs)


def build_paragraph_xml(
    text: str,
    font_ar: str,
    font_latin: str,
    size_pt: float,
    footnote_id_map: Dict[str, int],
    style_id: Optional[str] = None,
    jc: str = "both",
    space_before: int = 0,
    space_after: int = 120,
    line_spacing: int = 360,
    first_line_indent: int = 0,
    right_indent: int = 0,
    left_indent: int = 0,
    is_quote: bool = False,
    force_bold: bool = False,
    color_hex: Optional[str] = None,
    keep_next: bool = False,
) -> str:
    """Build an ECMA-376 schema-ordered RTL <w:p> element."""
    ppr_parts: List[str] = []
    if style_id:
        ppr_parts.append(f'<w:pStyle w:val="{escape(style_id)}"/>')
    if keep_next:
        ppr_parts.append("<w:keepNext/>")
    if is_quote:
        ppr_parts.append(
            '<w:pBdr><w:right w:val="single" w:sz="18" w:space="8" w:color="3B6E8C"/></w:pBdr>'
            '<w:shd w:val="clear" w:color="auto" w:fill="F5F8FA"/>'
        )
    # Essential RTL flag on paragraph
    ppr_parts.append("<w:bidi/>")
    ppr_parts.append(
        f'<w:spacing w:before="{space_before}" w:after="{space_after}" '
        f'w:line="{line_spacing}" w:lineRule="auto"/>'
    )
    if first_line_indent or right_indent or left_indent:
        ind_attrs: List[str] = []
        if left_indent:
            ind_attrs.append(f'w:left="{left_indent}"')
        if right_indent:
            ind_attrs.append(f'w:right="{right_indent}"')
        if first_line_indent:
            ind_attrs.append(f'w:firstLine="{first_line_indent}"')
        ppr_parts.append(f'<w:ind {" ".join(ind_attrs)}/>')
    ppr_parts.append(f'<w:jc w:val="{jc}"/>')

    runs_xml = build_runs_xml(
        text,
        font_ar=font_ar,
        font_latin=font_latin,
        size_pt=size_pt,
        footnote_id_map=footnote_id_map,
        force_bold=force_bold,
        color_hex=color_hex,
    )
    return f'<w:p><w:pPr>{"".join(ppr_parts)}</w:pPr>{runs_xml}</w:p>'


def build_table_xml(
    rows: List[List[str]],
    font_ar: str,
    font_latin: str,
    size_pt: float,
    footnote_id_map: Dict[str, int],
) -> str:
    """Build a native Microsoft Word RTL table (<w:bidiVisual/>) with shaded header."""
    if not rows:
        return ""
    num_cols = max(len(r) for r in rows)
    table_width = 9000  # ~15.8 cm printable width on A4 with 4+3cm margins
    col_w = max(800, table_width // max(1, num_cols))

    grid_xml = "".join(f'<w:gridCol w:w="{col_w}"/>' for _ in range(num_cols))
    tbl_pr = (
        "<w:tblPr>"
        "<w:bidiVisual/>"
        f'<w:tblW w:w="{table_width}" w:type="dxa"/>'
        '<w:jc w:val="center"/>'
        "<w:tblBorders>"
        '<w:top w:val="single" w:sz="6" w:space="0" w:color="8A99A8"/>'
        '<w:left w:val="single" w:sz="4" w:space="0" w:color="B8C2CC"/>'
        '<w:bottom w:val="single" w:sz="6" w:space="0" w:color="8A99A8"/>'
        '<w:right w:val="single" w:sz="4" w:space="0" w:color="B8C2CC"/>'
        '<w:insideH w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        '<w:insideV w:val="single" w:sz="4" w:space="0" w:color="CBD5E1"/>'
        "</w:tblBorders>"
        "<w:tblCellMar>"
        '<w:top w:w="90" w:type="dxa"/>'
        '<w:left w:w="120" w:type="dxa"/>'
        '<w:bottom w:w="90" w:type="dxa"/>'
        '<w:right w:w="120" w:type="dxa"/>'
        "</w:tblCellMar>"
        "</w:tblPr>"
    )

    tr_list: List[str] = []
    for r_idx, row in enumerate(rows):
        padded = row + [""] * (num_cols - len(row))
        is_header = r_idx == 0
        tr_pr = "<w:trPr><w:tblHeader/></w:trPr>" if is_header else ""
        tcs: List[str] = []
        for cell in padded:
            shd = '<w:shd w:val="clear" w:color="auto" w:fill="EBF0F5"/>' if is_header else ""
            tc_pr = f'<w:tcPr><w:tcW w:w="{col_w}" w:type="dxa"/>{shd}</w:tcPr>'
            p_xml = build_paragraph_xml(
                cell,
                font_ar=font_ar,
                font_latin=font_latin,
                size_pt=max(12.0, size_pt - 2.0),
                footnote_id_map=footnote_id_map,
                jc="center" if is_header else "start",
                space_before=20,
                space_after=20,
                line_spacing=276,
                force_bold=is_header,
            )
            tcs.append(f"<w:tc>{tc_pr}{p_xml}</w:tc>")
        tr_list.append(f'<w:tr>{tr_pr}{"".join(tcs)}</w:tr>')

    return f'<w:tbl>{tbl_pr}<w:tblGrid>{grid_xml}</w:tblGrid>{"".join(tr_list)}</w:tbl>'


def parse_markdown_document(md_text: str, numerals_mode: str) -> Tuple[List[dict], Dict[str, str]]:
    """Parse Markdown into structured blocks + footnote definitions."""
    lines = md_text.splitlines()
    footnotes: Dict[str, str] = {}
    clean_lines: List[str] = []

    fn_def_re = re.compile(r"^\[\^([^\]]+)\]:\s*(.+)$")
    for line in lines:
        m = fn_def_re.match(line.strip())
        if m:
            footnotes[m.group(1)] = normalize_numerals_safe(m.group(2).strip(), numerals_mode)
        else:
            clean_lines.append(line)

    blocks: List[dict] = []
    i = 0
    n = len(clean_lines)
    while i < n:
        stripped = clean_lines[i].strip()
        if not stripped or stripped == "---" or stripped == "***":
            i += 1
            continue

        # Heading
        hm = re.match(r"^(#{1,4})\s+(.+)$", stripped)
        if hm:
            blocks.append(
                {
                    "type": "heading",
                    "level": len(hm.group(1)),
                    "text": normalize_numerals_safe(hm.group(2).strip(), numerals_mode),
                }
            )
            i += 1
            continue

        # Blockquote (group consecutive > lines)
        if stripped.startswith(">"):
            q_lines = []
            while i < n and clean_lines[i].strip().startswith(">"):
                q_lines.append(clean_lines[i].strip().lstrip(">").strip())
                i += 1
            blocks.append(
                {
                    "type": "quote",
                    "text": normalize_numerals_safe(" ".join(q_lines), numerals_mode),
                }
            )
            continue

        # Markdown Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:-]+\|", clean_lines[i + 1].strip()):
            tbl_rows: List[List[str]] = []
            while i < n and clean_lines[i].strip().startswith("|"):
                row_s = clean_lines[i].strip()
                if not re.match(r"^\|[\s:|-]+\|$", row_s):
                    cells = [
                        normalize_numerals_safe(c.strip().replace("\\|", "|"), numerals_mode)
                        for c in row_s.strip("|").split("|")
                    ]
                    tbl_rows.append(cells)
                i += 1
            if tbl_rows:
                blocks.append({"type": "table", "rows": tbl_rows})
            continue

        # Bullet / numbered list item
        lm_bullet = re.match(r"^[-*•]\s+(.+)$", stripped)
        lm_num = re.match(r"^(\d+|[٠-٩]+)[.)]\s+(.+)$", stripped)
        if lm_bullet:
            blocks.append(
                {
                    "type": "list_item",
                    "prefix": "• ",
                    "text": normalize_numerals_safe(lm_bullet.group(1).strip(), numerals_mode),
                }
            )
            i += 1
            continue
        if lm_num:
            num_lbl = normalize_numerals_safe(lm_num.group(1), numerals_mode)
            blocks.append(
                {
                    "type": "list_item",
                    "prefix": f"{num_lbl}. ",
                    "text": normalize_numerals_safe(lm_num.group(2).strip(), numerals_mode),
                }
            )
            i += 1
            continue

        # Regular paragraph (join consecutive prose lines until blank/block)
        p_lines = [stripped]
        i += 1
        while i < n:
            nxt = clean_lines[i].strip()
            if (
                not nxt
                or nxt.startswith("#")
                or nxt.startswith(">")
                or nxt.startswith("|")
                or nxt in ("---", "***")
                or re.match(r"^[-*•]\s+", nxt)
                or re.match(r"^(\d+|[٠-٩]+)[.)]\s+", nxt)
            ):
                break
            p_lines.append(nxt)
            i += 1
        blocks.append(
            {
                "type": "paragraph",
                "text": normalize_numerals_safe(" ".join(p_lines), numerals_mode),
            }
        )

    return blocks, footnotes


def build_styles_xml(font_ar: str, font_latin: str, size_pt: float) -> str:
    half_pts = int(round(size_pt * 2))
    latin_half = max(20, int(round((size_pt - 3) * 2))) if size_pt >= 15 else half_pts
    fn_half = max(20, int(round((size_pt - 3) * 2)))
    h1_half = int(round((size_pt + 4) * 2))
    h2_half = int(round((size_pt + 2) * 2))
    h3_half = int(round((size_pt + 1) * 2))
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:styles xmlns:w="{W_NS}">
  <w:docDefaults>
    <w:rPrDefault>
      <w:rPr>
        <w:rFonts w:ascii="{escape(font_latin)}" w:hAnsi="{escape(font_latin)}" w:cs="{escape(font_ar)}"/>
        <w:sz w:val="{latin_half}"/>
        <w:szCs w:val="{half_pts}"/>
        <w:rtl/>
        <w:cs/>
        <w:lang w:val="en-US" w:bidi="ar-SA"/>
      </w:rPr>
    </w:rPrDefault>
    <w:pPrDefault>
      <w:pPr>
        <w:bidi/>
        <w:spacing w:after="120" w:line="360" w:lineRule="auto"/>
        <w:jc w:val="both"/>
      </w:pPr>
    </w:pPrDefault>
  </w:docDefaults>
  <w:style w:type="paragraph" w:default="1" w:styleId="Normal">
    <w:name w:val="Normal"/>
    <w:qFormat/>
    <w:pPr>
      <w:bidi/>
      <w:jc w:val="both"/>
    </w:pPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading1">
    <w:name w:val="heading 1"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr>
      <w:keepNext/>
      <w:bidi/>
      <w:spacing w:before="280" w:after="140" w:line="300" w:lineRule="auto"/>
      <w:jc w:val="center"/>
      <w:outlineLvl w:val="0"/>
    </w:pPr>
    <w:rPr>
      <w:b/><w:bCs/>
      <w:color w:val="1B365D"/>
      <w:sz w:val="{h1_half}"/><w:szCs w:val="{h1_half}"/>
      <w:rtl/><w:cs/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading2">
    <w:name w:val="heading 2"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr>
      <w:keepNext/>
      <w:bidi/>
      <w:spacing w:before="220" w:after="100" w:line="300" w:lineRule="auto"/>
      <w:jc w:val="start"/>
      <w:outlineLvl w:val="1"/>
    </w:pPr>
    <w:rPr>
      <w:b/><w:bCs/>
      <w:color w:val="1F4E79"/>
      <w:sz w:val="{h2_half}"/><w:szCs w:val="{h2_half}"/>
      <w:rtl/><w:cs/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading3">
    <w:name w:val="heading 3"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr>
      <w:keepNext/>
      <w:bidi/>
      <w:spacing w:before="160" w:after="80" w:line="300" w:lineRule="auto"/>
      <w:jc w:val="start"/>
      <w:outlineLvl w:val="2"/>
    </w:pPr>
    <w:rPr>
      <w:b/><w:bCs/>
      <w:color w:val="2B547E"/>
      <w:sz w:val="{h3_half}"/><w:szCs w:val="{h3_half}"/>
      <w:rtl/><w:cs/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="Heading4">
    <w:name w:val="heading 4"/>
    <w:basedOn w:val="Normal"/>
    <w:next w:val="Normal"/>
    <w:qFormat/>
    <w:pPr>
      <w:keepNext/>
      <w:bidi/>
      <w:spacing w:before="120" w:after="60" w:line="300" w:lineRule="auto"/>
      <w:jc w:val="start"/>
      <w:outlineLvl w:val="3"/>
    </w:pPr>
    <w:rPr>
      <w:b/><w:bCs/>
      <w:sz w:val="{half_pts}"/><w:szCs w:val="{half_pts}"/>
      <w:rtl/><w:cs/>
    </w:rPr>
  </w:style>
  <w:style w:type="paragraph" w:styleId="FootnoteText">
    <w:name w:val="footnote text"/>
    <w:basedOn w:val="Normal"/>
    <w:pPr>
      <w:bidi/>
      <w:spacing w:after="40" w:line="260" w:lineRule="auto"/>
      <w:jc w:val="both"/>
    </w:pPr>
    <w:rPr>
      <w:sz w:val="{fn_half}"/><w:szCs w:val="{fn_half}"/>
      <w:rtl/><w:cs/>
    </w:rPr>
  </w:style>
  <w:style w:type="character" w:styleId="FootnoteReference">
    <w:name w:val="footnote reference"/>
    <w:rPr>
      <w:vertAlign w:val="superscript"/>
    </w:rPr>
  </w:style>
</w:styles>
"""


def build_settings_xml() -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:settings xmlns:w="{W_NS}">
  <w:zoom w:percent="100"/>
  <w:defaultTabStop w:val="720"/>
  <w:themeFontLang w:val="en-US" w:bidi="ar-SA"/>
</w:settings>
"""


def build_footer_xml(font_ar: str, font_latin: str) -> str:
    return f"""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:ftr xmlns:w="{W_NS}">
  <w:p>
    <w:pPr>
      <w:bidi/>
      <w:jc w:val="center"/>
    </w:pPr>
    <w:fldSimple w:instr=" PAGE ">
      <w:r>
        <w:rPr>
          <w:rFonts w:ascii="{escape(font_latin)}" w:hAnsi="{escape(font_latin)}" w:cs="{escape(font_ar)}"/>
          <w:sz w:val="22"/><w:szCs w:val="26"/>
          <w:rtl/><w:cs/>
          <w:lang w:val="en-US" w:bidi="ar-SA"/>
        </w:rPr>
        <w:t>1</w:t>
      </w:r>
    </w:fldSimple>
  </w:p>
</w:ftr>
"""


def build_footnotes_xml(
    ordered_notes: List[Tuple[int, str]],
    font_ar: str,
    font_latin: str,
    size_pt: float,
) -> str:
    fn_size = max(11.0, size_pt - 3.0)
    entries = [
        '<w:footnote w:type="separator" w:id="-1">'
        '<w:p><w:pPr><w:bidi/><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
        "<w:r><w:separator/></w:r></w:p></w:footnote>",
        '<w:footnote w:type="continuationSeparator" w:id="0">'
        '<w:p><w:pPr><w:bidi/><w:spacing w:after="0" w:line="240" w:lineRule="auto"/></w:pPr>'
        "<w:r><w:continuationSeparator/></w:r></w:p></w:footnote>",
    ]
    for fid, text in ordered_notes:
        runs = build_runs_xml(text, font_ar, font_latin, fn_size, {})
        entries.append(
            f'<w:footnote w:id="{fid}">'
            '<w:p><w:pPr><w:pStyle w:val="FootnoteText"/><w:bidi/><w:jc w:val="both"/></w:pPr>'
            '<w:r><w:rPr><w:rStyle w:val="FootnoteReference"/><w:vertAlign w:val="superscript"/></w:rPr>'
            "<w:footnoteRef/></w:r>"
            '<w:r><w:rPr><w:rtl/><w:cs/></w:rPr><w:t xml:space="preserve"> </w:t></w:r>'
            f"{runs}</w:p></w:footnote>"
        )
    return (
        f'<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:footnotes xmlns:w="{W_NS}">{"".join(entries)}</w:footnotes>'
    )


def build_docx_from_markdown(
    md_path: Path,
    out_path: Path,
    font_ar: str = "Traditional Arabic",
    font_latin: str = "Times New Roman",
    size_pt: float = 16.0,
    margins_cm: Tuple[float, float, float, float] = (4.0, 3.0, 3.0, 3.0),
    numerals: str = "keep",
    first_line_indent_cm: float = 0.8,
) -> dict:
    """Create a complete academic RTL .docx from Markdown."""
    md_text = md_path.read_text(encoding="utf-8")
    blocks, footnotes = parse_markdown_document(md_text, numerals)

    # Assign sequential integer IDs (>=1) for referenced footnotes
    footnote_id_map: Dict[str, int] = {}
    ordered_notes: List[Tuple[int, str]] = []
    for k, v in footnotes.items():
        fid = len(ordered_notes) + 1
        footnote_id_map[k] = fid
        ordered_notes.append((fid, v))

    has_footnotes = len(ordered_notes) > 0
    indent_twips = cm_to_twips(first_line_indent_cm)

    body_xml_parts: List[str] = []
    heading_sizes = {1: size_pt + 4, 2: size_pt + 2, 3: size_pt + 1, 4: size_pt}
    heading_colors = {1: "1B365D", 2: "1F4E79", 3: "2B547E", 4: "222222"}

    for blk in blocks:
        btype = blk["type"]
        if btype == "heading":
            lvl = min(4, max(1, blk["level"]))
            body_xml_parts.append(
                build_paragraph_xml(
                    blk["text"],
                    font_ar=font_ar,
                    font_latin=font_latin,
                    size_pt=heading_sizes[lvl],
                    footnote_id_map=footnote_id_map,
                    style_id=f"Heading{lvl}",
                    jc="center" if lvl == 1 else "start",
                    space_before=280 if lvl == 1 else 200,
                    space_after=140 if lvl == 1 else 80,
                    line_spacing=300,
                    force_bold=True,
                    color_hex=heading_colors[lvl],
                    keep_next=True,
                )
            )
        elif btype == "quote":
            body_xml_parts.append(
                build_paragraph_xml(
                    blk["text"],
                    font_ar=font_ar,
                    font_latin=font_latin,
                    size_pt=max(13.0, size_pt - 1.0),
                    footnote_id_map=footnote_id_map,
                    jc="both",
                    space_before=120,
                    space_after=120,
                    line_spacing=320,
                    right_indent=560,
                    left_indent=420,
                    is_quote=True,
                )
            )
        elif btype == "list_item":
            body_xml_parts.append(
                build_paragraph_xml(
                    f"{blk['prefix']}{blk['text']}",
                    font_ar=font_ar,
                    font_latin=font_latin,
                    size_pt=size_pt,
                    footnote_id_map=footnote_id_map,
                    jc="both",
                    space_before=20,
                    space_after=60,
                    line_spacing=340,
                    right_indent=420,
                )
            )
        elif btype == "table":
            body_xml_parts.append(
                build_table_xml(blk["rows"], font_ar, font_latin, size_pt, footnote_id_map)
            )
            # Spacer paragraph after table
            body_xml_parts.append('<w:p><w:pPr><w:bidi/><w:spacing w:after="80"/></w:pPr></w:p>')
        else:
            # Academic paragraph: first-line indent unless it's a Keywords label line
            is_kw = blk["text"].startswith("**الكلمات المفتاحية") or blk["text"].startswith("الكلمات المفتاحية")
            body_xml_parts.append(
                build_paragraph_xml(
                    blk["text"],
                    font_ar=font_ar,
                    font_latin=font_latin,
                    size_pt=size_pt,
                    footnote_id_map=footnote_id_map,
                    jc="both",
                    space_before=0,
                    space_after=120,
                    line_spacing=360,
                    first_line_indent=0 if is_kw else indent_twips,
                )
            )

    r_cm, l_cm, t_cm, b_cm = margins_cm
    sect_pr = (
        "<w:sectPr>"
        '<w:footerReference w:type="default" r:id="rId2"/>'
        '<w:pgSz w:w="11906" w:h="16838"/>'
        f'<w:pgMar w:top="{cm_to_twips(t_cm)}" w:right="{cm_to_twips(r_cm)}" '
        f'w:bottom="{cm_to_twips(b_cm)}" w:left="{cm_to_twips(l_cm)}" '
        'w:header="708" w:footer="708" w:gutter="0"/>'
        "<w:bidi/>"
        "<w:rtlGutter/>"
        "</w:sectPr>"
    )

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:r="{R_NS}">'
        f'<w:body>{"".join(body_xml_parts)}{sect_pr}</w:body></w:document>'
    )

    content_types_overrides = [
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>',
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>',
        '<Override PartName="/word/settings.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.settings+xml"/>',
        '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>',
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>',
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>',
    ]
    doc_rels = [
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>',
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/settings" Target="settings.xml"/>',
    ]
    if has_footnotes:
        content_types_overrides.append(
            '<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/>'
        )
        doc_rels.append(
            '<Relationship Id="rId4" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/>'
        )

    content_types_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        f'{"".join(content_types_overrides)}</Types>'
    )

    root_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
        '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
        "</Relationships>"
    )

    doc_rels_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        f'{"".join(doc_rels)}</Relationships>'
    )

    now_iso = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    core_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties" '
        'xmlns:dc="http://purl.org/dc/elements/1.1/" '
        'xmlns:dcterms="http://purl.org/dc/terms/" '
        'xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
        "<dc:creator>kitabah-tarjamah</dc:creator>"
        f'<dcterms:created xsi:type="dcterms:W3CDTF">{now_iso}</dcterms:created>'
        f'<dcterms:modified xsi:type="dcterms:W3CDTF">{now_iso}</dcterms:modified>'
        "</cp:coreProperties>"
    )
    app_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties">'
        "<Application>kitabah-tarjamah RTL Builder</Application>"
        "</Properties>"
    )

    out_path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types_xml.encode("utf-8"))
        zf.writestr("_rels/.rels", root_rels_xml.encode("utf-8"))
        zf.writestr("word/_rels/document.xml.rels", doc_rels_xml.encode("utf-8"))
        zf.writestr("word/document.xml", document_xml.encode("utf-8"))
        zf.writestr("word/styles.xml", build_styles_xml(font_ar, font_latin, size_pt).encode("utf-8"))
        zf.writestr("word/settings.xml", build_settings_xml().encode("utf-8"))
        zf.writestr("word/footer1.xml", build_footer_xml(font_ar, font_latin).encode("utf-8"))
        if has_footnotes:
            zf.writestr(
                "word/footnotes.xml",
                build_footnotes_xml(ordered_notes, font_ar, font_latin, size_pt).encode("utf-8"),
            )
        zf.writestr("docProps/core.xml", core_xml.encode("utf-8"))
        zf.writestr("docProps/app.xml", app_xml.encode("utf-8"))

    return {
        "blocks": len(blocks),
        "footnotes": len(ordered_notes),
        "font": font_ar,
        "size_pt": size_pt,
    }


# ---------------------------------------------------------------------------
# Mode 2: 6-Layer OOXML RTL Hardener for ANY Existing .docx
# ---------------------------------------------------------------------------

def _q(tag: str) -> str:
    return f"{{{W_NS}}}{tag}"


def _ensure_child(parent: ET.Element, tag: str, insert_pos: Optional[int] = None) -> ET.Element:
    el = parent.find(f"w:{tag}", NS)
    if el is None:
        el = ET.Element(_q(tag))
        if insert_pos is not None:
            parent.insert(insert_pos, el)
        else:
            parent.append(el)
    return el


def _harden_p_and_runs(root: ET.Element, font_ar: str) -> Tuple[int, int]:
    p_count = 0
    r_count = 0
    for p in root.findall(".//w:p", NS):
        p_text = "".join(t.text for t in p.findall(".//w:t", NS) if t.text)
        if not ARABIC_RE.search(p_text):
            continue
        ppr = p.find("w:pPr", NS)
        if ppr is None:
            ppr = ET.Element(_q("pPr"))
            p.insert(0, ppr)
        if ppr.find("w:bidi", NS) is None:
            # Insert bidi before spacing/ind/jc if present to respect ECMA-376 order
            idx = len(ppr)
            for pos, child in enumerate(list(ppr)):
                if child.tag in (_q("spacing"), _q("ind"), _q("jc"), _q("rPr"), _q("sectPr")):
                    idx = pos
                    break
            ppr.insert(idx, ET.Element(_q("bidi")))
            p_count += 1
        # Convert physical left alignment into logical start alignment for RTL
        jc = ppr.find("w:jc", NS)
        if jc is not None and jc.attrib.get(_q("val")) == "left":
            jc.attrib[_q("val")] = "start"

        for r in p.findall("w:r", NS):
            r_text = "".join(t.text for t in r.findall("w:t", NS) if t.text)
            if not ARABIC_RE.search(r_text):
                continue
            rpr = r.find("w:rPr", NS)
            if rpr is None:
                rpr = ET.Element(_q("rPr"))
                r.insert(0, rpr)
            rfonts = rpr.find("w:rFonts", NS)
            if rfonts is None:
                rfonts = ET.Element(_q("rFonts"))
                rpr.insert(0, rfonts)
            if _q("cs") not in rfonts.attrib:
                rfonts.attrib[_q("cs")] = font_ar
            if rpr.find("w:rtl", NS) is None:
                lang = rpr.find("w:lang", NS)
                idx = list(rpr).index(lang) if lang is not None else len(rpr)
                rpr.insert(idx, ET.Element(_q("rtl")))
                r_count += 1
            lang = rpr.find("w:lang", NS)
            if lang is None:
                lang = ET.SubElement(rpr, _q("lang"))
            lang.attrib[_q("bidi")] = "ar-SA"
    return p_count, r_count


def harden_existing_docx(in_path: Path, out_path: Path, font_ar: str = "Traditional Arabic") -> dict:
    """Inject all 6 Microsoft Word OOXML RTL layers into an existing .docx."""
    stats = {"settings_fixed": False, "styles_fixed": False, "paragraphs_fixed": 0, "runs_fixed": 0, "tables_fixed": 0, "sections_fixed": 0, "footnotes_fixed": 0}
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(in_path, "r") as zin, zipfile.ZipFile(out_path, "w", compression=zipfile.ZIP_DEFLATED) as zout:
        names = zin.namelist()
        for item in zin.infolist():
            raw = zin.read(item.filename)

            # Layer 1: word/settings.xml -> <w:themeFontLang w:bidi="ar-SA"/>
            if item.filename == "word/settings.xml":
                root = ET.fromstring(raw)
                tfl = _ensure_child(root, "themeFontLang")
                if _q("val") not in tfl.attrib:
                    tfl.attrib[_q("val")] = "en-US"
                tfl.attrib[_q("bidi")] = "ar-SA"
                stats["settings_fixed"] = True
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            # Layer 2: word/styles.xml -> docDefaults bidi + lang
            elif item.filename == "word/styles.xml":
                root = ET.fromstring(raw)
                dd = _ensure_child(root, "docDefaults", insert_pos=0)
                rprd = _ensure_child(dd, "rPrDefault")
                rpr = _ensure_child(rprd, "rPr")
                rfonts = _ensure_child(rpr, "rFonts", insert_pos=0)
                if _q("cs") not in rfonts.attrib:
                    rfonts.attrib[_q("cs")] = font_ar
                lang = _ensure_child(rpr, "lang")
                lang.attrib[_q("bidi")] = "ar-SA"

                pprd = _ensure_child(dd, "pPrDefault")
                ppr = _ensure_child(pprd, "pPr")
                if ppr.find("w:bidi", NS) is None:
                    ppr.insert(0, ET.Element(_q("bidi")))
                stats["styles_fixed"] = True
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            # Layers 3, 4, 5: word/document.xml -> paragraphs/runs + tables + sections
            elif item.filename == "word/document.xml":
                root = ET.fromstring(raw)
                pc, rc = _harden_p_and_runs(root, font_ar)
                stats["paragraphs_fixed"] += pc
                stats["runs_fixed"] += rc

                # Layer 4: Tables (<w:bidiVisual/>)
                for tbl in root.findall(".//w:tbl", NS):
                    tblpr = tbl.find("w:tblPr", NS)
                    if tblpr is None:
                        tblpr = ET.Element(_q("tblPr"))
                        tbl.insert(0, tblpr)
                    if tblpr.find("w:bidiVisual", NS) is None:
                        idx = 0
                        for pos, ch in enumerate(list(tblpr)):
                            if ch.tag in (_q("tblStyle"), _q("tblpPr"), _q("tblOverlap")):
                                idx = pos + 1
                        tblpr.insert(idx, ET.Element(_q("bidiVisual")))
                        stats["tables_fixed"] += 1

                # Layer 5: Sections (<w:bidi/> + <w:rtlGutter/>)
                for sect in root.findall(".//w:sectPr", NS):
                    if sect.find("w:bidi", NS) is None:
                        ET.SubElement(sect, _q("bidi"))
                        stats["sections_fixed"] += 1
                    if sect.find("w:rtlGutter", NS) is None:
                        ET.SubElement(sect, _q("rtlGutter"))

                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            # Layer 6: word/footnotes.xml -> RTL footnotes
            elif item.filename == "word/footnotes.xml":
                root = ET.fromstring(raw)
                fpc, _ = _harden_p_and_runs(root, font_ar)
                stats["footnotes_fixed"] += fpc
                raw = ET.tostring(root, encoding="utf-8", xml_declaration=True)

            zout.writestr(item, raw)

        # If settings.xml didn't exist at all, inject one
        if "word/settings.xml" not in names:
            zout.writestr("word/settings.xml", build_settings_xml().encode("utf-8"))
            stats["settings_fixed"] = True

    return stats


def parse_margins(val: str) -> Tuple[float, float, float, float]:
    parts = [float(x.strip()) for x in val.split(",")]
    if len(parts) != 4:
        raise ValueError("Format --margins harus 4 angka dalam cm: kanan,kiri,atas,bawah (mis. 4,3,3,3)")
    return parts[0], parts[1], parts[2], parts[3]


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Bangun dokumen Word (.docx) RTL akademik Arab dari Markdown atau perkuat RTL .docx yang ada."
    )
    mode_grp = parser.add_mutually_exclusive_group(required=True)
    mode_grp.add_argument(
        "--from-md",
        nargs=2,
        metavar=("INPUT_MD", "OUTPUT_DOCX"),
        help="Buat file .docx RTL akademik dari file Markdown Arab",
    )
    mode_grp.add_argument(
        "--harden",
        nargs=2,
        metavar=("INPUT_DOCX", "OUTPUT_DOCX"),
        help="Perkuat 6 lapisan OOXML RTL pada file .docx yang sudah ada",
    )
    parser.add_argument(
        "--font",
        default="Traditional Arabic",
        help='Font Arab utama (default: "Traditional Arabic"; opsi lain: "Sakkal Majalla", "Amiri", "Simplified Arabic")',
    )
    parser.add_argument("--latin-font", default="Times New Roman", help='Font Latin untuk sitasi/kode (default: "Times New Roman")')
    parser.add_argument("--size", type=float, default=16.0, help="Ukuran font Arab dalam pt (default: 16)")
    parser.add_argument(
        "--margins",
        default="4,3,3,3",
        help="Margin halaman A4 dalam cm (kanan/jilid,kiri,atas,bawah) — default: 4,3,3,3",
    )
    parser.add_argument(
        "--numerals",
        choices=["keep", "western", "eastern"],
        default="keep",
        help="Normalisasi sistem angka saat --from-md (default: keep)",
    )
    parser.add_argument(
        "--indent",
        type=float,
        default=0.8,
        help="Indentasi baris pertama paragraf dalam cm (default: 0.8; isi 0 untuk tanpa indent)",
    )
    args = parser.parse_args()

    if args.from_md:
        in_p, out_p = Path(args.from_md[0]), Path(args.from_md[1])
        if not in_p.exists():
            print(f"Error: File Markdown tidak ditemukan: {in_p}", file=sys.stderr)
            return 2
        margins = parse_margins(args.margins)
        info = build_docx_from_markdown(
            in_p,
            out_p,
            font_ar=args.font,
            font_latin=args.latin_font,
            size_pt=args.size,
            margins_cm=margins,
            numerals=args.numerals,
            first_line_indent_cm=args.indent,
        )
        print(
            f"Berhasil membuat DOCX RTL akademik -> {out_p} "
            f"({info['blocks']} blok, {info['footnotes']} catatan kaki, font: {info['font']} {info['size_pt']}pt)"
        )
        return 0

    in_p, out_p = Path(args.harden[0]), Path(args.harden[1])
    if not in_p.exists():
        print(f"Error: File DOCX tidak ditemukan: {in_p}", file=sys.stderr)
        return 2
    st = harden_existing_docx(in_p, out_p, font_ar=args.font)
    print(
        f"RTL Hardening selesai -> {out_p} | "
        f"settings={st['settings_fixed']}, styles={st['styles_fixed']}, "
        f"paragraf+{st['paragraphs_fixed']}, run+{st['runs_fixed']}, "
        f"tabel+{st['tables_fixed']}, section+{st['sections_fixed']}, footnote+{st['footnotes_fixed']}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
