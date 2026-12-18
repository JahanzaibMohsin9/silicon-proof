"""Document Intelligence Cross-Manual & Specification-Change Consistency Benchmark.

Evaluates full-context Savant 1.4 (~1.1M tokens over complete RM0090 + ES0182)
against strong multi-query BM25 retrieval (128K), Hybrid RRF retrieval (128K),
a 512K truncated window, and Document-by-Document (chunked map-reduce) processing.

Scoring is strictly deterministic (zero LLM judge) and separates:
  1. Citation verification (exact PDF quote + exact page match)
  2. Engineering verdict accuracy (4-class exact match, Macro-F1, action P/R,
     and negative-control false-alarm rate)
  3. Strict joint accuracy (exact verdict AND verified quote on a governing page)
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import time
from collections import Counter
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .config import CASES_DIR, RESULTS_DIR, ensure_dirs
from .packer import load_family_docs
from .pdf_store import count_tokens, verify_quote_in_pages
from .savant_client import call_savant

VALID_STATUSES = [
    "UPDATE_REQUIRED",
    "CONFLICT_OR_OVERRIDE",
    "RESOLVED_OR_CONDITIONAL",
    "UNCHANGED_COMPLIANT",
]

DOC_AUDIT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "assessments": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "req_id": {"type": "string"},
                    "status": {"type": "string", "enum": VALID_STATUSES},
                    "doc_code": {"type": "string"},
                    "doc_page": {"type": "integer"},
                    "doc_quote": {"type": "string"},
                    "secondary_doc_code": {"type": "string"},
                    "secondary_doc_page": {"type": "integer"},
                    "secondary_doc_quote": {"type": "string"},
                    "reasoning": {"type": "string"},
                },
                "required": [
                    "req_id",
                    "status",
                    "doc_code",
                    "doc_page",
                    "doc_quote",
                    "secondary_doc_code",
                    "secondary_doc_page",
                    "secondary_doc_quote",
                    "reasoning",
                ],
            },
        }
    },
    "required": ["assessments"],
}

DOC_CHUNK_NOTES_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "notes": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "req_id": {"type": "string"},
                    "doc_code": {"type": "string"},
                    "doc_page": {"type": "integer"},
                    "doc_quote": {"type": "string"},
                    "finding_note": {"type": "string"},
                },
                "required": ["req_id", "doc_code", "doc_page", "doc_quote", "finding_note"],
            },
        }
    },
    "required": ["notes"],
}

SYSTEM_PROMPT = (
    "You are a senior hardware systems documentation auditor. "
    "Evaluate each numbered engineering requirement (REQ-01 through REQ-16) solely against "
    "the supplied manufacturer manuals (RM0090 and ES0182) and the Engineering Change Notice. "
    "Do not invent quotes or guess page numbers: copy doc_quote verbatim from the supplied text "
    "with the exact 1-based PDF page header shown above that text. "
    "If only one passage governs a requirement, set secondary_doc_code='', secondary_doc_page=0, secondary_doc_quote=''. "
    "Return valid JSON strictly matching the schema covering every REQ-01 through REQ-16."
)

CHUNK_SYSTEM_PROMPT = (
    "You are extracting local engineering evidence from ONE isolated slice of a hardware manual. "
    "For any REQ-01 through REQ-16 that has directly relevant rules, limits, tables, errata, "
    "or carve-out notes inside THIS slice ONLY, record the req_id, doc_code, 1-based PDF doc_page, "
    "verbatim doc_quote, and concise finding_note. Omit requirements not addressed in this slice."
)


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def load_benchmark_spec(path: Optional[Path] = None) -> dict:
    p = path or (CASES_DIR / "doc_consistency_f4.json")
    return json.loads(p.read_text(encoding="utf-8"))


def verify_answer_key(spec: dict, docs_cache: Dict[str, List[dict]]) -> dict:
    """Deterministically check every reference quote in the answer key against the actual PDFs."""
    checked = []
    for item in spec["items"]:
        matched = False
        matched_doc = None
        matched_page = None
        for dcode in item["governing_docs"]:
            pages = docs_cache.get(dcode, [])
            for pg in item["governing_pages"]:
                res = verify_quote_in_pages(pages, item["reference_quote"], pg)
                if res.get("status") == "verified":
                    matched = True
                    matched_doc = dcode
                    matched_page = res["matched_page"]
                    break
            if matched:
                break
        checked.append({
            "req_id": item["req_id"],
            "verified": matched,
            "doc_code": matched_doc,
            "page": matched_page,
        })
    return {
        "total": len(checked),
        "verified": sum(1 for c in checked if c["verified"]),
        "items": checked,
    }


def _format_ecn_and_reqs(spec: dict) -> str:
    lines = [spec["ecn_header"], "", "=== REQUIREMENTS TO AUDIT ==="]
    for it in spec["items"]:
        lines.append(f"[{it['req_id']}] ({it['subsystem']}): {it['statement']}")
    return "\n".join(lines)


def _page_units(docs_cache: Dict[str, List[dict]]) -> List[dict]:
    units: List[dict] = []
    # Put RM0090 first, ES0182 second (standard chronological/publication order)
    for doc_code in ["RM0090", "ES0182"]:
        for p in docs_cache.get(doc_code, []):
            txt = f"<<<DOC {doc_code} PAGE {p['page']}>>>\n{p['text']}\n"
            units.append({
                "doc_code": doc_code,
                "page": int(p["page"]),
                "text": txt,
                "tokens": count_tokens(txt),
                "toks": _tokenize(p["text"]),
            })
    return units


def _build_bm25_scores(units: List[dict], query_text: str) -> List[float]:
    n_docs = len(units)
    if n_docs == 0:
        return []
    df: Counter = Counter()
    doc_lens = []
    for u in units:
        toks = u["toks"]
        doc_lens.append(len(toks))
        for t in set(toks):
            df[t] += 1
    avgdl = sum(doc_lens) / max(1, n_docs)
    q_toks = _tokenize(query_text)
    k1, b = 1.5, 0.75
    scores = []
    for i, u in enumerate(units):
        tf = Counter(u["toks"])
        dl = doc_lens[i]
        s = 0.0
        for t in q_toks:
            f = tf.get(t, 0)
            if f == 0:
                continue
            idf = math.log(1.0 + (n_docs - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / max(1.0, avgdl)))
        scores.append(s)
    return scores


def _build_tfidf_cosine_scores(units: List[dict], query_text: str) -> List[float]:
    n_docs = len(units)
    if n_docs == 0:
        return []
    df: Counter = Counter()
    for u in units:
        for t in set(u["toks"]):
            df[t] += 1
    q_tf = Counter(_tokenize(query_text))
    q_vec = {t: (1.0 + math.log(c)) * math.log((n_docs + 1.0) / (df[t] + 1.0)) for t, c in q_tf.items() if t in df}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
    scores = []
    for u in units:
        tf = Counter(u["toks"])
        dot = 0.0
        d_norm_sq = 0.0
        for t, c in tf.items():
            w = (1.0 + math.log(c)) * math.log((n_docs + 1.0) / (df[t] + 1.0))
            d_norm_sq += w * w
            if t in q_vec:
                dot += w * q_vec[t]
        scores.append(dot / (q_norm * (math.sqrt(d_norm_sq) or 1.0)))
    return scores


def select_pages_for_arm(
    arm: str,
    spec: dict,
    units: List[dict],
    budget_tokens: int = 128_000,
) -> Tuple[List[dict], dict]:
    """Select corpus pages for full, window_512k, bm25_128k, or hybrid_128k."""
    if arm == "full":
        return units, {"strategy": "complete_corpus", "pages_included": len(units), "pages_total": len(units)}

    if arm == "window_512k":
        kept = []
        used = 0
        for u in units:
            if used + u["tokens"] > 500_000:
                break
            kept.append(u)
            used += u["tokens"]
        return kept, {"strategy": "prefix_window_512k", "pages_included": len(kept), "pages_total": len(units)}

    # Multi-query strong retrieval: allocate fair round-robin top-ranked pages
    # across ALL 16 requirements + ECN header up to budget_tokens!
    if arm == "bm25_32k":
        budget_tokens = 32_000
    queries = [spec["ecn_header"]] + [
        f"{it['subsystem']} {it['statement']} STM32F407 Rev Y" for it in spec["items"]
    ]
    per_query_rankings: List[List[int]] = []
    for q in queries:
        bm = _build_bm25_scores(units, q)
        if arm in ("bm25_128k", "bm25_32k"):
            ranked = sorted(range(len(units)), key=lambda i: bm[i], reverse=True)
        elif arm == "hybrid_128k":
            cos = _build_tfidf_cosine_scores(units, q)
            r_bm = {idx: r + 1 for r, idx in enumerate(sorted(range(len(units)), key=lambda i: bm[i], reverse=True))}
            r_cos = {idx: r + 1 for r, idx in enumerate(sorted(range(len(units)), key=lambda i: cos[i], reverse=True))}
            rrf = {i: 1.0 / (60.0 + r_bm[i]) + 1.0 / (60.0 + r_cos[i]) for i in range(len(units))}
            ranked = sorted(range(len(units)), key=lambda i: rrf[i], reverse=True)
        else:
            raise ValueError(f"Unknown arm: {arm}")
        per_query_rankings.append(ranked[:40])

    selected_idx: List[int] = []
    seen = set()
    used_toks = 0
    for rank_pos in range(40):
        for rlist in per_query_rankings:
            if rank_pos >= len(rlist):
                continue
            idx = rlist[rank_pos]
            if idx in seen:
                continue
            t = units[idx]["tokens"]
            if used_toks + t > budget_tokens:
                continue
            seen.add(idx)
            selected_idx.append(idx)
            used_toks += t
        if used_toks >= budget_tokens - 600:
            break

    # Preserve document order for clean reading
    selected_idx.sort()
    kept = [units[i] for i in selected_idx]
    return kept, {
        "strategy": f"multi_query_{arm}",
        "budget_tokens": budget_tokens,
        "pages_included": len(kept),
        "pages_total": len(units),
    }


def score_assessments(
    spec: dict,
    assessments: List[dict],
    docs_cache: Dict[str, List[dict]],
    included_pages_set: Optional[set] = None,
) -> dict:
    """Deterministic scoring separating citation accuracy from verdict accuracy."""
    by_req = {str(a.get("req_id", "")).strip().upper(): a for a in assessments}
    per_item = []

    exact_verdicts = 0
    quote_verified = 0
    exact_page_verified = 0
    governing_page_hits = 0
    strict_joint_hits = 0

    tp_action = fp_action = fn_action = tn_action = 0
    conf_classes = {s: {"tp": 0, "fp": 0, "fn": 0} for s in VALID_STATUSES}
    evidence_available_count = 0

    for item in spec["items"]:
        rid = item["req_id"]
        exp_status = item["expected_status"]
        exp_action = bool(item["is_action_required"])
        gov_docs = set(item["governing_docs"])
        gov_pages = set(int(p) for p in item["governing_pages"])

        if included_pages_set is not None:
            avail = any((d, p) in included_pages_set for d in gov_docs for p in gov_pages)
        else:
            avail = True
        if avail:
            evidence_available_count += 1

        pred = by_req.get(rid)
        pred_status = (pred or {}).get("status", "MISSING")
        pred_action = pred_status in ("UPDATE_REQUIRED", "CONFLICT_OR_OVERRIDE")

        verdict_ok = pred_status == exp_status
        if verdict_ok:
            exact_verdicts += 1
            conf_classes[exp_status]["tp"] += 1
        else:
            conf_classes[exp_status]["fn"] += 1
            if pred_status in conf_classes:
                conf_classes[pred_status]["fp"] += 1

        if exp_action and pred_action:
            tp_action += 1
        elif (not exp_action) and pred_action:
            fp_action += 1
        elif exp_action and (not pred_action):
            fn_action += 1
        else:
            tn_action += 1

        # Verify primary and optional secondary PDF citations deterministically
        cit_checks = []
        if pred:
            for d_key, p_key, q_key in [
                ("doc_code", "doc_page", "doc_quote"),
                ("secondary_doc_code", "secondary_doc_page", "secondary_doc_quote"),
            ]:
                dc = str(pred.get(d_key) or "").strip().upper()
                pg = int(pred.get(p_key) or 0)
                qt = str(pred.get(q_key) or "").strip()
                if not dc or not qt:
                    continue
                pages = docs_cache.get(dc, [])
                if not pages:
                    cit_checks.append({"doc_code": dc, "cited_page": pg, "status": "unknown_doc", "governing_hit": False})
                    continue
                chk = verify_quote_in_pages(pages, qt, pg)
                mp = chk.get("matched_page")
                gov_hit = (dc in gov_docs) and (
                    (mp in gov_pages) or (chk.get("status") == "verified" and pg in gov_pages)
                )
                cit_checks.append({
                    "doc_code": dc,
                    "cited_page": pg,
                    "matched_page": mp,
                    "status": chk.get("status"),
                    "governing_hit": gov_hit,
                })

        any_quote_ok = any(c["status"] in ("verified", "wrong_page") for c in cit_checks)
        any_exact_page = any(c["status"] == "verified" for c in cit_checks)
        any_gov_hit = any(c["governing_hit"] and c["status"] in ("verified", "wrong_page") for c in cit_checks)
        if any_quote_ok:
            quote_verified += 1
        if any_exact_page:
            exact_page_verified += 1
        if any_gov_hit:
            governing_page_hits += 1

        strict_ok = verdict_ok and any_gov_hit
        if strict_ok:
            strict_joint_hits += 1

        per_item.append({
            "req_id": rid,
            "category": item["category"],
            "expected_status": exp_status,
            "predicted_status": pred_status,
            "verdict_exact": verdict_ok,
            "expected_action": exp_action,
            "predicted_action": pred_action,
            "governing_evidence_in_context": avail,
            "quote_verified": any_quote_ok,
            "exact_page_verified": any_exact_page,
            "governing_page_hit": any_gov_hit,
            "strict_joint_hit": strict_ok,
            "citations": cit_checks,
            "predicted": pred,
        })

    n = len(spec["items"])
    f1s = []
    for s, c in conf_classes.items():
        p = c["tp"] / (c["tp"] + c["fp"]) if (c["tp"] + c["fp"]) else 0.0
        r = c["tp"] / (c["tp"] + c["fn"]) if (c["tp"] + c["fn"]) else 0.0
        f1s.append(2 * p * r / (p + r) if (p + r) else 0.0)

    neg_total = fp_action + tn_action
    pos_total = tp_action + fn_action
    return {
        "items_total": n,
        "evidence_available_in_context": evidence_available_count,
        "verdict_exact_count": exact_verdicts,
        "verdict_exact_rate": round(exact_verdicts / max(1, n), 4),
        "macro_f1": round(sum(f1s) / len(f1s), 4),
        "action_tp": tp_action,
        "action_fp": fp_action,
        "action_fn": fn_action,
        "action_tn": tn_action,
        "action_precision": round(tp_action / max(1, tp_action + fp_action), 4),
        "action_recall": round(tp_action / max(1, pos_total), 4),
        "negative_control_false_alarms": fp_action,
        "negative_control_total": neg_total,
        "negative_control_false_alarm_rate": round(fp_action / max(1, neg_total), 4),
        "citation_quote_verified_count": quote_verified,
        "citation_exact_page_count": exact_page_verified,
        "governing_page_hit_count": governing_page_hits,
        "strict_joint_count": strict_joint_hits,
        "strict_joint_rate": round(strict_joint_hits / max(1, n), 4),
        "per_item": per_item,
    }


def run_doc_by_doc_arm(
    spec: dict,
    units: List[dict],
    docs_cache: Dict[str, List[dict]],
    effort: str = "low",
    chunk_tokens: int = 140_000,
) -> dict:
    """Document-by-Document / Chapter-Chunked Map-Reduce baseline.

    Splits RM0090 + ES0182 into isolated ~140K segments, extracts local evidence
    from each segment independently, then synthesizes final verdicts from ONLY
    the extracted chunk notes.
    """
    t0 = time.perf_counter()
    ecn_block = _format_ecn_and_reqs(spec)

    # Partition units into contiguous document chunks of <= chunk_tokens
    chunks: List[List[dict]] = []
    cur: List[dict] = []
    cur_toks = 0
    for u in units:
        if cur and (cur_toks + u["tokens"] > chunk_tokens or cur[-1]["doc_code"] != u["doc_code"]):
            chunks.append(cur)
            cur = []
            cur_toks = 0
        cur.append(u)
        cur_toks += u["tokens"]
    if cur:
        chunks.append(cur)

    all_notes: List[dict] = []
    total_prompt = 0
    total_cached = 0
    total_completion = 0
    chunk_meta = []

    for ci, ch in enumerate(chunks, 1):
        dcode = ch[0]["doc_code"]
        p_start, p_end = ch[0]["page"], ch[-1]["page"]
        body = "".join(u["text"] for u in ch)
        user_prompt = f"{ecn_block}\n\n=== DOCUMENT SLICE {ci}/{len(chunks)}: {dcode} PAGES {p_start}-{p_end} ===\n{body}"
        print(f"  [doc_by_doc] chunk {ci}/{len(chunks)} ({dcode} p.{p_start}-{p_end}, ~{count_tokens(user_prompt):,} tok) ...", flush=True)
        res = call_savant(
            system_prompt=CHUNK_SYSTEM_PROMPT,
            user_text=user_prompt,
            schema_name="doc_chunk_notes",
            json_schema=DOC_CHUNK_NOTES_SCHEMA,
            reasoning_effort=effort,
            max_tokens=16384,
            prompt_cache_key=f"doc_cons_f4_chunk_{ci}",
        )
        total_prompt += res["prompt_tokens"]
        total_cached += res["cached_tokens"]
        total_completion += res["completion_tokens"]
        notes = (res.get("parsed") or {}).get("notes", [])
        all_notes.extend(notes)
        chunk_meta.append({
            "chunk": ci,
            "doc_code": dcode,
            "pages": f"{p_start}-{p_end}",
            "prompt_tokens": res["prompt_tokens"],
            "notes_extracted": len(notes),
            "elapsed_s": res["elapsed_s"],
        })

    # Final synthesis pass over ONLY the collected chunk notes
    notes_json = json.dumps(all_notes, indent=2, ensure_ascii=False)
    synth_prompt = (
        f"{ecn_block}\n\n"
        f"=== COLLECTED EVIDENCE NOTES FROM {len(chunks)} DOCUMENT SLICES ===\n"
        f"{notes_json}\n\n"
        "Synthesize final assessments for ALL 16 requirements (REQ-01 through REQ-16) "
        "based on the collected slice notes above."
    )
    print(f"  [doc_by_doc] synthesis pass (~{count_tokens(synth_prompt):,} tok, {len(all_notes)} notes) ...", flush=True)
    synth_res = call_savant(
        system_prompt=SYSTEM_PROMPT,
        user_text=synth_prompt,
        schema_name="doc_consistency_audit",
        json_schema=DOC_AUDIT_SCHEMA,
        reasoning_effort=effort,
        max_tokens=32768,
        prompt_cache_key="doc_cons_f4_synth",
    )
    total_prompt += synth_res["prompt_tokens"]
    total_cached += synth_res["cached_tokens"]
    total_completion += synth_res["completion_tokens"]

    assessments = (synth_res.get("parsed") or {}).get("assessments", [])
    scored = score_assessments(spec, assessments, docs_cache, included_pages_set=None)
    return {
        "benchmark_id": spec["benchmark_id"],
        "arm": "doc_by_doc",
        "reasoning_effort": effort,
        "selection": {
            "strategy": "chunked_doc_by_doc_map_reduce",
            "chunk_budget_tokens": chunk_tokens,
            "num_chunks": len(chunks),
            "pages_included": len(units),
            "pages_total": len(units),
            "chunks": chunk_meta,
        },
        "prompt_tokens": total_prompt,
        "max_single_call_tokens": max([c["prompt_tokens"] for c in chunk_meta] + [synth_res["prompt_tokens"]]),
        "cached_tokens": total_cached,
        "completion_tokens": total_completion,
        "elapsed_s": round(time.perf_counter() - t0, 2),
        "notes_extracted_total": len(all_notes),
        "metrics": scored,
    }


def run_arm(
    arm: str,
    spec: dict,
    units: List[dict],
    docs_cache: Dict[str, List[dict]],
    effort: str = "low",
    force: bool = False,
) -> dict:
    out_dir = RESULTS_DIR / "doc_consistency"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"{spec['benchmark_id']}__{arm}.json"
    if out_path.is_file() and not force:
        existing = json.loads(out_path.read_text(encoding="utf-8"))
        print(f"[doc-bench] cached {out_path.name}: verdict={existing['metrics']['verdict_exact_count']}/16 strict={existing['metrics']['strict_joint_count']}/16")
        return existing

    if arm == "doc_by_doc":
        rec = run_doc_by_doc_arm(spec, units, docs_cache, effort=effort)
    else:
        kept, sel_meta = select_pages_for_arm(arm, spec, units)
        included_set = {(u["doc_code"], u["page"]) for u in kept}
        ecn_block = _format_ecn_and_reqs(spec)
        corpus_block = "".join(u["text"] for u in kept)
        user_prompt = f"{ecn_block}\n\n=== OFFICIAL MANUFACTURER DOCUMENTATION ===\n{corpus_block}"
        est = count_tokens(user_prompt)
        print(f"[doc-bench] running arm={arm} (effort={effort}) | pages={len(kept)}/{len(units)} | est_tokens={est:,} ...", flush=True)
        res = call_savant(
            system_prompt=SYSTEM_PROMPT,
            user_text=user_prompt,
            schema_name="doc_consistency_audit",
            json_schema=DOC_AUDIT_SCHEMA,
            reasoning_effort=effort,
            max_tokens=32768,
            prompt_cache_key=f"doc_cons_f4_{arm}",
            timeout_s=900.0,
        )
        assessments = (res.get("parsed") or {}).get("assessments", [])
        scored = score_assessments(spec, assessments, docs_cache, included_pages_set=included_set)
        rec = {
            "benchmark_id": spec["benchmark_id"],
            "arm": arm,
            "reasoning_effort": effort,
            "selection": sel_meta,
            "prompt_tokens": res["prompt_tokens"],
            "max_single_call_tokens": res["prompt_tokens"],
            "cached_tokens": res["cached_tokens"],
            "completion_tokens": res["completion_tokens"],
            "elapsed_s": res["elapsed_s"],
            "request_sha256": res["request_sha256"],
            "response_sha256": res["response_sha256"],
            "metrics": scored,
        }

    out_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    m = rec["metrics"]
    print(
        f"[doc-bench] DONE {arm}: tok={rec['prompt_tokens']:,} el={rec['elapsed_s']}s | "
        f"verdict={m['verdict_exact_count']}/{m['items_total']} (F1={m['macro_f1']}) | "
        f"false_alarms={m['negative_control_false_alarms']}/{m['negative_control_total']} | "
        f"quotes={m['citation_quote_verified_count']}/{m['items_total']} | "
        f"strict_joint={m['strict_joint_count']}/{m['items_total']}",
        flush=True,
    )
    return rec


def main() -> None:
    ensure_dirs()
    ap = argparse.ArgumentParser(description="SiliconProof Document Intelligence Consistency Benchmark")
    ap.add_argument(
        "--arms",
        nargs="+",
        default=["bm25_32k", "bm25_128k", "hybrid_128k", "window_512k", "doc_by_doc", "full"],
    )
    ap.add_argument("--effort", default="low", choices=["low", "medium"])
    ap.add_argument("--verify-key-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    spec = load_benchmark_spec()
    docs_cache = load_family_docs(spec["family"])
    key_check = verify_answer_key(spec, docs_cache)
    print(f"[key-check] {key_check['verified']}/{key_check['total']} reference quotes verified verbatim in official PDFs.")
    for item in key_check["items"]:
        if not item["verified"]:
            print("  FAILED KEY QUOTE:", item)
    if args.verify_key_only:
        return

    units = _page_units(docs_cache)
    results = []
    for arm in args.arms:
        results.append(run_arm(arm, spec, units, docs_cache, effort=args.effort, force=args.force))

    summary_path = RESULTS_DIR / "doc_consistency" / "summary.json"
    summary_rows = [
        {
            "arm": r["arm"],
            "reasoning_effort": r["reasoning_effort"],
            "prompt_tokens": r["prompt_tokens"],
            "max_single_call_tokens": r.get("max_single_call_tokens", r["prompt_tokens"]),
            "elapsed_s": r["elapsed_s"],
            "pages_included": r["selection"]["pages_included"],
            "pages_total": r["selection"]["pages_total"],
            "evidence_available_in_context": r["metrics"]["evidence_available_in_context"],
            "items_total": r["metrics"]["items_total"],
            "verdict_exact_count": r["metrics"]["verdict_exact_count"],
            "verdict_exact_rate": r["metrics"]["verdict_exact_rate"],
            "macro_f1": r["metrics"]["macro_f1"],
            "action_precision": r["metrics"]["action_precision"],
            "action_recall": r["metrics"]["action_recall"],
            "negative_control_false_alarms": r["metrics"]["negative_control_false_alarms"],
            "negative_control_total": r["metrics"]["negative_control_total"],
            "citation_quote_verified_count": r["metrics"]["citation_quote_verified_count"],
            "citation_exact_page_count": r["metrics"]["citation_exact_page_count"],
            "governing_page_hit_count": r["metrics"]["governing_page_hit_count"],
            "strict_joint_count": r["metrics"]["strict_joint_count"],
            "strict_joint_rate": r["metrics"]["strict_joint_rate"],
        }
        for r in results
    ]
    summary_path.write_text(json.dumps({"answer_key_check": key_check, "arms": summary_rows}, indent=2), encoding="utf-8")
    print(f"[doc-bench] Saved summary -> {summary_path}")


if __name__ == "__main__":
    main()
