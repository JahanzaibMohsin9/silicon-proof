"""Competitive matched-budget baselines and context-length ablations for SiliconProof."""

from __future__ import annotations

import math
import re
from collections import Counter
from typing import Dict, List, Optional

from rank_bm25 import BM25Okapi

from .pdf_store import count_tokens


def tokenize_code_and_doc(text: str) -> List[str]:
    """Split camelCase/snake_case hardware identifiers and prose into search terms."""
    parts = re.findall(r"[A-Za-z0-9_]+", text)
    out: List[str] = []
    for p in parts:
        low = p.lower()
        out.append(low)
        if "_" in low:
            out.extend(sub for sub in low.split("_") if len(sub) >= 2)
    return [t for t in out if len(t) >= 2]


def extract_driver_queries(focus_units: List[dict]) -> List[str]:
    """Generate automatic search queries from target firmware files without touching ground truth."""
    queries: List[str] = []
    for u in focus_units:
        txt = u["text"]
        # Extract LL_/HAL_/SPI_/I2C_/RCC_/OSPI_/PWR_/DMA_/ICACHE_/DCACHE identifiers
        syms = re.findall(
            r"\b(?:LL_[A-Z0-9_]+|HAL_[A-Z0-9_]+|CONFIG_SOC_[A-Z0-9_]+|"
            r"(?:SPI|I2C|OSPI|OCTOSPI|DMA|RCC|PWR|USART|UART|ICACHE|DCACHE|VENC|ADC)_[A-Z0-9_]+)\b",
            txt,
        )
        top_syms = [k for k, _ in Counter(syms).most_common(18)]
        fname = u["doc"].split("/")[-1]
        if top_syms:
            queries.append(f"{fname} " + " ".join(top_syms))
        # Also pull function names + comment nouns
        funcs = re.findall(r"\b[a-z]+_stm32[a-z0-9_]*\b", txt)
        top_funcs = [k for k, _ in Counter(funcs).most_common(12)]
        if top_funcs:
            queries.append(" ".join(top_funcs))
    return queries or ["stm32 peripheral errata workaround register"]


def rank_units_bm25(units: List[dict], queries: List[str]) -> List[dict]:
    """Rank document/code units via BM25Okapi across all queries using RRF."""
    corpus = [tokenize_code_and_doc(u["text"]) for u in units]
    bm25 = BM25Okapi(corpus)
    rrf: Dict[int, float] = {i: 0.0 for i in range(len(units))}
    for q in queries:
        q_toks = tokenize_code_and_doc(q)
        scores = bm25.get_scores(q_toks)
        order = sorted(range(len(units)), key=lambda i: scores[i], reverse=True)
        for rank_idx, doc_idx in enumerate(order[:120], 1):
            rrf[doc_idx] += 1.0 / (60.0 + rank_idx)
    ranked_indices = sorted(range(len(units)), key=lambda i: rrf[i], reverse=True)
    return [units[i] for i in ranked_indices]


