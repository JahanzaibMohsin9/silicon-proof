"""Live 2026 HEAD firmware auditor: discovers unfixed errata & SVD hazards in Zephyr."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Dict, List

from .benchmark import AUDIT_SCHEMA, SYSTEM_PROMPT
from .config import PDF_DIR, RESULTS_DIR, ensure_dirs
from .corpus_fetch import PDF_SOURCES
from .packer import FAMILY_DOCS, load_family_docs, pack_whole_silicon
from .pdf_store import render_page_png
from .savant_client import call_savant
from .verifier import verify_finding

LIVE_TARGETS: Dict[str, List[str]] = {
    "stm32u5": [
        "drivers/flash/flash_stm32_ospi.c",
        "drivers/spi/spi_stm32.c",
        "drivers/i2c/i2c_stm32_v2.c",
        "drivers/dma/dma_stm32.c",
        "drivers/serial/uart_stm32.c",
        "soc/st/stm32/stm32u5x/power.c",
    ],
    "stm32h7": [
        "drivers/spi/spi_stm32.c",
        "drivers/dma/dma_stm32.c",
        "drivers/i2c/i2c_stm32_v2.c",
        "drivers/serial/uart_stm32.c",
        "drivers/ethernet/eth_stm32_hal.c",
        "soc/st/stm32/stm32h7x/soc.c",
    ],
    "stm32f4": [
        "drivers/i2c/i2c_stm32_v1.c",
        "drivers/spi/spi_stm32.c",
        "drivers/dma/dma_stm32.c",
        "drivers/flash/flash_stm32f4x.c",
    ],
}


def run_live_family_audit(
    family: str,
    effort: str = "low",
    use_snap: bool = True,
    render_crops: bool = True,
) -> dict:
    """Audit current HEAD Zephyr drivers for a silicon family in one 2M-3.5M token request."""
    ensure_dirs()
    out_dir = RESULTS_DIR / "live"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / f"live_{family}.json"
    if out_file.is_file():
        return json.loads(out_file.read_text("utf8"))

    targets = LIVE_TARGETS[family]
    bundle = pack_whole_silicon(
        family=family,
        focus_files=targets,
        overrides=None,
        strip_errata_hints_in_fw=False,
    )
    docs_cache = load_family_docs(family)
    fw_map = {
        u["doc"]: u["text"]
        for u in bundle["all_units"]
        if u["kind"] in ("firmware", "hal")
    }

    prompt = (
        f"TARGET MCU SERIES: {family.upper()} (Current upstream HEAD snapshot)\n"
        f"TARGET FIRMWARE FILES TO AUDIT: {', '.join(targets)}\n"
        "TASK: Perform an exhaustive silicon-vs-firmware safety audit of these CURRENT upstream drivers. "
        "Ignore errata that already have an explicit, complete workaround in the driver or HAL for this exact MCU series. "
        "Report up to 10 highest-severity verified remaining gaps: unmitigated silicon errata conditions, missing register preconditions, "
        "write-protected register writes while peripheral enabled, or W1C/rc_w0 read-modify-write traps.\n\n"
        f"=== SILICON CORPUS & FIRMWARE BUNDLE ===\n{bundle['prompt_text']}"
    )

    print(
        f"[live] Auditing {family} HEAD | est_tokens={bundle['manifest']['estimated_tokens']:,} ...",
        flush=True,
    )
    res = call_savant(
        system_prompt=SYSTEM_PROMPT,
        user_text=prompt,
        schema_name="live_silicon_audit",
        json_schema=AUDIT_SCHEMA,
        reasoning_effort=effort,
        max_tokens=65536,
        prompt_cache_key=f"sp_{family}_v1",
    )

    rows = []
    crops_dir = RESULTS_DIR / "crops"
    for idx, f in enumerate(res["parsed"].get("findings", [])):
        v = verify_finding(f, family, docs_cache, fw_map, use_snap=use_snap)
        crop_rel = None
        if render_crops and v["pdf_check"].get("matched_page"):
            code = v["pdf_check"].get("resolved_doc_code") or f.get("doc_code", "").upper()
            page_num = v["pdf_check"]["matched_page"]
            if code in PDF_SOURCES:
                crop_name = f"{family}_{code}_p{page_num}.png"
                crop_path = crops_dir / crop_name
                if not crop_path.is_file():
                    render_page_png(PDF_DIR / PDF_SOURCES[code]["filename"], page_num, crop_path, scale=1.5)
                crop_rel = f"crops/{crop_name}"
        rows.append({"finding": f, "verification": v, "crop_path": crop_rel})

    report = {
        "family": family,
        "manifest": bundle["manifest"],
        "prompt_tokens": res["prompt_tokens"],
        "cached_tokens": res["cached_tokens"],
        "completion_tokens": res["completion_tokens"],
        "reasoning_tokens": res["reasoning_tokens"],
        "elapsed_s": res["elapsed_s"],
        "request_sha256": res["request_sha256"],
        "response_sha256": res["response_sha256"],
        "findings": rows,
    }
    out_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(
        f"[live] Done {family}: {len(rows)} findings "
        f"(fully_grounded={sum(1 for r in rows if r['verification']['fully_grounded'])})",
        flush=True,
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--families", nargs="+", default=["stm32u5", "stm32h7", "stm32f4"])
    parser.add_argument("--effort", default="low")
    parser.add_argument("--no-snap", action="store_true")
    args = parser.parse_args()
    for fam in args.families:
        run_live_family_audit(fam, effort=args.effort, use_snap=not args.no_snap)


if __name__ == "__main__":
    main()
