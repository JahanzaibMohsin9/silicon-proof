"""Unified neuro-symbolic verification pipeline: PDF + Firmware + CMSIS-SVD + Snap 1.3."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional

from .config import PDF_DIR, SVD_DIR
from .corpus_fetch import PDF_SOURCES
from .packer import FAMILY_DOCS
from .pdf_store import compact_alnum, extract_pdf_pages, normalize_text, verify_quote_in_pages
from .savant_client import call_snap_noul
from .svd_verifier import SvdDevice

_SVD_CACHE: Dict[str, SvdDevice] = {}


def get_svd(family: str) -> SvdDevice:
    svd_name = FAMILY_DOCS[family]["svd"]
    if svd_name not in _SVD_CACHE:
        _SVD_CACHE[svd_name] = SvdDevice.from_file(SVD_DIR / svd_name)
    return _SVD_CACHE[svd_name]


def verify_fw_quote(fw_files_map: Dict[str, str], fw_file: str, fw_quote: str, fw_line: int) -> dict:
    """Verify verbatim firmware quote against exact pre-fix/HEAD file lines."""
    # Strip line number prefixes `0001 | ` if the model copied them
    clean_q = re.sub(r"^\d{3,5}\s*\|\s*", "", fw_quote.strip())
    norm_q = normalize_text(clean_q)
    if not norm_q:
        return {"status": "empty", "verified": False}

    matched_path = None
    if fw_file in fw_files_map:
        matched_path = fw_file
    else:
        for k in fw_files_map:
            if k.endswith(fw_file) or fw_file.endswith(k):
                matched_path = k
                break

    if not matched_path:
        return {"status": "file_not_in_input", "verified": False, "fw_file": fw_file}

    raw_lines = [re.sub(r"^\d{3,5}\s*\|\s*", "", ln) for ln in fw_files_map[matched_path].splitlines()]
    full_norm = normalize_text("\n".join(raw_lines))
    if norm_q.lower() in full_norm.lower() or (
        len(compact_alnum(clean_q)) >= 14 and compact_alnum(clean_q) in compact_alnum(full_norm)
    ):
        # Find nearest line number containing a distinctive slice
        found_line = None
        cq = compact_alnum(clean_q)[:40]
        for idx, ln in enumerate(raw_lines, 1):
            if cq and cq in compact_alnum(ln):
                found_line = idx
                break
        return {
            "status": "verified",
            "verified": True,
            "matched_path": matched_path,
            "claimed_line": fw_line,
            "matched_line": found_line or fw_line,
        }
    return {"status": "not_found", "verified": False, "matched_path": matched_path}


def verify_finding(
    finding: dict,
    family: str,
    docs_cache: Dict[str, List[dict]],
    fw_files_map: Dict[str, str],
    use_snap: bool = False,
) -> dict:
    """Run all deterministic gates (PDF quote, firmware quote, CMSIS-SVD) and optional Snap 1.3."""
    doc_code = str(finding.get("doc_code", "")).strip().upper()
    doc_page = finding.get("doc_page")
    try:
        cited_page = int(doc_page) if doc_page not in (None, "", 0) else None
    except (TypeError, ValueError):
        cited_page = None

    doc_quote = str(finding.get("doc_quote", ""))
    if doc_code in docs_cache:
        pdf_res = verify_quote_in_pages(docs_cache[doc_code], doc_quote, cited_page=cited_page, min_words=4)
    else:
        # Try locating across all docs in family if doc_code slightly differed
        pdf_res = {"status": "unknown_doc_code", "exact_on_cited": False, "matched_page": None}
        for code, pages in docs_cache.items():
            probe = verify_quote_in_pages(pages, doc_quote, cited_page=cited_page, min_words=4)
            if probe.get("matched_page"):
                pdf_res = {**probe, "resolved_doc_code": code}
                break

    fw_res = verify_fw_quote(
        fw_files_map,
        str(finding.get("fw_file", "")),
        str(finding.get("fw_quote", "")),
        int(finding.get("fw_line") or 0),
    )

    svd = get_svd(family)
    periph = str(finding.get("peripheral", "")).strip()
    reg = str(finding.get("register", "")).strip()
    bf = str(finding.get("bitfield", "")).strip() or None
    if periph and reg:
        svd_res = svd.lookup(periph, reg, bf)
    else:
        svd_res = {"found": False, "reason": "Missing peripheral or register name"}

    snap_res = None
    if use_snap and pdf_res.get("matched_page") and fw_res.get("verified"):
        code_for_page = pdf_res.get("resolved_doc_code") or doc_code
        page_num = pdf_res["matched_page"]
        page_txt = ""
        if code_for_page in docs_cache:
            for p in docs_cache[code_for_page]:
                if p["page"] == page_num:
                    page_txt = p["text"][:3500]
                    break
        fw_path = fw_res.get("matched_path", "")
        fw_lines = fw_files_map.get(fw_path, "").splitlines()
        m_line = int(fw_res.get("matched_line") or finding.get("fw_line") or 1)
        head_blk = fw_lines[:25]
        lo = max(25, m_line - 60)
        hi = min(len(fw_lines), m_line + 95)
        body_blk = fw_lines[lo:hi] if hi > lo else []
        fw_excerpt = "\n".join(head_blk + (["..."] if lo > 25 else []) + body_blk)
        state = (
            f"=== SILICON MANUAL ({code_for_page} p.{page_num}) ===\n{page_txt}\n\n"
            f"=== FIRMWARE ({fw_path}) ===\n{fw_excerpt}\n\n"
            f"=== CLAIM ===\n{finding.get('title', '')}\n{finding.get('root_cause', '')}"
        )
        try:
            s_out = call_snap_noul(
                state_text=state,
                instructions="Does the firmware code genuinely violate the cited silicon hardware requirement or lack the required erratum workaround?",
            )
            noul = s_out["raw"]["answers"]["verify"].get("noul")
            snap_res = {"noul": noul, "elapsed_s": s_out["elapsed_s"]}
        except Exception as exc:
            snap_res = {"error": str(exc)}

    pdf_ok = pdf_res.get("status") in ("verified", "wrong_page", "located")
    fully_grounded = bool(pdf_res.get("exact_on_cited") and fw_res.get("verified") and svd_res.get("found"))
    partially_grounded = bool(pdf_ok and fw_res.get("verified"))

    return {
        "pdf_check": pdf_res,
        "fw_check": fw_res,
        "svd_check": svd_res,
        "snap_check": snap_res,
        "fully_grounded": fully_grounded,
        "partially_grounded": partially_grounded,
    }


def _word_hit(text: str, kw: str) -> bool:
    kw_low = kw.strip().lower()
    if not kw_low:
        return False
    return bool(re.search(rf"(?<![a-z0-9_]){re.escape(kw_low)}(?![a-z0-9_])", text))


def match_ground_truth(finding: dict, verification: dict, case_spec: dict) -> dict:
    """Deterministic match against a frozen real 2026 Zephyr fix commit (zero LLM judge)."""
    # Exclude free-form register/bitfield tags from prose keyword matching so unrelated errata cannot
    # match simply by citing the same peripheral register (e.g., VREFBUF_CSR.VRR on ES0499 §2.10.1).
    prose_blob = " ".join(
        str(finding.get(k, ""))
        for k in ("title", "doc_section", "doc_quote", "root_cause", "fix_patch")
    ).lower()
    full_blob = " ".join(
        str(finding.get(k, ""))
        for k in ("title", "doc_section", "doc_quote", "root_cause", "fix_patch", "register", "bitfield")
    ).lower()

    # Check erratum section match if case cites an official Errata Sheet section
    sec_hits = [
        sec
        for sec in case_spec.get("errata_sections", [])
        if re.search(rf"(?<!\d){re.escape(sec)}(?!\d)", full_blob)
    ]

    # Word-boundary keyword coverage in prose + patch
    kws = [k.lower() for k in case_spec.get("expected_keywords", [])]
    kw_hits = [k for k in kws if _word_hit(prose_blob, k)]

    # Must mention target file (or target subsystem sibling)
    target_files = [p.lower() for p in case_spec.get("changed_paths", [])]
    claimed_file = str(finding.get("fw_file", "")).lower()
    file_match = any(
        tf == claimed_file or tf.endswith(claimed_file) or claimed_file.endswith(tf.split("/")[-1])
        for tf in target_files
    )

    # Optional strict mechanism groups: list of synonym-lists (every group must match in prose/patch)
    groups = case_spec.get("mechanism_groups") or []
    groups_ok = False
    if groups:
        groups_ok = file_match and all(
            any(_word_hit(full_blob if g_allow_reg else prose_blob, tok) for tok in g_toks)
            for g in groups
            for g_toks, g_allow_reg in [(g if isinstance(g, list) else g["any"], False if isinstance(g, list) else bool(g.get("include_reg", False)))]
        )

    # Strict hardware mechanism match:
    # Either explicit erratum section match (>=1), all required mechanism groups (with file match),
    # or >=2 distinctive prose keywords + target file match (when no custom groups are defined).
    if groups:
        mechanism_hit = bool(sec_hits) or groups_ok
    else:
        mechanism_hit = bool(sec_hits) or (file_match and len(kw_hits) >= 2)
    grounded_hit = bool(mechanism_hit and verification.get("partially_grounded"))
    strict_hit = bool(mechanism_hit and verification.get("fully_grounded"))

    return {
        "mechanism_hit": mechanism_hit,
        "grounded_hit": grounded_hit,
        "strict_hit": strict_hit,
        "file_match": file_match,
        "errata_section_hits": sec_hits,
        "keyword_hits": kw_hits,
    }