def rank_units_hybrid(units: List[dict], queries: List[str]) -> List[dict]:
    """Hybrid BM25 + TF-IDF cosine similarity fused with Reciprocal Rank Fusion (k=60)."""
    corpus = [tokenize_code_and_doc(u["text"]) for u in units]
    bm25 = BM25Okapi(corpus)
    n_docs = max(1, len(corpus))
    df = Counter(tok for doc in corpus for tok in set(doc))
    tfs = [Counter(doc) for doc in corpus]

    def tfidf_vec(tokens: List[str]) -> Dict[str, float]:
        c = Counter(tokens)
        vec: Dict[str, float] = {}
        for t, freq in c.items():
            idf = math.log((n_docs + 1.0) / (df.get(t, 0) + 0.5))
            vec[t] = (1.0 + math.log(freq)) * idf
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        return {k: v / norm for k, v in vec.items()}

    doc_vecs = []
    for c in tfs:
        vec = {}
        for t, freq in c.items():
            idf = math.log((n_docs + 1.0) / (df[t] + 0.5))
            vec[t] = (1.0 + math.log(freq)) * idf
        norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
        doc_vecs.append({k: v / norm for k, v in vec.items()})

    rrf: Dict[int, float] = {i: 0.0 for i in range(len(units))}
    for q in queries:
        q_toks = tokenize_code_and_doc(q)
        b_scores = bm25.get_scores(q_toks)
        b_order = sorted(range(n_docs), key=lambda i: b_scores[i], reverse=True)
        for rank_idx, idx in enumerate(b_order[:120], 1):
            rrf[idx] += 1.0 / (60.0 + rank_idx)

        qv = tfidf_vec(q_toks)
        c_scores = [
            sum(qv[t] * doc_vecs[i].get(t, 0.0) for t in qv)
            for i in range(n_docs)
        ]
        c_order = sorted(range(n_docs), key=lambda i: c_scores[i], reverse=True)
        for rank_idx, idx in enumerate(c_order[:120], 1):
            rrf[idx] += 1.0 / (60.0 + rank_idx)

    ranked_indices = sorted(range(n_docs), key=lambda i: rrf[i], reverse=True)
    return [units[i] for i in ranked_indices]


def build_baseline_bundle(
    full_bundle: dict,
    mode: str,
    focus_files: List[str],
    token_budget: int = 128_000,
    custom_queries: Optional[List[str]] = None,
) -> dict:
    """Build a matched-format prompt from `full_bundle` under a baseline strategy."""
    all_units = full_bundle["all_units"]
    focus_set = set(focus_files)
    focus_units = [u for u in all_units if u["doc"] in focus_set]
    other_fw = [u for u in all_units if u["kind"] in ("firmware", "hal") and u["doc"] not in focus_set]
    doc_units = [u for u in all_units if u["kind"] in ("errata", "manual")]

    if mode == "firmware_only":
        chosen = focus_units + other_fw
        used = sum(u["tokens"] for u in chosen)
        prompt_text = "\n\n".join(u["text"] for u in chosen)
        return {
            "mode": mode,
            "units": chosen,
            "estimated_tokens": used,
            "prompt_text": prompt_text,
            "queries": [],
        }

    queries = custom_queries or extract_driver_queries(focus_units)
    if mode == "bm25":
        ranked_docs = rank_units_bm25(doc_units, queries)
    else:
        ranked_docs = rank_units_hybrid(doc_units, queries)

    # Always keep the target driver focus files, then fill docs + sibling FW inside budget
    chosen = list(focus_units)
    used = sum(u["tokens"] for u in chosen)

    # In window_cap mode (e.g. 200K/512K/1M), preserve full Errata + HAL/FW + ranked RM up to budget
    if mode == "window_cap":
        errata = [u for u in doc_units if u["kind"] == "errata"]
        for u in errata + other_fw:
            if used + u["tokens"] <= token_budget:
                chosen.append(u)
                used += u["tokens"]
        for u in ranked_docs:
            if u["kind"] == "errata":
                continue
            if used + u["tokens"] <= token_budget:
                chosen.append(u)
                used += u["tokens"]
    else:
        # Retrieval mode (bm25 / hybrid / two_pass): split remaining budget across ranked docs + sibling FW
        doc_cap = int((token_budget - used) * 0.78)
        doc_used = 0
        for u in ranked_docs:
            if doc_used + u["tokens"] <= doc_cap and used + u["tokens"] <= token_budget:
                chosen.append(u)
                doc_used += u["tokens"]
                used += u["tokens"]
        for u in other_fw:
            if used + u["tokens"] <= token_budget:
                chosen.append(u)
                used += u["tokens"]

    # Restore natural document order for readability
    order_index = {u["id"]: idx for idx, u in enumerate(all_units)}
    chosen.sort(key=lambda u: order_index.get(u["id"], 999_999))
    prompt_text = "\n\n".join(u["text"] for u in chosen)
    return {
        "mode": mode,
        "units": chosen,
        "estimated_tokens": count_tokens(prompt_text),
        "prompt_text": prompt_text,
        "queries": queries,
    }
