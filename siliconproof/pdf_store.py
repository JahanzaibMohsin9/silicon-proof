"""PDF page extraction, token accounting, PNG rendering, and verbatim quote grounding."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import pypdfium2 as pdfium
import tiktoken

from .config import PDF_DIR

_ENC = tiktoken.get_encoding("o200k_base")


def normalize_text(s: str) -> str:
    """Normalize PDF line breaks, hyphenation, smart punctuation, and whitespace."""
    s = s.replace("\u00ad", "")
    s = re.sub(r"(\w)-\s*\n\s*(\w)", r"\1\2", s)
    s = s.replace("\u2018", "'").replace("\u2019", "'")
    s = s.replace("\u201c", '"').replace("\u201d", '"')
    s = s.replace("\u2013", "-").replace("\u2014", "-")
    s = s.replace("\xa0", " ")
    return re.sub(r"\s+", " ", s).strip()


def compact_alnum(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", normalize_text(s).lower())


def extract_pdf_pages(pdf_path: Path, cache_dir: Path | None = None) -> List[dict]:
    """Extract 1-indexed page records {page, text, tokens} and cache to JSON."""
    cache_dir = cache_dir or (PDF_DIR / "cache")
    cache_dir.mkdir(parents=True, exist_ok=True)
    cache_file = cache_dir / f"{pdf_path.stem}.pages.json"
    if cache_file.is_file() and cache_file.stat().st_mtime >= pdf_path.stat().st_mtime:
        return json.loads(cache_file.read_text("utf8"))

    doc = pdfium.PdfDocument(str(pdf_path))
    pages: List[dict] = []
    try:
        for idx in range(len(doc)):
            page = doc[idx]
            tp = page.get_textpage()
            raw = tp.get_text_range() or ""
            tp.close()
            page.close()
            # Preserve readable line structure while stripping control chars
            cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", raw)
            toks = len(_ENC.encode(cleaned))
            pages.append({"page": idx + 1, "text": cleaned, "tokens": toks})
    finally:
        doc.close()

    cache_file.write_text(json.dumps(pages, ensure_ascii=False), encoding="utf8")
    return pages


def _find_quote_rects(tp, quote: str) -> List[Tuple[float, float, float, float]]:
    """Locate PDF coordinate rectangles (left, bottom, right, top) for a quote."""
    if not quote or len(quote.strip()) < 6:
        return []

    raw_text = tp.get_text_range() or ""
    if not raw_text:
        return []

    # Build normalized map from each non-space character in raw_text back to raw_text index
    raw_idx_map: List[int] = []
    compact_chars: List[str] = []
    for i, ch in enumerate(raw_text):
        if ch.isalnum():
            compact_chars.append(ch.lower())
            raw_idx_map.append(i)
    page_compact = "".join(compact_chars)

    # Try full compact quote first, then fallback to overlapping chunks
    q_compact = compact_alnum(quote)
    spans: List[Tuple[int, int]] = []
    pos = page_compact.find(q_compact) if len(q_compact) >= 12 else -1
    if pos >= 0:
        spans.append((raw_idx_map[pos], raw_idx_map[pos + len(q_compact) - 1]))
    else:
        words = [w for w in normalize_text(quote).split(" ") if len(compact_alnum(w)) >= 2]
        for win in (min(10, len(words)), min(6, len(words)), min(4, len(words))):
            if win < 3:
                continue
            for start in range(0, max(1, len(words) - win + 1), max(1, win // 2)):
                sub = compact_alnum(" ".join(words[start : start + win]))
                if len(sub) < 12:
                    continue
                p2 = page_compact.find(sub)
                if p2 >= 0:
                    spans.append((raw_idx_map[p2], raw_idx_map[p2 + len(sub) - 1]))
            if spans:
                break

    if not spans:
        return []

    rects: List[Tuple[float, float, float, float]] = []
    for s_idx, e_idx in spans:
        count = e_idx - s_idx + 1
        try:
            n_rects = tp.count_rects(s_idx, count)
            for r_i in range(n_rects):
                r = tp.get_rect(r_i)
                if r and r[2] > r[0] and r[3] > r[1]:
                    rects.append((float(r[0]), float(r[1]), float(r[2]), float(r[3])))
        except Exception:
            continue
    return rects


def render_page_png(
    pdf_path: Path,
    page_num: int,
    out_path: Path,
    scale: float = 2.0,
    highlight_quote: Optional[str] = None,
) -> Path:
    """Render a 1-indexed PDF page to PNG, optionally visually highlighting a verbatim passage."""
    from PIL import Image, ImageDraw

    out_path.parent.mkdir(parents=True, exist_ok=True)
    doc = pdfium.PdfDocument(str(pdf_path))
    try:
        if page_num < 1 or page_num > len(doc):
            raise ValueError(f"Page {page_num} out of range 1..{len(doc)} in {pdf_path.name}")
        page = doc[page_num - 1]
        page_h = float(page.get_height())
        rects: List[Tuple[float, float, float, float]] = []
        if highlight_quote:
            tp = page.get_textpage()
            try:
                rects = _find_quote_rects(tp, highlight_quote)
            finally:
                tp.close()

        bitmap = page.render(scale=scale)
        pil_img = bitmap.to_pil().convert("RGBA")

        if rects:
            # Merge adjacent/subscript boxes on the same text line for clean highlighter bands
            rects_sorted = sorted(rects, key=lambda r: (-(r[1] + r[3]) / 2.0, r[0]))
            merged: List[List[float]] = []
            for l, b, r, t in rects_sorted:
                ymid = (b + t) / 2.0
                if merged and abs(((merged[-1][1] + merged[-1][3]) / 2.0) - ymid) < 7.0 and l <= merged[-1][2] + 18.0:
                    merged[-1][0] = min(merged[-1][0], l)
                    merged[-1][1] = min(merged[-1][1], b)
                    merged[-1][2] = max(merged[-1][2], r)
                    merged[-1][3] = max(merged[-1][3], t)
                else:
                    merged.append([l, b, r, t])

            overlay = Image.new("RGBA", pil_img.size, (0, 0, 0, 0))
            draw = ImageDraw.Draw(overlay, "RGBA")
            pad = max(3.0, 2.0 * scale)
            for left, bottom, right, top in merged:
                x0 = max(0.0, left * scale - pad)
                y0 = max(0.0, (page_h - top) * scale - pad * 0.6)
                x1 = min(float(pil_img.width - 1), right * scale + pad)
                y1 = min(float(pil_img.height - 1), (page_h - bottom) * scale + pad * 0.6)
                draw.rounded_rectangle(
                    [x0, y0, x1, y1],
                    radius=4,
                    fill=(250, 204, 21, 92),
                    outline=(217, 119, 6, 225),
                    width=max(2, int(round(scale))),
                )
            # Draw a subtle left margin callout bar spanning all highlighted lines
            min_y = max(0.0, min((page_h - r[3]) * scale for r in merged) - pad)
            max_y = min(float(pil_img.height - 1), max((page_h - r[1]) * scale for r in merged) + pad)
            bar_x = max(8.0, min(r[0] * scale for r in merged) - 14.0 * scale)
            draw.rectangle(
                [bar_x, min_y, bar_x + 4.0 * scale, max_y],
                fill=(217, 119, 6, 240),
            )
            pil_img = Image.alpha_composite(pil_img, overlay)

        pil_img.convert("RGB").save(str(out_path), format="PNG", optimize=True)
        page.close()
    finally:
        doc.close()
    return out_path


def verify_quote_in_pages(
    pages: List[dict],
    quote: str,
    cited_page: Optional[int] = None,
    min_words: int = 4,
) -> dict:
    """Verify whether `quote` appears verbatim (after PDF normalization) on `cited_page`."""
    norm_q = normalize_text(quote)
    words = [w for w in norm_q.split(" ") if w]
    if len(words) < min_words and len(compact_alnum(quote)) < 20:
        return {
            "status": "too_short",
            "cited_page": cited_page,
            "matched_page": None,
            "exact_on_cited": False,
        }

    q_lower = norm_q.lower()
    q_compact = compact_alnum(quote)
    page_map: Dict[int, str] = {p["page"]: p["text"] for p in pages}

    def page_matches(text: str) -> bool:
        if q_lower in normalize_text(text).lower():
            return True
        if len(q_compact) >= 24 and q_compact in compact_alnum(text):
            return True
        return False

    if cited_page is not None and cited_page in page_map:
        if page_matches(page_map[cited_page]):
            return {
                "status": "verified",
                "cited_page": cited_page,
                "matched_page": cited_page,
                "exact_on_cited": True,
            }

    # Search full document to classify wrong_page vs not_found
    matches: List[int] = [p["page"] for p in pages if page_matches(p["text"])]
    if matches:
        return {
            "status": "wrong_page" if cited_page is not None else "located",
            "cited_page": cited_page,
            "matched_page": matches[0],
            "all_matched_pages": matches[:10],
            "exact_on_cited": False,
        }
    return {
        "status": "not_found",
        "cited_page": cited_page,
        "matched_page": None,
        "exact_on_cited": False,
    }


def find_erratum_pages(pages: List[dict], section_ref: str) -> List[int]:
    """Find PDF pages containing an erratum section number such as '2.2.5' or '2.21.3'."""
    pat = re.compile(rf"(?<!\d){re.escape(section_ref)}(?!\d)")
    return [p["page"] for p in pages if pat.search(p["text"])]


def count_tokens(text: str) -> int:
    return len(_ENC.encode(text))
