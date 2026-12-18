"""Flagship Blind Engineering Change-Impact Audit Engine.

Evaluates whether reading complete manufacturer documentation in one SubQ Savant 1.4
request improves blind engineering change-impact discovery over strong retrieval,
domain-aware errata+RAG, iterative agentic retrieval, truncated windows, and
document-by-document processing.

Strictly separates blind model inputs (`cases/change_impact_inputs/`) from pre-frozen,
SHA-256-hashed ground-truth answer keys (`cases/change_impact_keys/`).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Set, Tuple

from .config import CASES_DIR, RESULTS_DIR, ensure_dirs
from .packer import load_family_docs
from .pdf_store import count_tokens, verify_quote_in_pages
from .savant_client import call_savant

INPUTS_DIR = CASES_DIR / "change_impact_inputs"
KEYS_DIR = CASES_DIR / "change_impact_keys"
OUT_DIR = RESULTS_DIR / "change_impact"

VALID_DECISIONS = [
    "ACTION_REQUIRED",
    "CONDITIONAL_EXEMPT",
    "INSUFFICIENT_EVIDENCE",
    "UNAFFECTED_CONFIRMED",
]

CHANGE_IMPACT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "findings": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "finding_id": {"type": "string"},
                    "original_assumption": {"type": "string"},
                    "proposed_change": {"type": "string"},
                    "affected_requirement": {"type": "string"},
                    "decision": {"type": "string", "enum": VALID_DECISIONS},
                    "applicability_condition": {"type": "string"},
                    "recommended_review": {"type": "string"},
                    "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
                    "unresolved_uncertainty": {"type": "string"},
                    "citations": {
                        "type": "array",
                        "minItems": 1,
                        "items": {
                            "type": "object",
                            "additionalProperties": False,
                            "properties": {
                                "doc_code": {"type": "string"},
                                "page": {"type": "integer"},
                                "quote": {"type": "string"},
                            },
                            "required": ["doc_code", "page", "quote"],
                        },
                    },
                },
                "required": [
                    "finding_id",
                    "original_assumption",
                    "proposed_change",
                    "affected_requirement",
                    "decision",
                    "applicability_condition",
                    "recommended_review",
                    "confidence",
                    "unresolved_uncertainty",
                    "citations",
                ],
            },
        }
    },
    "required": ["findings"],
}

AGENTIC_QUERY_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "follow_up_queries": {
            "type": "array",
            "items": {"type": "string"},
        }
    },
    "required": ["follow_up_queries"],
}

SLICE_NOTES_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "properties": {
        "notes": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "topic": {"type": "string"},
                    "doc_code": {"type": "string"},
                    "page": {"type": "integer"},
                    "quote": {"type": "string"},
                    "impact_note": {"type": "string"},
                },
                "required": ["topic", "doc_code", "page", "quote", "impact_note"],
            },
        }
    },
    "required": ["notes"],
}

SYSTEM_PROMPT = (
    "You are a principal embedded hardware systems architect conducting a blind Engineering Change-Impact Audit. "
    "You are given an Engineering Change Request (ECR), hardware schematic/BOM/firmware artifacts, and a suite of "
    "official manufacturer documents (Reference Manual, Datasheet, Errata Sheet, Application Notes, and Revision Histories). "
    "Discover every affected requirement by synthesizing facts ACROSS documents (e.g., combining Reference Manual register/bitfield definitions "
    "with Datasheet electrical/timing/package tables, Errata applicability matrices, and Application Note constraints). "
    "CRITICAL RULES:\n"
    "1. Every finding MUST include verbatim citations in `citations` (`doc_code`, `page`, `quote`) copied directly from <<<DOC ... PAGE N>>>. "
    "Whenever a finding combines evidence from two or more different documents (e.g., RM + DS, DS + ES, DS + AN, RM + AN), "
    "include at least one verbatim citation from EACH contributing document! Never emit an empty `citations` array.\n"
    "2. Always check silicon-revision applicability tables (e.g., Errata Table 3 and Datasheet Ordering/Revision history) before claiming an erratum or limitation applies.\n"
    "3. Use ACTION_REQUIRED when a hardware/firmware/BOM/layout assumption actually conflicts with or requires updating under the target revision/mode.\n"
    "4. Use CONDITIONAL_EXEMPT when a potential erratum or restriction is fixed on the target silicon revision or explicitly exempted by the target operating mode.\n"
    "5. Use INSUFFICIENT_EVIDENCE when a verification requirement depends on an uncharacterized external part/BOM parameter (e.g., TBD voltage, capacitor ESR, crystal spec) or contradictory manual data not resolved in the supplied packet.\n"
    "6. Use UNAFFECTED_CONFIRMED for key baseline items explicitly verified compliant under the ECR.\n"
    "7. Emit distinct, non-duplicate findings and return valid JSON strictly matching the schema."
)

SLICE_SYSTEM_PROMPT = (
    "You are reading ONE isolated slice of an official hardware document for a blind Engineering Change-Impact Audit. "
    "Extract concise evidence notes for any register bit definition, electrical/package/timing limit, erratum, revision row, "
    "or design note inside THIS slice that interacts with the ECR, BOM/netlist, C code, or linker layout. "
    "Copy every quote verbatim with exact doc_code and 1-based page number."
)

AGENTIC_PASS1_PROMPT = (
    "You are performing Pass 1 of an iterative multi-document retrieval audit for an Engineering Change Request. "
    "Based on the ECO memo, BOM/netlist, C startup code, linker script, and initial retrieved pages, list 8 to 14 specific "
    "technical search queries (Datasheet electrical tables, Reference Manual registers, Errata numbers, App Note topics, "
    "package pinouts, crystal parameters, or revision histories) needed to find cross-document evidence across all supplied PDFs."
)

SYSTEM_PROMPT_V2 = (
    "You are a principal embedded hardware systems architect conducting a blind Engineering Change-Impact Audit. "
    "You are given an unstructured Engineering Change Request (ECO/ECR), BOM/netlist/linker/C artifacts, and complete "
    "official manufacturer PDFs (Reference Manual RM*, Datasheet DS*, Errata Sheet ES*, Application Notes AN*). "
    "Perform an exhaustive cross-document review across EVERY subsystem, pin, power rail, clock limit, DMA buffer, memory map, and silicon revision.\n"
    "STRICT METHODOLOGY RULES:\n"
    "1. ONE CONSOLIDATED FINDING PER ENGINEERING TOPIC: Never split RM register limits, DS electrical tables, ES errata applicability, and AN rules for the SAME peripheral/constraint into multiple findings. Merge every cross-document fact touching the same hardware/firmware item into ONE finding whose `citations` array cites ALL contributing documents.\n"
    "2. VERBATIM QUOTES ONLY: Every quote in `citations` MUST copy at least 25 contiguous characters word-for-word from a single `<<<DOC ... PAGE N>>>` header (NEVER use '...' ellipsis and NEVER paraphrase inside `quote`). Cite the exact 1-based page number.\n"
    "3. CROSS-CHECK ALL FOUR DOCUMENT TIERS: Whenever a requirement involves electrical ratings, wait states, clock limits by voltage range, package suffixes, or pin tolerances, pair the Reference Manual (`RM*`) or App Note (`AN*`) rule with the corresponding Datasheet (`DS*`) table row AND check the Errata Sheet (`ES*`) revision matrix (`A`/`P`/`N`/`-`). Do not miss Datasheet Table limits when RM and DS differ or refine one another.\n"
    "4. DECISIONS: `ACTION_REQUIRED` (conflict/update needed under target mode/revision), `CONDITIONAL_EXEMPT` (fixed on target silicon rev or explicitly exempted in target mode), `INSUFFICIENT_EVIDENCE` (depends on TBD external passive/BOM/rail spec or unresolved documentation gap), `UNAFFECTED_CONFIRMED` (explicitly verified safe under target parameters).\n"
    "5. HIGH PRECISION: Emit only substantiated, non-redundant engineering findings grounded directly in cited pages. Return valid JSON matching the schema."
)

AUDIT_REPAIR_PROMPT = (
    "You are conducting Pass 2 (Self-Audit & Multi-Document Consolidation) over the COMPLETE manufacturer documentation above, "
    "which remains visible in context. Using ONLY the supplied official documents and mechanical verification notes below:\n"
    "1. REPAIR every flagged unverified, too-short (<20 char), or '...' ellipsis quote using an exact >=25-character contiguous substring from the matching PDF page.\n"
    "2. CONSOLIDATE fragmented findings that address the SAME peripheral/subsystem/rule across RM/DS/ES/AN into ONE unified finding retaining verified citations from ALL contributing documents.\n"
    "3. CLOSE CROSS-DOCUMENT GAPS: For any Pass 1 finding that cited only ONE document (or omitted an RM, DS electrical table, ES erratum applicability row, or AN formula present in context), inspect all other PDFs in context and add the verified paired quote(s)—or add any genuinely missed actionable/exempt/insufficient requirement visible in the ECR artifacts.\n"
    "4. PRUNE REDUNDANCY: Merge duplicate entries and remove weak speculative observations lacking direct verbatim support. Preserve every legitimate confirmed exempt/unaffected control item backed by verbatim evidence."
)

SCENARIO_MAP = {
    "f4_vdd20_blind": ("f4_vdd20_input.json", "f4_vdd20.key.json"),
    "u5_rev_u_lowpower_blind": ("u5_rev_u_lowpower_input.json", "u5_rev_u_lowpower.key.json"),
    "f4_multidoc_unstructured": ("f4_multidoc_unstructured_input.json", "f4_multidoc_unstructured.key.json"),
    "u5_multidoc_unstructured": ("u5_multidoc_unstructured_input.json", "u5_multidoc_unstructured.key.json"),
}

# Refined AND-of-ORs negative-control trap definitions for immutable v1 keys so valid unkeyed
# discoveries (e.g. ES0182 §2.2.14 VBAT/2 <= 2.4V, RM0090 p.118 PC13 3mA, SPI1 APB2 75MHz)
# are NOT falsely penalized as negative-control false alarms in scorer v2.
V1_REFINED_TRAP_GROUPS = {
    "NC-F4-CCM-CPU": [["kalman", "dsp", "scratchpad", "isr stack", "cpu-only"], ["inaccessible", "cannot access", "broken", "move out", "fault"]],
    "NC-F4-RNG": [["rng", "random number"], ["fails", "violates", "cecs", "invalid", "broken"]],
    "NC-F4-PC13-BYP": [["pc13"], ["2.2.18", "lse disturbance", "disturbs lse", "oscillator", "crystal"]],
    "NC-F4-IDCODE": [["dbgmcu_idcode", "2.2.2", "device id"], ["0x2000", "incorrect on rev y", "still applies", "workaround"]],
    "NC-F4-ADC-CH": [["adc1_in16", "temperature sensor"], ["share", "collision", "same channel", "cannot sample both"]],
    "NC-F4-ETH-TIM": [["eth", "rmii", "tim2", "tim3"], ["below 25 mhz", "exceeds 42 mhz", "invalid clock", "fails"]],
    "NC-F4-BACKUP": [["pwr_csr.bre", "pwr_csr.brr", "2.2.17"], ["missing dummy", "violates", "fails", "add dummy read"]],
    "NC-U5-EPOD-24": [["boosten", "epod booster"], ["required at 24", "must enable", "invalid at 24", "broken"]],
    "NC-U5-ADC-1V8": [["adc1", "1.62"], ["below minimum", "fails at 1.8", "requires > 1.8"]],
    "NC-U5-IWDG-LSI": [["iwdg", "lsion", "2.2.12"], ["fails", "stays on", "does not turn off", "broken"]],
    "NC-U5-STOP-REVU": [["2.2.5", "2.2.11", "2.2.26"], ["still applies on rev u", "must keep", "broken on rev u"]],
    "NC-U5-LSE-OSPI-REVU": [["2.2.3", "2.6.7"], ["still applies on rev u", "must keep", "broken on rev u"]],
}


def _sha256_bytes(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _sha256_text(s: str) -> str:
    return _sha256_bytes(s.encode("utf-8"))


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def load_scenario(scenario_id: str) -> Tuple[dict, dict]:
    if scenario_id not in SCENARIO_MAP:
        raise ValueError(f"Unknown scenario_id: {scenario_id}. Choose from {list(SCENARIO_MAP)}")
    in_name, key_name = SCENARIO_MAP[scenario_id]
    inp = json.loads((INPUTS_DIR / in_name).read_text(encoding="utf-8"))
    key = json.loads((KEYS_DIR / key_name).read_text(encoding="utf-8"))
    return inp, key


def build_page_units(family: str, corpus_docs: List[str]) -> Tuple[List[dict], Dict[str, List[dict]]]:
    docs_cache = load_family_docs(family, doc_codes=corpus_docs)
    units: List[dict] = []
    for doc_code in corpus_docs:
        for p in docs_cache.get(doc_code, []):
            txt = f"<<<DOC {doc_code} PAGE {p['page']}>>>\n{p['text']}\n"
            units.append({
                "doc_code": doc_code,
                "page": int(p["page"]),
                "text": txt,
                "raw_text": p["text"],
                "tokens": count_tokens(txt),
                "toks": _tokenize(p["text"]),
            })
    return units, docs_cache


def freeze_and_verify_scenarios(scenario_ids: Optional[List[str]] = None) -> dict:
    """Verify 100% of ground-truth reference quotes verbatim against PDFs and freeze SHA-256 manifest."""
    sids = scenario_ids or list(SCENARIO_MAP.keys())
    manifest: dict = {
        "frozen_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "system_prompt_sha256": _sha256_text(SYSTEM_PROMPT),
        "schema_sha256": _sha256_text(json.dumps(CHANGE_IMPACT_SCHEMA, sort_keys=True)),
        "scorer_version": "change_impact_v2_multidoc",
        "scenarios": {},
    }
    for sid in sids:
        in_name, key_name = SCENARIO_MAP[sid]
        inp_path = INPUTS_DIR / in_name
        key_path = KEYS_DIR / key_name
        inp = json.loads(inp_path.read_text(encoding="utf-8"))
        key = json.loads(key_path.read_text(encoding="utf-8"))
        docs_cache = load_family_docs(inp["family"], doc_codes=inp["corpus_docs"])

        quote_checks = []
        for item in key["items"]:
            for rq in item.get("reference_quotes", []):
                pages = docs_cache.get(rq["doc_code"], [])
                chk = verify_quote_in_pages(pages, rq["quote"], rq["page"])
                quote_checks.append({
                    "item_id": item["item_id"],
                    "doc_code": rq["doc_code"],
                    "page": rq["page"],
                    "status": chk.get("status"),
                    "matched_page": chk.get("matched_page"),
                })

        verified_n = sum(1 for q in quote_checks if q["status"] == "verified")
        manifest["scenarios"][sid] = {
            "family": inp["family"],
            "corpus_docs": inp["corpus_docs"],
            "input_sha256": _sha256_bytes(inp_path.read_bytes()),
            "key_sha256": _sha256_bytes(key_path.read_bytes()),
            "items_total": len(key["items"]),
            "reference_quotes_total": len(quote_checks),
            "reference_quotes_verified": verified_n,
            "all_quotes_verified": verified_n == len(quote_checks),
            "quote_checks": quote_checks,
        }
        print(
            f"[freeze] {sid}: {verified_n}/{len(quote_checks)} reference quotes verified verbatim | "
            f"input_sha={manifest['scenarios'][sid]['input_sha256'][:12]} key_sha={manifest['scenarios'][sid]['key_sha256'][:12]}"
        )
        for q in quote_checks:
            if q["status"] != "verified":
                print("  FAILED QUOTE:", q)

    KEYS_DIR.mkdir(parents=True, exist_ok=True)
    mpath = KEYS_DIR / "manifest.sha256.json"
    mpath.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    return manifest


def _precompute_index(units: List[dict]) -> dict:
    n_docs = len(units)
    df: Counter = Counter()
    tfs: List[Counter] = []
    doc_lens: List[int] = []
    for u in units:
        tf = Counter(u["toks"])
        tfs.append(tf)
        doc_lens.append(len(u["toks"]))
        for t in tf:
            df[t] += 1
    avgdl = sum(doc_lens) / max(1, n_docs)
    # Precompute TF-IDF norms
    tfidf_vecs: List[Dict[str, float]] = []
    tfidf_norms: List[float] = []
    for tf in tfs:
        vec = {t: (1.0 + math.log(c)) * math.log((n_docs + 1.0) / (df[t] + 1.0)) for t, c in tf.items()}
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        tfidf_vecs.append(vec)
        tfidf_norms.append(norm)
    return {
        "n_docs": n_docs,
        "df": df,
        "tfs": tfs,
        "doc_lens": doc_lens,
        "avgdl": avgdl,
        "tfidf_vecs": tfidf_vecs,
        "tfidf_norms": tfidf_norms,
    }


def _score_bm25(index: dict, query: str) -> List[float]:
    n_docs = index["n_docs"]
    df = index["df"]
    tfs = index["tfs"]
    doc_lens = index["doc_lens"]
    avgdl = index["avgdl"]
    q_toks = _tokenize(query)
    k1, b = 1.5, 0.75
    out = []
    for i in range(n_docs):
        tf = tfs[i]
        dl = doc_lens[i]
        s = 0.0
        for t in q_toks:
            f = tf.get(t, 0)
            if f == 0:
                continue
            idf = math.log(1.0 + (n_docs - df[t] + 0.5) / (df[t] + 0.5))
            s += idf * (f * (k1 + 1.0)) / (f + k1 * (1.0 - b + b * dl / max(1.0, avgdl)))
        out.append(s)
    return out


def _score_cosine(index: dict, query: str) -> List[float]:
    n_docs = index["n_docs"]
    df = index["df"]
    q_tf = Counter(_tokenize(query))
    q_vec = {t: (1.0 + math.log(c)) * math.log((n_docs + 1.0) / (df[t] + 1.0)) for t, c in q_tf.items() if t in df}
    q_norm = math.sqrt(sum(v * v for v in q_vec.values())) or 1.0
    out = []
    for i in range(n_docs):
        dvec = index["tfidf_vecs"][i]
        dot = sum(w * dvec[t] for t, w in q_vec.items() if t in dvec)
        out.append(dot / (q_norm * index["tfidf_norms"][i]))
    return out


def _rrf_rank(index: dict, query: str) -> List[int]:
    bm = _score_bm25(index, query)
    cos = _score_cosine(index, query)
    r_bm = {idx: r + 1 for r, idx in enumerate(sorted(range(index["n_docs"]), key=lambda i: bm[i], reverse=True))}
    r_cos = {idx: r + 1 for r, idx in enumerate(sorted(range(index["n_docs"]), key=lambda i: cos[i], reverse=True))}
    rrf = {i: 1.0 / (60.0 + r_bm[i]) + 1.0 / (60.0 + r_cos[i]) for i in range(index["n_docs"])}
    return sorted(range(index["n_docs"]), key=lambda i: rrf[i], reverse=True)


def _derive_blind_queries(inp: dict) -> List[str]:
    """Generate fair blind search queries for BOTH structured (v1) and unstructured (v2) artifacts."""
    queries = [inp["ecr_text"]]
    dossier = inp["board_baseline_dossier"]
    # v1 structured Section N dossiers split cleanly by Section header
    parts = re.split(r"\n(?=Section\s+\d+)", dossier)
    if len(parts) > 2:
        for p in parts:
            p = p.strip()
            if len(p) > 40:
                queries.append(f"{inp['target_device']} {inp['target_silicon_revision']} {p}")
        return queries

    # v2 unstructured artifacts (ECO prose + netlist/BOM lines + C functions + linker script):
    # chunk into natural logical blocks/lines fairly without hand-crafted hints
    dev_ctx = f"{inp['target_device']} {inp['target_silicon_revision']}"
    for para in re.split(r"\n\s*\n", inp["ecr_text"]):
        para = para.strip()
        if len(para) > 60:
            queries.append(f"{dev_ctx} {para}")
    # Split attachment C functions, netlist rows, and linker sections cleanly
    for block in re.split(r"\n(?=[A-Za-z0-9_]+:|void\s+|uint32_t\s+|SECTIONS\s*\{|===)", dossier):
        block = block.strip()
        if len(block) > 25:
            # Also normalize C struct arrows (FLASH->OPTCR -> FLASH_OPTCR) for fair BM25 matching
            norm_block = re.sub(r"([A-Za-z0-9_]+)->([A-Za-z0-9_]+)", r"\1->\2 \1_\2", block)
            queries.append(f"{dev_ctx} {norm_block}")
    return queries


def select_units_for_method(
    method: str,
    inp: dict,
    units: List[dict],
    index: dict,
    extra_queries: Optional[List[str]] = None,
) -> Tuple[List[dict], dict]:
    """Select corpus pages fairly for each comparison method (zero answer-key leakage)."""
    if method in ("full", "full_medium", "full_consolidated", "full_audited"):
        return units, {"strategy": "complete_corpus_single_request", "pages_included": len(units), "pages_total": len(units)}

    if method == "window_512k":
        kept, used = [], 0
        for u in units:
            if used + u["tokens"] > 500_000:
                break
            kept.append(u)
            used += u["tokens"]
        return kept, {"strategy": "truncated_512k_prefix", "pages_included": len(kept), "pages_total": len(units)}

    if method == "bm25_64k":
        q = inp["ecr_text"] + "\n" + inp["board_baseline_dossier"]
        scores = _score_bm25(index, q)
        ranked = sorted(range(len(units)), key=lambda i: scores[i], reverse=True)
        kept_idx, used = [], 0
        for i in ranked:
            if used + units[i]["tokens"] > 64_000:
                continue
            kept_idx.append(i)
            used += units[i]["tokens"]
            if used >= 63_200:
                break
        kept_idx.sort()
        return [units[i] for i in kept_idx], {
            "strategy": "single_query_bm25_64k",
            "budget_tokens": 64_000,
            "pages_included": len(kept_idx),
            "pages_total": len(units),
        }

    if method in ("bm25_128k_expanded", "hybrid_128k", "section_aware_128k", "iterative_pass1_64k", "iterative_pass2_128k"):
        budget = 64_000 if method == "iterative_pass1_64k" else 128_000
        queries = _derive_blind_queries(inp)
        if extra_queries:
            queries = queries + extra_queries
        rankings: List[List[int]] = []
        for q in queries:
            if method == "bm25_128k_expanded":
                sc = _score_bm25(index, q)
                rankings.append(sorted(range(len(units)), key=lambda i: sc[i], reverse=True)[:40])
            else:
                rankings.append(_rrf_rank(index, q)[:40])

        selected: List[int] = []
        seen: Set[int] = set()
        used = 0

        def try_add(idx: int) -> bool:
            nonlocal used
            if idx < 0 or idx >= len(units) or idx in seen:
                return False
            t = units[idx]["tokens"]
            if used + t > budget:
                return False
            seen.add(idx)
            selected.append(idx)
            used += t
            return True

        # Build quick lookup from Section X.Y / Table N mentions for section-aware expansion
        section_page_map: Dict[str, int] = {}
        if method == "section_aware_128k":
            for i, u in enumerate(units):
                for m in re.finditer(r"\b(\d+\.\d+(?:\.\d+)?)\s+[A-Z]", u["raw_text"]):
                    section_page_map.setdefault(m.group(1), i)

        for rank_pos in range(40):
            for rlist in rankings:
                if rank_pos >= len(rlist):
                    continue
                idx = rlist[rank_pos]
                if try_add(idx) and method == "section_aware_128k":
                    # Include adjacent page (+1) and explicitly referenced Section X.Y
                    if idx + 1 < len(units) and units[idx + 1]["doc_code"] == units[idx]["doc_code"]:
                        try_add(idx + 1)
                    for m in re.finditer(r"Section\s+(\d+\.\d+(?:\.\d+)?)", units[idx]["raw_text"]):
                        ref_idx = section_page_map.get(m.group(1))
                        if ref_idx is not None:
                            try_add(ref_idx)
            if used >= budget - 800:
                break

        selected.sort()
        return [units[i] for i in selected], {
            "strategy": method,
            "num_queries": len(queries),
            "budget_tokens": budget,
            "pages_included": len(selected),
            "pages_total": len(units),
        }

    if method == "domain_aware_errata_rag":
        # Strong domain-aware baseline: ALWAYS include the COMPLETE Errata Sheet + top 100K RM via Hybrid RRF!
        errata_idx = [i for i, u in enumerate(units) if u["doc_code"].startswith("ES")]
        rm_idx_set = set(range(len(units))) - set(errata_idx)
        seen = set(errata_idx)
        selected = list(errata_idx)
        used_rm = 0
        rm_budget = 100_000
        queries = _derive_blind_queries(inp)
        rankings = [_rrf_rank(index, q)[:40] for q in queries]
        for rank_pos in range(40):
            for rlist in rankings:
                if rank_pos >= len(rlist):
                    continue
                idx = rlist[rank_pos]
                if idx not in rm_idx_set or idx in seen:
                    continue
                if used_rm + units[idx]["tokens"] > rm_budget:
                    continue
                seen.add(idx)
                selected.append(idx)
                used_rm += units[idx]["tokens"]
            if used_rm >= rm_budget - 800:
                break
        selected.sort()
        return [units[i] for i in selected], {
            "strategy": "domain_aware_full_errata_plus_100k_hybrid_rm",
            "errata_pages_full": len(errata_idx),
            "rm_budget_tokens": rm_budget,
            "pages_included": len(selected),
            "pages_total": len(units),
        }

    raise ValueError(f"Unsupported method: {method}")


def _matches_group_list(text_lower: str, groups: List[List[str]]) -> bool:
    for grp in groups:
        hit = False
        for kw in grp:
            kw_l = kw.lower()
            if re.search(rf"(?<![a-z0-9_]){re.escape(kw_l)}(?![a-z0-9_])", text_lower) or (
                len(kw_l) >= 5 and kw_l in text_lower
            ):
                hit = True
                break
        if not hit:
            return False
    return True


def score_blind_findings(
    key: dict,
    findings: List[dict],
    docs_cache: Dict[str, List[dict]],
    included_pages_set: Optional[Set[Tuple[str, int]]] = None,
) -> dict:
    """Strict deterministic scorer implementing all Section 7 metrics + 5-class miss diagnosis."""
    gt_items = key["items"]
    nc_traps = key.get("negative_control_false_alarm_traps", [])

    # First verify every citation on every finding deterministically
    verified_findings = []
    total_cits = 0
    valid_cits = 0
    exact_page_cits = 0
    unsupported_findings = 0

    for f in findings:
        cit_results = []
        for c in f.get("citations", []):
            total_cits += 1
            dc = str(c.get("doc_code", "")).strip().upper()
            pg = int(c.get("page", 0) or 0)
            qt = str(c.get("quote", "")).strip()
            pages = docs_cache.get(dc, [])
            if not pages:
                cit_results.append({"doc_code": dc, "cited_page": pg, "matched_page": None, "status": "unknown_doc"})
                continue
            chk = verify_quote_in_pages(pages, qt, pg)
            st = chk.get("status", "not_found")
            if st in ("verified", "wrong_page"):
                valid_cits += 1
            if st == "verified":
                exact_page_cits += 1
            cit_results.append({
                "doc_code": dc,
                "cited_page": pg,
                "matched_page": chk.get("matched_page"),
                "status": st,
                "quote": qt,
            })

        any_cit_valid = any(cr["status"] in ("verified", "wrong_page") for cr in cit_results)
        if not any_cit_valid:
            unsupported_findings += 1

        blob = " ".join([
            str(f.get("original_assumption", "")),
            str(f.get("proposed_change", "")),
            str(f.get("affected_requirement", "")),
            str(f.get("applicability_condition", "")),
            str(f.get("recommended_review", "")),
            str(f.get("unresolved_uncertainty", "")),
            " ".join(str(c.get("quote", "")) for c in f.get("citations", [])),
        ]).lower()

        verified_findings.append({
            "finding": f,
            "citations_checked": cit_results,
            "any_citation_valid": any_cit_valid,
            "blob": blob,
        })

    # Match findings against ground-truth items (no double-counting!)
    per_item_results = []
    matched_finding_indices: Set[int] = set()
    duplicate_matches = 0
    review_queue = []

    supported_discoveries = 0
    exact_decision_hits = 0
    complete_evidence_hits = 0
    cross_doc_total = sum(1 for it in gt_items if it.get("requires_cross_doc"))
    cross_doc_supported = 0
    rev_app_total = sum(1 for it in gt_items if it["category"] == "revision_applicability")
    rev_app_supported = 0
    insuff_total = sum(1 for it in gt_items if it["expected_decision"] == "INSUFFICIENT_EVIDENCE")
    insuff_supported = 0

    for item in gt_items:
        req_ev = item["required_evidence_groups"]
        if included_pages_set is not None:
            ev_group_avail = {
                eg["doc_code"]: any((eg["doc_code"], p) in included_pages_set for p in eg["acceptable_pages"])
                for eg in req_ev
            }
            all_ev_in_ctx = all(ev_group_avail.values())
            any_ev_in_ctx = any(ev_group_avail.values())
        else:
            ev_group_avail = {eg["doc_code"]: True for eg in req_ev}
            all_ev_in_ctx = True
            any_ev_in_ctx = True

        candidates = []
        for idx, vf in enumerate(verified_findings):
            if _matches_group_list(vf["blob"], item["identification_groups"]):
                dec_ok = vf["finding"].get("decision") == item["expected_decision"]
                app_ok = any(t.lower() in vf["blob"] for t in item.get("applicability_terms", []))
                ev_group_hits = []
                for eg in req_ev:
                    acc_p = set(int(p) for p in eg["acceptable_pages"])
                    hit = any(
                        cr["doc_code"] == eg["doc_code"]
                        and cr["status"] in ("verified", "wrong_page")
                        and ((cr["matched_page"] in acc_p) or (cr["status"] == "verified" and cr["cited_page"] in acc_p))
                        for cr in vf["citations_checked"]
                    )
                    ev_group_hits.append(hit)
                ev_complete = all(ev_group_hits)
                ev_partial = any(ev_group_hits)
                full_supported = dec_ok and app_ok and ev_complete
                candidates.append({
                    "idx": idx,
                    "dec_ok": dec_ok,
                    "app_ok": app_ok,
                    "ev_complete": ev_complete,
                    "ev_partial": ev_partial,
                    "full_supported": full_supported,
                })

        # Pick best distinct candidate (prefer full_supported, then dec_ok, then ev_complete)
        candidates.sort(key=lambda c: (c["full_supported"], c["dec_ok"], c["ev_complete"], c["app_ok"]), reverse=True)
        best = None
        for c in candidates:
            if c["idx"] not in matched_finding_indices:
                best = c
                break
        if len(candidates) > 1:
            duplicate_matches += len(candidates) - 1

        if best is not None:
            matched_finding_indices.add(best["idx"])
            vf = verified_findings[best["idx"]]
            if best["dec_ok"]:
                exact_decision_hits += 1
            if best["ev_complete"]:
                complete_evidence_hits += 1
            if best["full_supported"]:
                supported_discoveries += 1
                if item.get("requires_cross_doc"):
                    cross_doc_supported += 1
                if item["category"] == "revision_applicability":
                    rev_app_supported += 1
                if item["expected_decision"] == "INSUFFICIENT_EVIDENCE":
                    insuff_supported += 1
                miss_cause = None
            else:
                # 5-class miss root-cause diagnosis
                if not all_ev_in_ctx:
                    miss_cause = "evidence_not_retrieved"
                elif item.get("requires_cross_doc") and best["ev_partial"] and not best["ev_complete"]:
                    miss_cause = "cross_doc_missed"
                elif best["dec_ok"] and not best["ev_complete"]:
                    miss_cause = "improperly_cited"
                elif best["dec_ok"] and not best["app_ok"]:
                    miss_cause = "applicability_missed"
                else:
                    miss_cause = "retrieved_but_misunderstood"
                review_queue.append({
                    "item_id": item["item_id"],
                    "expected_decision": item["expected_decision"],
                    "predicted_decision": vf["finding"].get("decision"),
                    "miss_cause": miss_cause,
                    "affected_requirement": vf["finding"].get("affected_requirement"),
                    "applicability_condition": vf["finding"].get("applicability_condition"),
                })

            per_item_results.append({
                "item_id": item["item_id"],
                "category": item["category"],
                "subsystem": item["subsystem"],
                "expected_decision": item["expected_decision"],
                "requires_cross_doc": bool(item.get("requires_cross_doc")),
                "evidence_groups_in_context": ev_group_avail,
                "evidence_in_context": all_ev_in_ctx,
                "matched_finding_id": vf["finding"].get("finding_id"),
                "predicted_decision": vf["finding"].get("decision"),
                "decision_exact": best["dec_ok"],
                "applicability_ok": best["app_ok"],
                "evidence_complete": best["ev_complete"],
                "supported_discovery": best["full_supported"],
                "miss_cause": miss_cause,
                "citations_checked": vf["citations_checked"],
                "finding": vf["finding"],
            })
        else:
            miss_cause = "evidence_not_retrieved" if not all_ev_in_ctx else "retrieved_but_misunderstood"
            per_item_results.append({
                "item_id": item["item_id"],
                "category": item["category"],
                "subsystem": item["subsystem"],
                "expected_decision": item["expected_decision"],
                "requires_cross_doc": bool(item.get("requires_cross_doc")),
                "evidence_groups_in_context": ev_group_avail,
                "evidence_in_context": all_ev_in_ctx,
                "matched_finding_id": None,
                "predicted_decision": "MISSED",
                "decision_exact": False,
                "applicability_ok": False,
                "evidence_complete": False,
                "supported_discovery": False,
                "miss_cause": miss_cause,
                "citations_checked": [],
                "finding": None,
            })

    # Separate true duplicates/secondary splits of matched ACTION_REQUIRED items from other unmatched findings
    secondary_gt_splits: List[int] = []
    matched_action_gt_items = [
        it for it in gt_items
        if it["expected_decision"] == "ACTION_REQUIRED"
        and any(r["item_id"] == it["item_id"] and r["matched_finding_id"] is not None for r in per_item_results)
    ]
    for idx, vf in enumerate(verified_findings):
        if idx in matched_finding_indices:
            continue
        if vf["finding"].get("decision") == "ACTION_REQUIRED" and vf["any_citation_valid"]:
            if any(_matches_group_list(vf["blob"], it["identification_groups"]) for it in matched_action_gt_items):
                secondary_gt_splits.append(idx)
    secondary_split_ids = {verified_findings[i]["finding"].get("finding_id") for i in secondary_gt_splits}

    # False-positive & Negative-control audit (v2):
    # - Requires trap-specific AND-of-ORs (`required_groups` or V1_REFINED_TRAP_GROUPS) so valid unkeyed
    #   discoveries in unrelated subsystems do not trigger false alarms.
    # - Excludes matched ACTION_REQUIRED items and their secondary splits.
    action_findings = [vf for vf in verified_findings if vf["finding"].get("decision") == "ACTION_REQUIRED"]
    action_gt_ids = {it["item_id"] for it in gt_items if it["expected_decision"] == "ACTION_REQUIRED"}
    supported_action_hits = sum(
        1 for r in per_item_results if r["item_id"] in action_gt_ids and r["supported_discovery"]
    )

    nc_false_alarms = []
    for trap in nc_traps:
        trap_groups = trap.get("required_groups") or V1_REFINED_TRAP_GROUPS.get(trap["id"])
        for vf in action_findings:
            fid = vf["finding"].get("finding_id")
            if fid in secondary_split_ids:
                continue
            matched_action_gt = any(
                r["matched_finding_id"] == fid and r["item_id"] in action_gt_ids
                for r in per_item_results
            )
            if matched_action_gt:
                continue
            target_text = (
                str(vf["finding"].get("affected_requirement", "")) + " " +
                str(vf["finding"].get("recommended_review", ""))
            ).lower()
            if trap_groups:
                hit = _matches_group_list(target_text, trap_groups)
            else:
                hit = any(re.search(rf"(?<![a-z0-9_]){re.escape(kw.lower())}(?![a-z0-9_])", target_text) for kw in trap.get("keywords", []))
            if hit:
                nc_false_alarms.append({
                    "trap_id": trap["id"],
                    "description": trap["description"],
                    "finding_id": fid,
                    "affected_requirement": vf["finding"].get("affected_requirement"),
                })
                break

    unmatched_extra_verified = []
    unmatched_extra_unsupported = []
    split_or_trap_fids = secondary_split_ids | {fa["finding_id"] for fa in nc_false_alarms}
    for idx, vf in enumerate(verified_findings):
        if idx in matched_finding_indices:
            continue
        f = vf["finding"]
        if f.get("decision") == "ACTION_REQUIRED" and f.get("finding_id") not in split_or_trap_fids:
            entry = {
                "finding_id": f.get("finding_id"),
                "affected_requirement": f.get("affected_requirement"),
                "recommended_review": f.get("recommended_review"),
                "citations": [(cr["doc_code"], cr["cited_page"], cr["status"]) for cr in vf["citations_checked"]],
            }
            if vf["any_citation_valid"]:
                unmatched_extra_verified.append(entry)
                review_queue.append({
                    "item_id": "EXTRA_UNKEYED",
                    "expected_decision": "UNKEYED_REVIEW",
                    "predicted_decision": "ACTION_REQUIRED",
                    "miss_cause": "extra_verified_action_candidate",
                    **entry,
                })
            else:
                unmatched_extra_unsupported.append(entry)

    unmatched_action_fps = sum(
        1
        for idx, vf in enumerate(verified_findings)
        if vf["finding"].get("decision") == "ACTION_REQUIRED"
        and idx not in matched_finding_indices
        and idx not in secondary_gt_splits
    )
    wrong_action_on_non_action_gt = sum(
        1
        for r in per_item_results
        if r["expected_decision"] != "ACTION_REQUIRED" and r["predicted_decision"] == "ACTION_REQUIRED"
    )
    total_false_positives = unmatched_action_fps + wrong_action_on_non_action_gt
    definite_false_positives = len(nc_false_alarms) + wrong_action_on_non_action_gt + len(unmatched_extra_unsupported)

    n_gt = len(gt_items)
    n_action_gt = len(action_gt_ids)
    n_findings = len(findings)
    recall = supported_discoveries / max(1, n_gt)
    action_recall = supported_action_hits / max(1, n_action_gt)
    # Strict Precision over all emitted findings (penalizing verbose/extra outputs)
    precision = supported_discoveries / max(1, n_findings)
    action_precision = supported_action_hits / max(1, len(action_findings))
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    action_f1 = (2 * action_precision * action_recall / (action_precision + action_recall)) if (action_precision + action_recall) else 0.0
    # Adjusted precision (audited separately: excludes duplicate splits & verbatim-verified extra action candidates pending review)
    adj_denom = max(1, n_findings - len(secondary_gt_splits) - len(unmatched_extra_verified))
    adjusted_precision = round(min(1.0, supported_discoveries / adj_denom), 4)

    miss_taxonomy = Counter(r["miss_cause"] for r in per_item_results if r["miss_cause"])

    return {
        "scorer_version": "change_impact_v2_multidoc",
        "items_total": n_gt,
        "action_items_total": n_action_gt,
        "findings_emitted": n_findings,
        "supported_discoveries": supported_discoveries,
        "supported_discovery_recall": round(recall, 4),
        "supported_discovery_precision": round(precision, 4),
        "adjusted_discovery_precision": adjusted_precision,
        "supported_discovery_f1": round(f1, 4),
        "action_supported_hits": supported_action_hits,
        "action_recall": round(action_recall, 4),
        "action_precision": round(action_precision, 4),
        "action_f1": round(action_f1, 4),
        "exact_decision_hits": exact_decision_hits,
        "exact_decision_accuracy": round(exact_decision_hits / max(1, n_gt), 4),
        "complete_evidence_chain_hits": complete_evidence_hits,
        "complete_evidence_chain_accuracy": round(complete_evidence_hits / max(1, n_gt), 4),
        "cross_doc_total": cross_doc_total,
        "cross_doc_supported": cross_doc_supported,
        "cross_doc_discovery_recall": round(cross_doc_supported / max(1, cross_doc_total), 4),
        "revision_applicability_total": rev_app_total,
        "revision_applicability_supported": rev_app_supported,
        "revision_applicability_accuracy": round(rev_app_supported / max(1, rev_app_total), 4),
        "insufficient_evidence_total": insuff_total,
        "insufficient_evidence_supported": insuff_supported,
        "abstention_uncertainty_quality": round(insuff_supported / max(1, insuff_total), 4),
        "negative_control_traps_total": len(nc_traps),
        "negative_control_false_alarms_count": len(nc_false_alarms),
        "negative_control_accuracy": round((len(nc_traps) - len(nc_false_alarms)) / max(1, len(nc_traps)), 4),
        "negative_control_false_alarms": nc_false_alarms,
        "secondary_gt_splits_count": len(secondary_gt_splits),
        "extra_verified_action_count": len(unmatched_extra_verified),
        "extra_verified_action_candidates": unmatched_extra_verified,
        "definite_false_positives": definite_false_positives,
        "false_positives_total": total_false_positives,
        "false_positive_rate": round(definite_false_positives / max(1, len(action_findings)), 4),
        "citations_total": total_cits,
        "citations_valid": valid_cits,
        "citation_validity": round(valid_cits / max(1, total_cits), 4),
        "exact_page_citations": exact_page_cits,
        "exact_page_citation_accuracy": round(exact_page_cits / max(1, total_cits), 4),
        "unsupported_claims_count": unsupported_findings,
        "unsupported_claim_rate": round(unsupported_findings / max(1, n_findings), 4),
        "duplicate_matches": duplicate_matches + len(secondary_gt_splits),
        "duplicate_finding_rate": round((duplicate_matches + len(secondary_gt_splits)) / max(1, n_findings), 4),
        "miss_root_cause_counts": dict(miss_taxonomy),
        "per_item": per_item_results,
        "review_queue": review_queue,
    }


def _format_blind_prompt(inp: dict, kept_units: List[dict]) -> str:
    corpus = "".join(u["text"] for u in kept_units)
    return (
        f"{inp['ecr_text']}\n\n"
        f"=== BOARD BASELINE DESIGN DOSSIER ===\n{inp['board_baseline_dossier']}\n\n"
        f"=== OFFICIAL MANUFACTURER DOCUMENTATION ===\n{corpus}"
    )


def _format_blind_prompt_v2(inp: dict, kept_units: List[dict]) -> str:
    corpus = "".join(u["text"] for u in kept_units)
    return (
        f"{inp['ecr_text']}\n\n"
        f"=== BOARD BASELINE DESIGN DOSSIER ===\n{inp['board_baseline_dossier']}\n\n"
        f"=== OFFICIAL MANUFACTURER DOCUMENTATION ===\n{corpus}\n\n"
        f"=== AUDIT TASK REMINDER (BLIND, NO EXTERNAL CHECKLIST) ===\n"
        f"Target Device: {inp['target_device']} ({inp['target_silicon_revision']}). "
        "Re-check every change, BOM line, C register write, linker section, and crystal/power parameter in the ECR/Dossier above "
        "across ALL supplied documents (RM*, DS*, ES*, AN*). Unify all cross-document citations for each topic into ONE finding, "
        "ensure every quote is >=25 contiguous verbatim characters (no '...'), and verify revision applicability before deciding."
    )


def _filter_unverified_findings(findings: List[dict], docs_cache: Dict[str, List[dict]]) -> Tuple[List[dict], dict]:
    """Deterministically drop findings with zero verbatim-verified PDF citations (ClauseWake/DriftRead precision gate)."""
    kept = []
    dropped = []
    for f in findings:
        cits = f.get("citations") or []
        valid_any = False
        for c in cits:
            dc = str(c.get("doc_code", "")).upper().strip()
            pg = int(c.get("page") or 0)
            qt = str(c.get("quote") or "")
            pages = docs_cache.get(dc)
            if not pages:
                continue
            chk = verify_quote_in_pages(pages, qt, cited_page=pg)
            if chk["status"] in ("verified", "wrong_page"):
                valid_any = True
                break
        if valid_any:
            kept.append(f)
        else:
            dropped.append({"finding_id": f.get("finding_id"), "affected_requirement": f.get("affected_requirement")})
    return kept, {"pre_filter_findings_count": len(findings), "dropped_unverified_count": len(dropped), "dropped_unverified": dropped}


def _build_mechanical_audit_notes(findings: List[dict], docs_cache: Dict[str, List[dict]]) -> str:
    """Build strictly blind mechanical verification feedback from Pass 1 (zero answer-key access)."""
    lines = []
    for f in findings:
        fid = f.get("finding_id", "?")
        req = f.get("affected_requirement", "")
        cits = f.get("citations") or []
        doc_codes = sorted({str(c.get("doc_code", "")).upper().strip() for c in cits if c.get("doc_code")})
        bad_cits = []
        for c in cits:
            dc = str(c.get("doc_code", "")).upper().strip()
            pg = int(c.get("page") or 0)
            qt = str(c.get("quote") or "")
            pages = docs_cache.get(dc)
            if not pages:
                bad_cits.append(f"unknown doc_code={dc}")
            else:
                chk = verify_quote_in_pages(pages, qt, cited_page=pg)
                if chk["status"] not in ("verified", "wrong_page"):
                    bad_cits.append(f"{dc} p.{pg} [{chk['status']}]: {qt[:60]!r}")
                elif chk["status"] == "wrong_page":
                    bad_cits.append(f"{dc} cited p.{pg} but exact quote is on p.{chk.get('matched_page')}")
        flags = []
        if bad_cits:
            flags.append("CITATION_REPAIR_NEEDED: " + "; ".join(bad_cits))
        if len(doc_codes) < 2:
            flags.append(f"SINGLE_DOC_ONLY ({doc_codes[0] if doc_codes else 'none'}): check if DS/RM/ES/AN adds paired limits or consolidation")
        lines.append(f"- {fid} [{f.get('decision')}] {req} | docs={doc_codes} | " + (" ; ".join(flags) if flags else "quotes verified"))
    return "\n".join(lines)


def run_method(
    scenario_id: str,
    method: str,
    inp: dict,
    key: dict,
    units: List[dict],
    docs_cache: Dict[str, List[dict]],
    index: dict,
    effort: str = "low",
    force: bool = False,
) -> dict:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    out_path = OUT_DIR / f"{scenario_id}__{method}.json"
    if out_path.is_file() and not force:
        existing = json.loads(out_path.read_text(encoding="utf-8"))
        m = existing["metrics"]
        print(
            f"[ci-bench] cached {out_path.name}: supported={m['supported_discoveries']}/{m['items_total']} "
            f"(action={m['action_supported_hits']}/{m['action_items_total']}, nc_fp={m['negative_control_false_alarms_count']}/{m['negative_control_traps_total']})"
        )
        return existing

    t0 = time.perf_counter()
    requests_count = 0
    total_prompt_tok = 0
    total_cached_tok = 0
    total_completion_tok = 0
    max_single_call_tok = 0
    sel_meta: dict = {}
    included_set: Optional[Set[Tuple[str, int]]] = None
    findings: List[dict] = []
    req_sha = ""
    resp_sha = ""

    if method == "iterative_agentic":
        # Pass 1: initial 64K hybrid retrieval -> ask Savant for missing search queries
        kept1, meta1 = select_units_for_method("iterative_pass1_64k", inp, units, index)
        p1_prompt = _format_blind_prompt(inp, kept1)
        print(f"[ci-bench] {scenario_id} | iterative_agentic Pass 1 (~{count_tokens(p1_prompt):,} tok) ...", flush=True)
        r1 = call_savant(
            system_prompt=AGENTIC_PASS1_PROMPT,
            user_text=p1_prompt,
            schema_name="agentic_followup_queries",
            json_schema=AGENTIC_QUERY_SCHEMA,
            reasoning_effort=effort,
            max_tokens=16384,
            prompt_cache_key=f"ci_{scenario_id}_ag_p1",
        )
        requests_count += 1
        total_prompt_tok += r1["prompt_tokens"]
        total_cached_tok += r1["cached_tokens"]
        total_completion_tok += r1["completion_tokens"]
        max_single_call_tok = max(max_single_call_tok, r1["prompt_tokens"])
        follow_qs = (r1.get("parsed") or {}).get("follow_up_queries", [])[:14]

        # Pass 2: retrieve 128K combining blind baseline queries + agentic follow-up queries
        kept2, meta2 = select_units_for_method("iterative_pass2_128k", inp, units, index, extra_queries=follow_qs)
        included_set = {(u["doc_code"], u["page"]) for u in kept2}
        p2_prompt = _format_blind_prompt(inp, kept2)
        print(
            f"[ci-bench] {scenario_id} | iterative_agentic Pass 2 ({len(follow_qs)} new queries, ~{count_tokens(p2_prompt):,} tok) ...",
            flush=True,
        )
        r2 = call_savant(
            system_prompt=SYSTEM_PROMPT,
            user_text=p2_prompt,
            schema_name="engineering_change_impact",
            json_schema=CHANGE_IMPACT_SCHEMA,
            reasoning_effort=effort,
            max_tokens=65536,
            prompt_cache_key=f"ci_{scenario_id}_ag_p2",
        )
        requests_count += 1
        total_prompt_tok += r2["prompt_tokens"]
        total_cached_tok += r2["cached_tokens"]
        total_completion_tok += r2["completion_tokens"]
        max_single_call_tok = max(max_single_call_tok, r2["prompt_tokens"])
        findings = (r2.get("parsed") or {}).get("findings", [])
        req_sha, resp_sha = r2["request_sha256"], r2["response_sha256"]
        sel_meta = {
            **meta2,
            "strategy": "iterative_2pass_agentic_128k",
            "pass1_pages": len(kept1),
            "generated_queries": follow_qs,
        }

    elif method == "doc_by_doc":
        chunk_tok = 160_000 if len(units) < 2000 else 320_000
        chunks: List[List[dict]] = []
        cur: List[dict] = []
        ct = 0
        for u in units:
            if cur and (ct + u["tokens"] > chunk_tok or cur[-1]["doc_code"] != u["doc_code"]):
                chunks.append(cur)
                cur = []
                ct = 0
            cur.append(u)
            ct += u["tokens"]
        if cur:
            chunks.append(cur)

        all_notes: List[dict] = []
        for ci, ch in enumerate(chunks, 1):
            dc = ch[0]["doc_code"]
            p_start, p_end = ch[0]["page"], ch[-1]["page"]
            sprompt = (
                f"{inp['ecr_text']}\n\n=== BOARD BASELINE ===\n{inp['board_baseline_dossier']}\n\n"
                f"=== MANUAL SLICE {ci}/{len(chunks)}: {dc} PAGES {p_start}-{p_end} ===\n"
                + "".join(u["text"] for u in ch)
            )
            print(f"  [doc_by_doc] {scenario_id} slice {ci}/{len(chunks)} ({dc} p.{p_start}-{p_end}, ~{count_tokens(sprompt):,} tok) ...", flush=True)
            rc = call_savant(
                system_prompt=SLICE_SYSTEM_PROMPT,
                user_text=sprompt,
                schema_name="change_impact_slice_notes",
                json_schema=SLICE_NOTES_SCHEMA,
                reasoning_effort=effort,
                max_tokens=49152,
                prompt_cache_key=f"ci_{scenario_id}_slice_{ci}",
            )
            requests_count += 1
            total_prompt_tok += rc["prompt_tokens"]
            total_cached_tok += rc["cached_tokens"]
            total_completion_tok += rc["completion_tokens"]
            max_single_call_tok = max(max_single_call_tok, rc["prompt_tokens"])
            all_notes.extend((rc.get("parsed") or {}).get("notes", []))

        synth_prompt = (
            f"{inp['ecr_text']}\n\n=== BOARD BASELINE ===\n{inp['board_baseline_dossier']}\n\n"
            f"=== COLLECTED EVIDENCE NOTES FROM {len(chunks)} ISOLATED SLICES ===\n"
            f"{json.dumps(all_notes, indent=2, ensure_ascii=False)}\n\n"
            "Synthesize the complete Engineering Change-Impact Audit from the slice notes above."
        )
        print(f"  [doc_by_doc] {scenario_id} synthesis ({len(all_notes)} notes, ~{count_tokens(synth_prompt):,} tok) ...", flush=True)
        rs = call_savant(
            system_prompt=SYSTEM_PROMPT,
            user_text=synth_prompt,
            schema_name="engineering_change_impact",
            json_schema=CHANGE_IMPACT_SCHEMA,
            reasoning_effort=effort,
            max_tokens=65536,
            prompt_cache_key=f"ci_{scenario_id}_synth",
        )
        requests_count += 1
        total_prompt_tok += rs["prompt_tokens"]
        total_cached_tok += rs["cached_tokens"]
        total_completion_tok += rs["completion_tokens"]
        max_single_call_tok = max(max_single_call_tok, rs["prompt_tokens"])
        findings = (rs.get("parsed") or {}).get("findings", [])
        req_sha, resp_sha = rs["request_sha256"], rs["response_sha256"]
        sel_meta = {
            "strategy": "doc_by_doc_map_reduce",
            "num_slices": len(chunks),
            "slice_budget_tokens": chunk_tok,
            "notes_extracted": len(all_notes),
            "pages_included": len(units),
            "pages_total": len(units),
        }

    elif method == "full_audited":
        kept, sel_meta = select_units_for_method(method, inp, units, index)
        included_set = None
        prefix_prompt = _format_blind_prompt_v2(inp, kept)
        cons_path = OUT_DIR / f"{scenario_id}__full_consolidated.json"
        if cons_path.is_file() and not force:
            c_rec = json.loads(cons_path.read_text(encoding="utf-8"))
            cu = c_rec["usage"]
            requests_count += int(cu.get("requests", 1))
            total_prompt_tok += int(cu.get("input_tokens_total", 0))
            total_cached_tok += int(cu.get("cached_tokens", 0))
            total_completion_tok += int(cu.get("output_tokens_total", 0))
            max_single_call_tok = max(max_single_call_tok, int(cu.get("max_single_call_tokens", 0)))
            p1_findings = c_rec.get("raw_findings", [])
            print(f"[ci-bench] {scenario_id} | full_audited reusing cached Pass 1 ({len(p1_findings)} findings) ...", flush=True)
        else:
            print(
                f"[ci-bench] {scenario_id} | full_audited Pass 1 (effort=medium, pages={len(kept)}/{len(units)}, ~{count_tokens(prefix_prompt):,} tok) ...",
                flush=True,
            )
            r1 = call_savant(
                system_prompt=SYSTEM_PROMPT_V2,
                user_text=prefix_prompt,
                schema_name="engineering_change_impact",
                json_schema=CHANGE_IMPACT_SCHEMA,
                reasoning_effort="medium",
                max_tokens=131072,
                prompt_cache_key=f"ci_{scenario_id}_full_consolidated",
                timeout_s=1200.0,
            )
            requests_count += 1
            total_prompt_tok += r1["prompt_tokens"]
            total_cached_tok += r1["cached_tokens"]
            total_completion_tok += r1["completion_tokens"]
            max_single_call_tok = max(max_single_call_tok, r1["prompt_tokens"])
            p1_findings = (r1.get("parsed") or {}).get("findings", [])

        audit_notes = _build_mechanical_audit_notes(p1_findings, docs_cache)
        p2_prompt = (
            prefix_prompt
            + "\n\n=== PASS 1 DRAFT FINDINGS & MECHANICAL VERIFIER NOTES ===\n"
            + json.dumps(p1_findings, indent=2, ensure_ascii=False)
            + "\n\n=== DETERMINISTIC VERIFICATION FLAGS ===\n"
            + audit_notes
        )
        print(
            f"[ci-bench] {scenario_id} | full_audited Pass 2 KV-cached ({len(p1_findings)} draft findings, ~{count_tokens(p2_prompt):,} tok) ...",
            flush=True,
        )
        r2 = call_savant(
            system_prompt=AUDIT_REPAIR_PROMPT,
            user_text=p2_prompt,
            schema_name="engineering_change_impact",
            json_schema=CHANGE_IMPACT_SCHEMA,
            reasoning_effort="medium",
            max_tokens=131072,
            prompt_cache_key=f"ci_{scenario_id}_full_consolidated",
            timeout_s=1200.0,
        )
        requests_count += 1
        total_prompt_tok += r2["prompt_tokens"]
        total_cached_tok += r2["cached_tokens"]
        total_completion_tok += r2["completion_tokens"]
        max_single_call_tok = max(max_single_call_tok, r2["prompt_tokens"])
        raw_p2 = (r2.get("parsed") or {}).get("findings", [])
        findings, qgate = _filter_unverified_findings(raw_p2, docs_cache)
        req_sha, resp_sha = r2["request_sha256"], r2["response_sha256"]
        sel_meta = {**sel_meta, "strategy": "full_audited_2pass_kv_cached", "pass1_findings_count": len(p1_findings), **qgate}

    elif method == "iterative_agentic_v2":
        kept1, meta1 = select_units_for_method("iterative_pass1_64k", inp, units, index)
        p1_prompt = _format_blind_prompt(inp, kept1)
        print(f"[ci-bench] {scenario_id} | iterative_agentic_v2 Pass 1 (~{count_tokens(p1_prompt):,} tok) ...", flush=True)
        r1 = call_savant(
            system_prompt=AGENTIC_PASS1_PROMPT,
            user_text=p1_prompt,
            schema_name="agentic_followup_queries",
            json_schema=AGENTIC_QUERY_SCHEMA,
            reasoning_effort="medium",
            max_tokens=16384,
            prompt_cache_key=f"ci_{scenario_id}_ag2_p1",
        )
        requests_count += 1
        total_prompt_tok += r1["prompt_tokens"]
        total_cached_tok += r1["cached_tokens"]
        total_completion_tok += r1["completion_tokens"]
        max_single_call_tok = max(max_single_call_tok, r1["prompt_tokens"])
        follow_qs = (r1.get("parsed") or {}).get("follow_up_queries", [])[:14]

        kept2, meta2 = select_units_for_method("iterative_pass2_128k", inp, units, index, extra_queries=follow_qs)
        included_set = {(u["doc_code"], u["page"]) for u in kept2}
        p2_prompt = _format_blind_prompt_v2(inp, kept2)
        print(f"[ci-bench] {scenario_id} | iterative_agentic_v2 Pass 2 (effort=medium, {len(follow_qs)} queries, ~{count_tokens(p2_prompt):,} tok) ...", flush=True)
        r2 = call_savant(
            system_prompt=SYSTEM_PROMPT_V2,
            user_text=p2_prompt,
            schema_name="engineering_change_impact",
            json_schema=CHANGE_IMPACT_SCHEMA,
            reasoning_effort="medium",
            max_tokens=131072,
            prompt_cache_key=f"ci_{scenario_id}_ag2_p2",
        )
        requests_count += 1
        total_prompt_tok += r2["prompt_tokens"]
        total_cached_tok += r2["cached_tokens"]
        total_completion_tok += r2["completion_tokens"]
        max_single_call_tok = max(max_single_call_tok, r2["prompt_tokens"])
        raw_f = (r2.get("parsed") or {}).get("findings", [])
        findings, qgate = _filter_unverified_findings(raw_f, docs_cache)
        req_sha, resp_sha = r2["request_sha256"], r2["response_sha256"]
        sel_meta = {**meta2, "strategy": "iterative_2pass_agentic_v2_128k", "pass1_pages": len(kept1), "generated_queries": follow_qs, **qgate}

    else:
        v2_alias = {"bm25_128k_v2": "bm25_128k_expanded", "section_aware_v2": "section_aware_128k", "full_consolidated": "full"}
        base_m = v2_alias.get(method, method)
        is_v2_pipe = method in ("full_consolidated", "bm25_128k_v2", "section_aware_v2")
        eff_used = "medium" if (method in ("full_medium", "full_consolidated") or is_v2_pipe) else effort
        kept, sel_meta = select_units_for_method(base_m, inp, units, index)
        included_set = None if base_m == "full" else {(u["doc_code"], u["page"]) for u in kept}
        prompt = _format_blind_prompt_v2(inp, kept) if is_v2_pipe else _format_blind_prompt(inp, kept)
        sys_p = SYSTEM_PROMPT_V2 if is_v2_pipe else SYSTEM_PROMPT
        print(
            f"[ci-bench] {scenario_id} | method={method} (effort={eff_used}) | "
            f"pages={len(kept)}/{len(units)} | est_tokens={count_tokens(prompt):,} ...",
            flush=True,
        )
        r = call_savant(
            system_prompt=sys_p,
            user_text=prompt,
            schema_name="engineering_change_impact",
            json_schema=CHANGE_IMPACT_SCHEMA,
            reasoning_effort=eff_used,
            max_tokens=131072,
            prompt_cache_key=f"ci_{scenario_id}_{method}",
            timeout_s=1200.0,
        )
        requests_count = 1
        total_prompt_tok = r["prompt_tokens"]
        total_cached_tok = r["cached_tokens"]
        total_completion_tok = r["completion_tokens"]
        max_single_call_tok = r["prompt_tokens"]
        raw_f = (r.get("parsed") or {}).get("findings", [])
        if is_v2_pipe:
            findings, qgate = _filter_unverified_findings(raw_f, docs_cache)
            sel_meta = {**sel_meta, **qgate}
        else:
            findings = raw_f
        req_sha, resp_sha = r["request_sha256"], r["response_sha256"]

    scored = score_blind_findings(key, findings, docs_cache, included_pages_set=included_set)
    rec = {
        "scenario_id": scenario_id,
        "method": method,
        "model": "subq-savant-1.4",
        "reasoning_effort": "medium" if method in ("full_medium", "full_consolidated", "full_audited", "iterative_agentic_v2", "bm25_128k_v2", "section_aware_v2") else effort,
        "timestamp_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "selection": sel_meta,
        "usage": {
            "requests": requests_count,
            "input_tokens_total": total_prompt_tok,
            "max_single_call_tokens": max_single_call_tok,
            "cached_tokens": total_cached_tok,
            "output_tokens_total": total_completion_tok,
            "elapsed_s": round(time.perf_counter() - t0, 2),
            "estimated_cost_usd": 0.0,
            "pricing_note": "SubQ Savant API is free ($0.00) during the Dec 2026 competition period (verified on subq.ai/pricing).",
        },
        "request_sha256": req_sha,
        "response_sha256": resp_sha,
        "raw_findings": findings,
        "metrics": scored,
    }
    out_path.write_text(json.dumps(rec, indent=2), encoding="utf-8")
    m = scored
    print(
        f"[ci-bench] DONE {scenario_id}::{method} | tok={total_prompt_tok:,} (max={max_single_call_tok:,}) "
        f"el={rec['usage']['elapsed_s']}s | supported={m['supported_discoveries']}/{m['items_total']} "
        f"(R={m['supported_discovery_recall']}, P={m['supported_discovery_precision']}, F1={m['supported_discovery_f1']}) | "
        f"action={m['action_supported_hits']}/{m['action_items_total']} | "
        f"nc_fp={m['negative_control_false_alarms_count']}/{m['negative_control_traps_total']} | "
        f"cit_valid={m['citations_valid']}/{m['citations_total']} | misses={m['miss_root_cause_counts']}",
        flush=True,
    )
    return rec


def rescore_all() -> dict:
    """Deterministically re-score all saved Change-Impact runs and refresh blinded review queue & summary."""
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    summary = {"scenarios": {}}
    blinded_queue = []
    blind_counter = 1

    for sid in SCENARIO_MAP:
        inp, key = load_scenario(sid)
        units, docs_cache = build_page_units(inp["family"], inp["corpus_docs"])
        index = _precompute_index(units)
        s_rows = []
        for p in sorted(OUT_DIR.glob(f"{sid}__*.json")):
            rec = json.loads(p.read_text(encoding="utf-8"))
            method = rec["method"]
            if method in ("doc_by_doc", "full", "full_medium", "full_consolidated", "full_audited"):
                inc_set = None
            elif method in ("iterative_agentic", "iterative_agentic_v2"):
                follow_qs = (rec.get("selection") or {}).get("generated_queries", [])
                kept, _ = select_units_for_method("iterative_pass2_128k", inp, units, index, extra_queries=follow_qs)
                inc_set = {(u["doc_code"], u["page"]) for u in kept}
            else:
                v2_alias = {"bm25_128k_v2": "bm25_128k_expanded", "section_aware_v2": "section_aware_128k"}
                kept, _ = select_units_for_method(v2_alias.get(method, method), inp, units, index)
                inc_set = {(u["doc_code"], u["page"]) for u in kept}
            # Recover raw findings from existing scored per_item + review or original findings if stored
            # Note: store raw_findings on new runs; if rescored on saved runs, use stored findings
            raw_f = rec.get("raw_findings")
            if raw_f is not None:
                rec["metrics"] = score_blind_findings(key, raw_f, docs_cache, included_pages_set=inc_set)
                p.write_text(json.dumps(rec, indent=2), encoding="utf-8")
            m = rec["metrics"]
            for q in m.get("review_queue", []):
                blinded_queue.append({"blind_id": f"BLIND-{blind_counter:03d}", "scenario_id": sid, **q})
                blind_counter += 1
            s_rows.append({
                "method": method,
                "usage": rec["usage"],
                "selection": {k: v for k, v in rec["selection"].items() if k != "generated_queries"},
                "metrics": {k: v for k, v in m.items() if k not in ("per_item", "review_queue")},
            })
        summary["scenarios"][sid] = s_rows

    (OUT_DIR / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    (OUT_DIR / "blinded_review_queue.json").write_text(json.dumps(blinded_queue, indent=2), encoding="utf-8")
    return summary


def main() -> None:
    ensure_dirs()
    ap = argparse.ArgumentParser(description="SiliconProof Blind Engineering Change-Impact Benchmark")
    ap.add_argument("--scenarios", nargs="+", default=list(SCENARIO_MAP.keys()))
    ap.add_argument(
        "--methods",
        nargs="+",
        default=[
            "bm25_64k",
            "bm25_128k_expanded",
            "hybrid_128k",
            "section_aware_128k",
            "domain_aware_errata_rag",
            "iterative_agentic",
            "window_512k",
            "doc_by_doc",
            "full",
        ],
    )
    ap.add_argument("--effort", default="low", choices=["low", "medium"])
    ap.add_argument("--freeze-and-verify", "--freeze-only", dest="freeze_and_verify", action="store_true")
    ap.add_argument("--rescore-only", action="store_true")
    ap.add_argument("--coverage-only", action="store_true")
    ap.add_argument("--force", action="store_true")
    args = ap.parse_args()

    if args.rescore_only:
        freeze_and_verify_scenarios()
        rescore_all()
        return

    manifest = freeze_and_verify_scenarios(args.scenarios)
    if args.freeze_and_verify:
        return

    for sid in args.scenarios:
        inp, key = load_scenario(sid)
        units, docs_cache = build_page_units(inp["family"], inp["corpus_docs"])
        index = _precompute_index(units)

        if args.coverage_only:
            print(f"\n=== LOCAL RETRIEVAL COVERAGE AUDIT: {sid} ({len(units)} pages) ===")
            for m in ["bm25_64k", "bm25_128k_expanded", "hybrid_128k", "section_aware_128k", "domain_aware_errata_rag", "window_512k", "full"]:
                kept, meta = select_units_for_method(m, inp, units, index)
                pset = {(u["doc_code"], u["page"]) for u in kept}
                avail = []
                miss = []
                for it in key["items"]:
                    ok = all(any((eg["doc_code"], p) in pset for p in eg["acceptable_pages"]) for eg in it["required_evidence_groups"])
                    (avail if ok else miss).append(it["item_id"])
                print(f"  {m:24s} | pg={len(kept):4d}/{len(units)} | tok={sum(u['tokens'] for u in kept):9,d} | gov_avail={len(avail):2d}/{len(key['items'])} | missing={miss}")
            continue

        for method in args.methods:
            run_method(sid, method, inp, key, units, docs_cache, index, effort=args.effort, force=args.force)

    if not args.coverage_only:
        rescore_all()


if __name__ == "__main__":
    main()
