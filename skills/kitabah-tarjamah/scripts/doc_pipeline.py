#!/usr/bin/env python3
"""
doc_pipeline.py — Pipeline Dokumen Panjang untuk Skripsi, Tesis, & Disertasi Utuh.

Terinspirasi dari qalam/chunk.py & qalam/tm.py (MIT), disesuaikan khusus untuk
karya tulis ilmiah Indonesia -> Arab. 100% Python standard library (zero pip).

Fitur utama:
1. Resumable Chunking (`chunk`): memotong naskah panjang di batas heading/paragraf
   tanpa pernah membelah tabel Markdown, blockquote, atau blok kode, dilengkapi
   `manifest.json` + sha256 per chunk.
2. Tracking & Resume (`plan` / `record`): melacak chunk mana yang `pending`, `done`,
   `stale` (sumber berubah), atau `review` agar terjemahan 100+ halaman tidak perlu
   diulang dari awal.
3. Strict Merge (`merge --strict`): menggabungkan `output_chunkNNNN.md` secara urut
   dan menolak keluar sukses bila ada chunk yang hilang atau kosong.
4. Translation Memory (`tm-learn` / `tm-lookup`): menyimpan pasangan paragraf/kalimat
   yang telah disetujui ke `tm.json` agar definisi & rumusan lintas bab 100% konsisten.

Penggunaan:
    python3 doc_pipeline.py chunk tesis-id.md --out-dir work/
    python3 doc_pipeline.py plan work/
    python3 doc_pipeline.py record work/ chunk0001 --status done
    python3 doc_pipeline.py merge work/ --out tesis-ar.md --strict
    python3 doc_pipeline.py tm-learn tm.json bab1-id.md bab1-ar.md
    python3 doc_pipeline.py tm-lookup tm.json bab3-id.md
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Dict, List, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

FENCE_RE = re.compile(r"^(```|~~~)")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.+)$")
BLANK_RE = re.compile(r"^\s*$")
SENTENCE_SPLIT_RE = re.compile(r"(?<=[.!?؟])\s+(?=\S)")
TASHKIL_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def normalize_tm_key(text: str) -> str:
    t = TASHKIL_RE.sub("", text).lower().strip()
    t = re.sub(r"[^\w\s\u0621-\u064A]", "", t)
    return re.sub(r"\s+", " ", t).strip()


# ---------------------------------------------------------------------------
# 1. Structure-Safe Chunking
# ---------------------------------------------------------------------------

def classify_lines(lines: List[str]) -> Tuple[List[bool], List[bool], List[bool], List[Tuple[str, ...]]]:
    in_fence = False
    fence_marker = ""
    heading_stack: List[Tuple[int, str]] = []
    fence_flags: List[bool] = []
    table_flags: List[bool] = []
    quote_flags: List[bool] = []
    heading_paths: List[Tuple[str, ...]] = []

    for line in lines:
        fm = FENCE_RE.match(line.strip())
        if fm:
            if not in_fence:
                in_fence = True
                fence_marker = fm.group(1)
            elif line.strip().startswith(fence_marker):
                fence_flags.append(True)
                table_flags.append(False)
                quote_flags.append(False)
                heading_paths.append(tuple(h[1] for h in heading_stack))
                in_fence = False
                continue
            fence_flags.append(True)
            table_flags.append(False)
            quote_flags.append(False)
            heading_paths.append(tuple(h[1] for h in heading_stack))
            continue

        if in_fence:
            fence_flags.append(True)
            table_flags.append(False)
            quote_flags.append(False)
            heading_paths.append(tuple(h[1] for h in heading_stack))
            continue

        hm = HEADING_RE.match(line.strip())
        if hm:
            lvl = len(hm.group(1))
            title = hm.group(2).strip()
            heading_stack = [h for h in heading_stack if h[0] < lvl] + [(lvl, title)]

        fence_flags.append(False)
        table_flags.append(line.lstrip().startswith("|"))
        quote_flags.append(line.lstrip().startswith(">"))
        heading_paths.append(tuple(h[1] for h in heading_stack))

    return fence_flags, table_flags, quote_flags, heading_paths


def legal_split_points(lines: List[str], fence: List[bool], table: List[bool], quote: List[bool]) -> List[int]:
    """Return 0-based line indices where a chunk may safely start (never mid-table/code/quote)."""
    pts = [0]
    for i in range(1, len(lines)):
        if fence[i] or fence[i - 1]:
            continue
        if table[i] and table[i - 1]:
            continue
        if quote[i] and quote[i - 1]:
            continue
        if BLANK_RE.match(lines[i - 1]) and not BLANK_RE.match(lines[i]):
            pts.append(i)
        elif HEADING_RE.match(lines[i].strip()):
            pts.append(i)
    return sorted(set(pts))


def split_document(text: str, target_chars: int = 5000, max_chars: int = 10000) -> List[dict]:
    if target_chars < 300:
        raise ValueError("target_chars minimal 300.")
    if max_chars < target_chars:
        raise ValueError("max_chars harus >= target_chars.")

    lines = text.splitlines()
    if not lines:
        return []

    fence, table, quote, paths = classify_lines(lines)
    pts = legal_split_points(lines, fence, table, quote)

    chunks: List[dict] = []
    start = 0
    n = len(lines)
    while start < n:
        # Advance to target/max budget
        cursor = start
        chars = 0
        target_end = None
        max_end = None
        while cursor < n:
            chars += len(lines[cursor]) + 1
            if target_end is None and chars >= target_chars:
                target_end = cursor + 1
            if chars > max_chars and cursor > start:
                max_end = cursor
                break
            cursor += 1
        if max_end is None:
            cut = n
        else:
            # Prefer a split point close to target_chars, falling back up to max_end
            prefer = [p for p in pts if start < p <= max_end]
            if prefer:
                # Prefer heading split near target_chars if available
                heading_cands = [p for p in prefer if HEADING_RE.match(lines[p].strip()) and p >= (target_end or start) * 0.6]
                if heading_cands:
                    cut = heading_cands[-1]
                else:
                    near_target = [p for p in prefer if target_end is None or p <= target_end + 10]
                    cut = near_target[-1] if near_target else prefer[-1]
            else:
                forward = [p for p in pts if p > max_end]
                cut = forward[0] if forward else n

        body = "\n".join(lines[start:cut]).strip("\n")
        if body.strip():
            idx = len(chunks) + 1
            cid = f"chunk{idx:04d}"
            chunks.append(
                {
                    "id": cid,
                    "file": f"{cid}.md",
                    "output_file": f"output_{cid}.md",
                    "start_line": start + 1,
                    "end_line": cut,
                    "chars": len(body),
                    "sha256": sha256_text(body),
                    "heading_path": list(paths[start]),
                    "has_table": any(table[start:cut]),
                    "has_code": any(fence[start:cut]),
                    "has_footnotes": bool(re.search(r"\[\^[^\]]+\]", body)),
                    "text": body,
                }
            )
        start = cut
    return chunks


def cmd_chunk(args: argparse.Namespace) -> int:
    src_path = Path(args.source)
    if not src_path.exists():
        print(f"Error: File sumber tidak ditemukan: {src_path}", file=sys.stderr)
        return 2
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    text = src_path.read_text(encoding="utf-8")
    chunks = split_document(text, target_chars=args.target_chars, max_chars=args.max_chars)

    manifest_chunks = []
    for ch in chunks:
        (out_dir / ch["file"]).write_text(ch["text"] + "\n", encoding="utf-8")
        meta = {k: v for k, v in ch.items() if k != "text"}
        manifest_chunks.append(meta)

    manifest = {
        "version": 1,
        "source": str(src_path),
        "source_sha256": sha256_text(text),
        "target_chars": args.target_chars,
        "max_chars": args.max_chars,
        "created_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "chunks": manifest_chunks,
    }
    (out_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Berhasil memecah {src_path} menjadi {len(chunks)} chunk di {out_dir}/")
    for meta in manifest_chunks:
        flags = []
        if meta["has_table"]:
            flags.append("tabel")
        if meta["has_footnotes"]:
            flags.append("footnote")
        if meta["has_code"]:
            flags.append("kode")
        fstr = f" [{', '.join(flags)}]" if flags else ""
        hpath = " › ".join(meta["heading_path"]) or "(awal dokumen)"
        print(f"  - {meta['id']}  baris {meta['start_line']}-{meta['end_line']}  ({meta['chars']} kar){fstr}  {hpath}")
    return 0


# ---------------------------------------------------------------------------
# 2. Resumable State Tracking (`plan` & `record`)
# ---------------------------------------------------------------------------

def load_manifest_and_state(work_dir: Path) -> Tuple[dict, dict]:
    mpath = work_dir / "manifest.json"
    if not mpath.exists():
        raise FileNotFoundError(f"manifest.json tidak ditemukan di {work_dir}. Jalankan 'chunk' terlebih dulu.")
    manifest = json.loads(mpath.read_text(encoding="utf-8"))
    spath = work_dir / "state.json"
    state = json.loads(spath.read_text(encoding="utf-8")) if spath.exists() else {"chunks": {}}
    return manifest, state


def cmd_plan(args: argparse.Namespace) -> int:
    work_dir = Path(args.work_dir)
    manifest, state = load_manifest_and_state(work_dir)
    recorded = state.get("chunks", {})

    summary = {"done": [], "stale": [], "review": [], "pending": [], "ready_to_record": []}
    for ch in manifest["chunks"]:
        cid = ch["id"]
        out_exists = (work_dir / ch["output_file"]).exists()
        rec = recorded.get(cid)
        if rec and rec.get("sha256") == ch["sha256"] and rec.get("status") == "done" and out_exists:
            summary["done"].append(cid)
        elif rec and rec.get("status") == "review":
            summary["review"].append(cid)
        elif rec and rec.get("sha256") != ch["sha256"]:
            summary["stale"].append(cid)
        elif out_exists:
            summary["ready_to_record"].append(cid)
        else:
            summary["pending"].append(cid)

    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
        return 0

    total = len(manifest["chunks"])
    print("=" * 72)
    print(f"RENCANA & PROGRES TERJEMAHAN — {work_dir} ({total} chunk)")
    print("=" * 72)
    print(f"Selesai (done)        : {len(summary['done'])}  {summary['done']}")
    print(f"Siap dicatat          : {len(summary['ready_to_record'])}  {summary['ready_to_record']}")
    print(f"Perlu review          : {len(summary['review'])}  {summary['review']}")
    print(f"Sumber berubah (stale): {len(summary['stale'])}  {summary['stale']}")
    print(f"Belum dikerjakan      : {len(summary['pending'])}  {summary['pending']}")
    print("=" * 72)
    return 0


def cmd_record(args: argparse.Namespace) -> int:
    work_dir = Path(args.work_dir)
    manifest, state = load_manifest_and_state(work_dir)
    by_id = {c["id"]: c for c in manifest["chunks"]}

    for cid in args.chunk_ids:
        if cid not in by_id:
            print(f"Error: chunk '{cid}' tidak terdaftar di manifest.json", file=sys.stderr)
            return 2
        ch = by_id[cid]
        out_path = work_dir / ch["output_file"]
        if args.status == "done" and not out_path.exists():
            print(f"Error: {out_path} belum ada. Tulis terjemahan dulu sebelum mencatat status 'done'.", file=sys.stderr)
            return 1
        state.setdefault("chunks", {})[cid] = {
            "status": args.status,
            "sha256": ch["sha256"],
            "output_sha256": sha256_text(out_path.read_text(encoding="utf-8")) if out_path.exists() else "",
            "note": args.note,
            "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        }
        print(f"Tercatat: {cid} -> status={args.status}" + (f" ({args.note})" if args.note else ""))

    (work_dir / "state.json").write_text(json.dumps(state, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


# ---------------------------------------------------------------------------
# 3. Strict Merge
# ---------------------------------------------------------------------------

def cmd_merge(args: argparse.Namespace) -> int:
    work_dir = Path(args.work_dir)
    manifest, _ = load_manifest_and_state(work_dir)

    parts: List[str] = []
    missing: List[str] = []
    blank: List[str] = []

    for ch in manifest["chunks"]:
        out_p = work_dir / ch["output_file"]
        if not out_p.exists():
            missing.append(ch["id"])
            continue
        body = out_p.read_text(encoding="utf-8").strip("\n")
        if not body.strip():
            blank.append(ch["id"])
            continue
        parts.append(body)

    if (missing or blank) and args.strict:
        if missing:
            print(f"ERROR (--strict): Chunk belum diterjemahkan: {', '.join(missing)}", file=sys.stderr)
        if blank:
            print(f"ERROR (--strict): Output chunk kosong: {', '.join(blank)}", file=sys.stderr)
        return 1

    if not parts:
        print("Error: Tidak ada output chunk yang bisa digabung.", file=sys.stderr)
        return 1

    out_file = Path(args.out)
    out_file.parent.mkdir(parents=True, exist_ok=True)
    out_file.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    warn_str = ""
    if missing:
        warn_str += f" | PERINGATAN hilang: {', '.join(missing)}"
    if blank:
        warn_str += f" | PERINGATAN kosong: {', '.join(blank)}"
    print(f"Berhasil menggabung {len(parts)}/{len(manifest['chunks'])} chunk -> {out_file}{warn_str}")
    return 0


# ---------------------------------------------------------------------------
# 4. Translation Memory (`tm-learn` & `tm-lookup`)
# ---------------------------------------------------------------------------

def load_tm(path: Path) -> Dict[str, dict]:
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {e["key"]: e for e in data.get("entries", [])}


def save_tm(path: Path, entries: Dict[str, dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "count": len(entries),
        "entries": list(entries.values()),
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def extract_prose_blocks(text: str) -> List[str]:
    blocks = []
    for blk in re.split(r"\n\s*\n", text):
        b = blk.strip()
        if not b or b.startswith(("|", "```", "[^", "---")):
            continue
        blocks.append(b)
    return blocks


def cmd_tm_learn(args: argparse.Namespace) -> int:
    tm_path = Path(args.tm)
    src_blocks = extract_prose_blocks(Path(args.source).read_text(encoding="utf-8"))
    tgt_blocks = extract_prose_blocks(Path(args.target).read_text(encoding="utf-8"))
    if len(src_blocks) != len(tgt_blocks):
        print(
            f"Error: Jumlah blok/paragraf berbeda (sumber={len(src_blocks)}, target={len(tgt_blocks)}). "
            "Samakan penyelarasan paragraf sebelum menyimpan ke Translation Memory.",
            file=sys.stderr,
        )
        return 1

    entries = load_tm(tm_path)
    added = 0
    for sb, tb in zip(src_blocks, tgt_blocks):
        # Learn full paragraph + matching sentences when sentence counts match
        if len(sb) >= 25 and len(tb) >= 12:
            key = sha256_text(normalize_tm_key(sb))[:24]
            entries[key] = {"key": key, "source": sb, "target": tb, "granularity": "paragraph"}
            added += 1
            src_sents = [s.strip() for s in SENTENCE_SPLIT_RE.split(sb) if len(s.strip()) >= 25]
            tgt_sents = [s.strip() for s in SENTENCE_SPLIT_RE.split(tb) if len(s.strip()) >= 12]
            if len(src_sents) == len(tgt_sents) and len(src_sents) > 1:
                for ss, ts in zip(src_sents, tgt_sents):
                    skey = sha256_text(normalize_tm_key(ss))[:24]
                    entries[skey] = {"key": skey, "source": ss, "target": ts, "granularity": "sentence"}
                    added += 1

    save_tm(tm_path, entries)
    print(f"Translation Memory diperbarui -> {tm_path} (+{added} entri dipelajari, total {len(entries)} entri).")
    return 0


def cmd_tm_lookup(args: argparse.Namespace) -> int:
    tm_path = Path(args.tm)
    entries = load_tm(tm_path)
    if not entries:
        print(f"Translation Memory kosong atau belum dibuat: {tm_path}")
        return 0

    src_text = Path(args.source).read_text(encoding="utf-8")
    hits = []
    seen_keys = set()
    for blk in extract_prose_blocks(src_text):
        key = sha256_text(normalize_tm_key(blk))[:24]
        if key in entries and key not in seen_keys:
            hits.append(entries[key])
            seen_keys.add(key)
            continue
        for sent in SENTENCE_SPLIT_RE.split(blk):
            skey = sha256_text(normalize_tm_key(sent.strip()))[:24]
            if skey in entries and skey not in seen_keys:
                hits.append(entries[skey])
                seen_keys.add(skey)

    print(f"# Kecocokan Translation Memory ({len(hits)} temuan) — {args.source}")
    if not hits:
        print("_Tidak ada kalimat/paragraf identik yang tersimpan di TM._")
    else:
        for idx, h in enumerate(hits, start=1):
            print(f"\n### TM #{idx} ({h['granularity']})")
            print(f"- **Sumber (ID):** {h['source']}")
            print(f"- **Terjemahan Disetujui (AR):** {h['target']}")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Pipeline dokumen panjang (chunk, plan, record, merge, TM) untuk skripsi/tesis/disertasi.")
    sub = parser.add_subparsers(dest="command", required=True)

    p_ch = sub.add_parser("chunk", help="Pecah dokumen Markdown panjang ke chunk aman struktur + manifest.json")
    p_ch.add_argument("source", help="File sumber Markdown Indonesia")
    p_ch.add_argument("--out-dir", required=True, help="Direktori kerja chunk (mis. work/)")
    p_ch.add_argument("--target-chars", type=int, default=5000, help="Target karakter per chunk (default: 5000)")
    p_ch.add_argument("--max-chars", type=int, default=10000, help="Batas maksimum karakter per chunk (default: 10000)")
    p_ch.set_defaults(func=cmd_chunk)

    p_pl = sub.add_parser("plan", help="Tampilkan progres & daftar chunk yang perlu diterjemahkan")
    p_pl.add_argument("work_dir", help="Direktori kerja chunk")
    p_pl.add_argument("--json", action="store_true", help="Format JSON")
    p_pl.set_defaults(func=cmd_plan)

    p_rc = sub.add_parser("record", help="Catat status chunk setelah lulus audit")
    p_rc.add_argument("work_dir", help="Direktori kerja chunk")
    p_rc.add_argument("chunk_ids", nargs="+", help="ID chunk (mis. chunk0001 chunk0002)")
    p_rc.add_argument("--status", choices=["done", "review"], default="done", help="Status chunk (default: done)")
    p_rc.add_argument("--note", default="", help="Catatan opsional")
    p_rc.set_defaults(func=cmd_record)

    p_mg = sub.add_parser("merge", help="Gabungkan seluruh output_chunkNNNN.md menjadi satu dokumen utuh")
    p_mg.add_argument("work_dir", help="Direktori kerja chunk")
    p_mg.add_argument("--out", required=True, help="Path file Markdown Arab gabungan")
    p_mg.add_argument("--strict", action="store_true", help="Gagal (exit 1) bila ada chunk hilang atau kosong")
    p_mg.set_defaults(func=cmd_merge)

    p_tl = sub.add_parser("tm-learn", help="Simpan pasangan paragraf/kalimat yang disetujui ke Translation Memory")
    p_tl.add_argument("tm", help="Path file tm.json")
    p_tl.add_argument("source", help="File sumber Indonesia")
    p_tl.add_argument("target", help="File terjemahan Arab yang sudah disetujui")
    p_tl.set_defaults(func=cmd_tm_learn)

    p_tk = sub.add_parser("tm-lookup", help="Cari kalimat/paragraf yang sudah ada terjemahannya di TM")
    p_tk.add_argument("tm", help="Path file tm.json")
    p_tk.add_argument("source", help="File sumber Indonesia bab baru")
    p_tk.set_defaults(func=cmd_tm_lookup)

    args = parser.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
