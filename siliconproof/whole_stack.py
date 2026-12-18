"""Unfocused Whole-Stack Blind Discovery Benchmark (No target filename hints)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

from .baselines import rank_units_bm25, rank_units_hybrid
from .benchmark import AUDIT_SCHEMA, SYSTEM_PROMPT
from .config import CASES_DIR, RESULTS_DIR, ensure_dirs
from .packer import load_family_docs, pack_whole_silicon
from .pdf_store import count_tokens
from .savant_client import call_savant
from .verifier import match_ground_truth, verify_finding

GENERIC_QUERIES = {
    "stm32u5": [
        "STM32U5 silicon errata workaround SPI I2C UART DMA OCTOSPI Stop 2 Stop 3",
        "RM0456 register write protect clock enable timeout counter VREFBUF EPOD booster",
        "PLL2 PLL3 HSI48 ICACHE DCACHE DMA channel stream clear flag overrun",
    ],
    "stm32h7": [
        "STM32H7 silicon errata workaround SPI I2C UART DMA TXP EOT TRBUFF",
        "RM0433 register write protect TSIZE CFG1 SPE LIFCR HIFCR clear flag",
        "DMA stream locked USART bufferable transfer HASH interrupt disable",
    ],
}


def build_unfocused_arm(
    full_bundle: dict, arm: str, token_budget: int, family: str = "stm32u5"
) -> tuple[str, int, str | None]:
    if arm == "full":
        return (
            full_bundle["prompt_text"],
            full_bundle["manifest"]["estimated_tokens"],
            f"sp_unfocused_{family}_v1",
        )

    all_units = full_bundle["all_units"]
    doc_units = [u for u in all_units if u["kind"] in ("errata", "manual")]
    fw_units = [u for u in all_units if u["kind"] in ("firmware", "hal")]
    queries = GENERIC_QUERIES.get(family, GENERIC_QUERIES["stm32u5"])

    # Without a single-file hint, retrieval/truncation must split budget across ALL 100+ firmware files AND manuals
    if arm in ("bm25_128k", "hybrid_128k"):
        rank_fn = rank_units_bm25 if arm == "bm25_128k" else rank_units_hybrid
        ranked_docs = rank_fn(doc_units, queries)
        ranked_fw = rank_fn(fw_units, queries)
        chosen: List[dict] = []
        used = 0
        fw_cap = int(token_budget * 0.5)
        for u in ranked_fw:
            if used + u["tokens"] <= fw_cap:
                chosen.append(u)
                used += u["tokens"]
        for u in ranked_docs:
            if used + u["tokens"] <= token_budget:
                chosen.append(u)
                used += u["tokens"]
    elif arm in ("window_512k", "window_1m"):
        # Context-window ladder: pack full Errata + full FW/HAL + as much RM0456 as fits in 512K or 1M
        chosen = []
        used = 0
        for u in all_units:
            if u["kind"] in ("errata", "firmware", "hal"):
                if used + u["tokens"] <= token_budget:
                    chosen.append(u)
                    used += u["tokens"]
        for u in all_units:
            if u["kind"] == "manual":
                if used + u["tokens"] <= token_budget:
                    chosen.append(u)
                    used += u["tokens"]
    else:
        raise ValueError(f"Unknown unfocused arm: {arm}")

    order_index = {u["id"]: i for i, u in enumerate(all_units)}
    chosen.sort(key=lambda u: order_index.get(u["id"], 999_999))
    text = "\n\n".join(u["text"] for u in chosen)
    return text, count_tokens(text), None


def run_unfocused_family(
    family: str = "stm32u5",
    arms: List[str] | None = None,
    effort: str = "low",
    use_snap: bool = False,
) -> List[dict]:
    """Simultaneously plant all pre-fix 2026 bugs for `family` with ZERO file hints."""
    ensure_dirs()
    arms = arms or ["full", "window_1m", "window_512k", "hybrid_128k", "bm25_128k"]
    all_cases = json.loads((CASES_DIR / "real_2026_cases.json").read_text("utf8"))
    fam_cases = [c for c in all_cases if c["family"] == family]

    combined_overrides: Dict[str, str] = {}
    for c in fam_cases:
        for path, content in c["pre_fix_files"].items():
            combined_overrides[path] = content

    full_bundle = pack_whole_silicon(
        family=family,
        focus_files=None,
        overrides=combined_overrides,
        strip_errata_hints_in_fw=True,
    )
    docs_cache = load_family_docs(family)
    fw_map = {
        u["doc"]: u["text"]
        for u in full_bundle["all_units"]
        if u["kind"] in ("firmware", "hal")
    }

    out_dir = RESULTS_DIR / "unfocused"
    out_dir.mkdir(parents=True, exist_ok=True)
    budgets = {
        "full": 3_250_000,
        "window_1m": 850_000,
        "window_512k": 430_000,
        "hybrid_128k": 115_000,
        "bm25_128k": 115_000,
    }
    fam_tag = family.replace("stm32", "")
    rm_label = "RM0456 and ES0499" if family == "stm32u5" else "RM0433, ES0392, and ES0491"

    summaries = []
    for arm in arms:
        out_file = out_dir / f"unfocused_{fam_tag}__{arm}.json"
        if out_file.is_file():
            rec = json.loads(out_file.read_text("utf8"))
            summaries.append(rec)
            continue

        bundle_text, est_tok, cache_key = build_unfocused_arm(
            full_bundle, arm, budgets[arm], family=family
        )
        prompt = (
            f"TARGET MCU SERIES: {family.upper()}\n"
            f"SCOPE: Full {family.upper()} Zephyr firmware stack (all drivers, SoC power/clock, DTS, and HAL headers — NO specific target file is singled out).\n"
            f"TASK: Perform a blind whole-stack hardware audit across ALL supplied firmware files against {rm_label}. "
            "Report up to 15 highest-severity real unmitigated silicon errata, register precondition bugs, clock/DMA ordering bugs, or W1C hazards.\n\n"
            f"=== SILICON CORPUS & FIRMWARE BUNDLE ===\n{bundle_text}"
        )
        print(f"[unfocused] {family.upper()} arm={arm} est_tok={est_tok:,} ...", flush=True)
        res = call_savant(
            system_prompt=SYSTEM_PROMPT,
            user_text=prompt,
            schema_name="unfocused_silicon_audit",
            json_schema=AUDIT_SCHEMA,
            reasoning_effort=effort,
            max_tokens=65536,
            prompt_cache_key=cache_key,
        )

        findings = res["parsed"].get("findings", [])
        rows = []
        matched_case_ids = set()
        strict_case_ids = set()
        for f in findings:
            v = verify_finding(f, family, docs_cache, fw_map, use_snap=use_snap)
            per_case_gt = {}
            for c in fam_cases:
                gt = match_ground_truth(f, v, c)
                if gt["mechanism_hit"]:
                    matched_case_ids.add(c["id"])
                if gt["strict_hit"]:
                    strict_case_ids.add(c["id"])
                if gt["mechanism_hit"] or gt["file_match"]:
                    per_case_gt[c["id"]] = gt
            rows.append({"finding": f, "verification": v, "matched_cases": per_case_gt})

        rec = {
            "family": family,
            "arm": arm,
            "prompt_tokens": res["prompt_tokens"],
            "cached_tokens": res["cached_tokens"],
            "completion_tokens": res["completion_tokens"],
            "elapsed_s": res["elapsed_s"],
            "total_findings": len(findings),
            "cases_total": len(fam_cases),
            "cases_recovered": sorted(matched_case_ids),
            "cases_strict": sorted(strict_case_ids),
            "recall_count": len(matched_case_ids),
            "strict_count": len(strict_case_ids),
            "pdf_verified": sum(
                1 for r in rows if r["verification"]["pdf_check"].get("exact_on_cited")
            ),
            "fw_verified": sum(
                1 for r in rows if r["verification"]["fw_check"].get("verified")
            ),
            "findings": rows,
        }
        out_file.write_text(json.dumps(rec, ensure_ascii=False, indent=2), encoding="utf8")
        print(
            f"[unfocused done] {family.upper()} arm={arm} tok={res['prompt_tokens']:,} "
            f"recalled={len(matched_case_ids)}/{len(fam_cases)} strict={len(strict_case_ids)}/{len(fam_cases)}",
            flush=True,
        )
        summaries.append(rec)
    return summaries


def run_unfocused_stm32u5(
    arms: List[str] | None = None, effort: str = "low", use_snap: bool = False
) -> List[dict]:
    return run_unfocused_family("stm32u5", arms=arms, effort=effort, use_snap=use_snap)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--family", default="stm32u5")
    parser.add_argument(
        "--arms",
        nargs="+",
        default=["full", "window_1m", "window_512k", "hybrid_128k", "bm25_128k"],
    )
    parser.add_argument("--effort", default="low")
    parser.add_argument("--snap", action="store_true")
    args = parser.parse_args()
    run_unfocused_family(args.family, arms=args.arms, effort=args.effort, use_snap=args.snap)


if __name__ == "__main__":
    main()
