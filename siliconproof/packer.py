"""Deterministic Whole-Silicon Bundle packer (Reference Manual + Errata + Firmware + HAL)."""

from __future__ import annotations

import hashlib
import json
import random
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from .config import PDF_DIR, REPO_DIR
from .corpus_fetch import PDF_SOURCES
from .pdf_store import count_tokens, extract_pdf_pages

FAMILY_DOCS: Dict[str, dict] = {
    "stm32u5": {
        "rm": "RM0456",
        "errata": ["ES0499"],
        "svd": "STM32U575.svd",
        "soc_prefix": "soc/st/stm32/stm32u5x",
        "dts_prefix": "dts/arm/st/u5",
        "hal_prefix": "stm32cube/stm32u5xx/drivers/include",
        "keywords": ("stm32u5", "stm32_ospi", "stm32_spi", "stm32_i2c", "stm32_uart", "uart_stm32", "dma_stm32", "stm32_vrefbuf", "stm32"),
    },
    "stm32h7": {
        "rm": "RM0433",
        "errata": ["ES0392", "ES0491"],
        "svd": "STM32H743x.svd",
        "soc_prefix": "soc/st/stm32/stm32h7x",
        "dts_prefix": "dts/arm/st/h7",
        "hal_prefix": "stm32cube/stm32h7xx/drivers/include",
        "keywords": ("stm32h7", "spi_stm32", "dma_stm32", "uart_stm32", "i2c_stm32", "stm32"),
    },
    "stm32f4": {
        "rm": "RM0090",
        "errata": ["ES0182"],
        "svd": "STM32F407.svd",
        "soc_prefix": "soc/st/stm32/stm32f4x",
        "dts_prefix": "dts/arm/st/f4",
        "hal_prefix": "stm32cube/stm32f4xx/drivers/include",
        "keywords": ("stm32f4", "i2c_stm32", "spi_stm32", "dma_stm32", "flash_stm32", "stm32"),
    },
}


def list_local_tree(repo: Path, prefixes: List[str]) -> List[str]:
    """List relative POSIX paths under `prefixes` in the local extracted Zephyr tree."""
    out: List[str] = []
    for pref in prefixes:
        base = repo / pref
        if not base.exists():
            continue
        for p in base.rglob("*"):
            if p.is_file():
                out.append(p.relative_to(repo).as_posix())
    return sorted(set(out))


def read_local_files(
    repo: Path, paths: List[str], overrides: Optional[Dict[str, str]] = None
) -> Dict[str, str]:
    """Read local file contents, applying exact pre-fix `overrides` when evaluating blind history."""
    overrides = overrides or {}
    out: Dict[str, str] = {}
    for p in paths:
        if p in overrides:
            out[p] = overrides[p]
            continue
        fp = repo / p
        if fp.is_file():
            out[p] = fp.read_text("utf8", errors="replace")
    for p, txt in overrides.items():
        if p not in out:
            out[p] = txt
    return out


def number_lines(text: str, max_lines: int | None = None) -> str:
    lines = text.splitlines()
    if max_lines is not None and len(lines) > max_lines:
        lines = lines[:max_lines]
    return "\n".join(f"{i + 1:04d} | {ln}" for i, ln in enumerate(lines))


def select_firmware_paths(
    zephyr_repo: Path,
    family: str,
    focus_files: Optional[List[str]] = None,
    overrides: Optional[Dict[str, str]] = None,
    max_fw_tokens: int = 550_000,
) -> Dict[str, str]:
    """Select clean STM32 driver, SoC, clock, DMA, and DTS files."""
    cfg = FAMILY_DOCS[family]
    candidates = list_local_tree(
        zephyr_repo,
        [
            "drivers/spi",
            "drivers/i2c",
            "drivers/dma",
            "drivers/flash",
            "drivers/serial",
            "drivers/clock_control",
            "drivers/regulator",
            "drivers/mspi",
            "drivers/video",
            "drivers/usb",
            "drivers/ethernet",
            cfg["soc_prefix"],
            "soc/st/stm32/common",
            cfg["dts_prefix"],
            "include/zephyr/drivers",
        ],
    )
    for k in (overrides or {}):
        if k not in candidates:
            candidates.append(k)
    series_tag = family.replace("stm32", "")  # u5, h7, f4
    focus_set = set(focus_files or [])

    def priority(path: str) -> Tuple[int, str]:
        if path in focus_set:
            return (0, path)
        lp = path.lower()
        if "stm32" not in lp and not lp.startswith("dts/arm/st/"):
            return (9, path)
        if lp.startswith(cfg["soc_prefix"]):
            return (1, path)
        if "stm32" in lp and any(
            k in lp for k in ("spi_stm32", "i2c_stm32", "dma_stm32", "ospi", "uart_stm32", "clock_stm32", "power", "vrefbuf")
        ):
            return (2, path)
        if lp.startswith(cfg["dts_prefix"]) and lp.endswith((".dtsi", ".dts")):
            return (3, path)
        if f"stm32{series_tag}" in lp:
            return (2, path)
        if "stm32" in lp and lp.endswith((".c", ".h")):
            return (4, path)
        return (8, path)

    filtered = [
        p
        for p in candidates
        if p.endswith((".c", ".h", ".dts", ".dtsi"))
        and priority(p)[0] < 8
    ]
    ordered = sorted(filtered, key=priority)
    blobs = read_local_files(zephyr_repo, ordered, overrides=overrides)

    selected: Dict[str, str] = {}
    used_tok = 0
    for p in ordered:
        txt = blobs.get(p)
        if not txt:
            continue
        numbered = number_lines(txt)
        tok = count_tokens(numbered)
        if p not in focus_set and used_tok + tok > max_fw_tokens:
            continue
        selected[p] = numbered
        used_tok += tok
    return selected


def select_hal_headers(
    hal_repo: Path, family: str, max_hal_tokens: int = 350_000
) -> Dict[str, str]:
    """Read key STM32Cube LL/HAL headers for exact register/macro definitions."""
    cfg = FAMILY_DOCS[family]
    prefix = cfg["hal_prefix"]
    base = hal_repo / prefix
    if not base.is_dir():
        return {}
    wanted = []
    for p in sorted(base.glob("*.h")):
        nm = p.name.lower()
        if "_ll_" in nm and any(
            k in nm for k in ("spi", "i2c", "dma", "rcc", "pwr", "usart", "bus", "utils", "system", "exti", "icache", "dcache")
        ):
            wanted.append((0, p))
        elif "_hal_" in nm and any(
            k in nm for k in ("ospi", "xspi", "pwr", "rcc", "spi", "i2c", "dma", "icache", "dcache")
        ) and not nm.endswith("_ex.h"):
            wanted.append((1, p))

    out: Dict[str, str] = {}
    used = 0
    for _, p in sorted(wanted, key=lambda x: (x[0], x[1].name)):
        txt = p.read_text("utf8", errors="replace")
        numbered = number_lines(txt)
        tok = count_tokens(numbered)
        if used + tok > max_hal_tokens:
            continue
        rel = p.relative_to(hal_repo).as_posix()
        out[rel] = numbered
        used += tok
    return out


def load_family_docs(family: str, doc_codes: Optional[List[str]] = None) -> Dict[str, List[dict]]:
    """Load cached PDF pages for a family's documents (or explicit `doc_codes` list)."""
    cfg = FAMILY_DOCS[family]
    codes = list(doc_codes) if doc_codes else [*cfg["errata"], cfg["rm"]]
    docs: Dict[str, List[dict]] = {}
    for code in codes:
        path = PDF_DIR / PDF_SOURCES[code]["filename"]
        docs[code] = extract_pdf_pages(path)
    return docs


def pack_whole_silicon(
    family: str,
    git_ref: str = "HEAD",
    focus_files: Optional[List[str]] = None,
    overrides: Optional[Dict[str, str]] = None,
    max_total_tokens: int = 3_250_000,
    order_seed: int = 0,
    strip_errata_hints_in_fw: bool = False,
) -> dict:
    """Build a complete leak-free Whole-Silicon bundle ready for Savant 1.4."""
    zephyr = REPO_DIR / "zephyr"
    hal = REPO_DIR / "hal_stm32"

    fw_files = select_firmware_paths(
        zephyr, family, focus_files=focus_files, overrides=overrides
    )
    hal_files = select_hal_headers(hal, family, max_hal_tokens=250_000)
    docs = load_family_docs(family)

    # Assemble deterministic units so both full-context and retrieval use identical IDs
    units: List[dict] = []
    for code, pages in docs.items():
        kind = "errata" if code.startswith("ES") else "manual"
        for p in pages:
            if not p["text"].strip():
                continue
            uid = f"{code}:p.{p['page']}"
            units.append(
                {
                    "id": uid,
                    "kind": kind,
                    "doc": code,
                    "page": p["page"],
                    "tokens": p["tokens"],
                    "text": f"[DOC {uid}]\n{p['text']}\n[/DOC]",
                }
            )

    for rel, content in fw_files.items():
        txt = content
        if strip_errata_hints_in_fw:
            import re
            # Strip explicit errata comment blocks and lines so blind discovery relies on silicon docs + code logic
            txt = re.sub(
                r"/\*[\s\S]*?(?:ES\d{4}|errat[au]|workaround)[\s\S]*?\*/",
                "/* [errata comment block redacted] */",
                txt,
                flags=re.I,
            )
            txt = re.sub(r"ES\d{4}", "ESXXXX", txt)
            txt = re.sub(r"(?i)errat[au][^\n]*", "/* [errata note redacted] */", txt)
        units.append(
            {
                "id": f"FW:{rel}",
                "kind": "firmware",
                "doc": rel,
                "page": None,
                "tokens": count_tokens(txt),
                "text": f"[FILE {rel}]\n{txt}\n[/FILE]",
            }
        )

    for rel, content in hal_files.items():
        units.append(
            {
                "id": f"HAL:{rel}",
                "kind": "hal",
                "doc": rel,
                "page": None,
                "tokens": count_tokens(content),
                "text": f"[HAL {rel}]\n{content}\n[/HAL]",
            }
        )

    # Keep errata, manual, HAL, sibling FW, and target focus_files LAST to maximize prompt cache prefix sharing
    focus_set = set(focus_files or [])
    errata_u = [u for u in units if u["kind"] == "errata"]
    manual_u = [u for u in units if u["kind"] == "manual"]
    hal_u = [u for u in units if u["kind"] == "hal"]
    sibling_fw_u = [u for u in units if u["kind"] == "firmware" and u["doc"] not in focus_set]
    focus_u = [u for u in units if u["kind"] == "firmware" and u["doc"] in focus_set]

    must_tokens = sum(u["tokens"] for u in errata_u + hal_u + sibling_fw_u + focus_u)
    kept_manual: List[dict] = []
    used_tokens = must_tokens
    for u in manual_u:
        if used_tokens + u["tokens"] <= max_total_tokens:
            kept_manual.append(u)
            used_tokens += u["tokens"]

    kept = errata_u + kept_manual + hal_u + sibling_fw_u + focus_u

    # Optional block permutation (15-page/file chunks) to test order invariance
    if order_seed:
        rng = random.Random(10_000 + order_seed)
        rm_blocks = [kept_manual[i : i + 15] for i in range(0, len(kept_manual), 15)]
        rng.shuffle(rm_blocks)
        sib_copy = list(sibling_fw_u)
        rng.shuffle(sib_copy)
        kept = errata_u + sum(rm_blocks, []) + hal_u + sib_copy + focus_u

    prompt_text = "\n\n".join(u["text"] for u in kept)
    manifest = {
        "family": family,
        "git_ref": git_ref,
        "order_seed": order_seed,
        "total_units": len(kept),
        "total_manual_pages_included": len(kept_manual),
        "total_manual_pages_available": len(manual_u),
        "total_errata_pages": len(errata_u),
        "total_fw_files": len(fw_files),
        "total_hal_files": len(hal_files),
        "estimated_tokens": used_tokens,
        "focus_files": focus_files or [],
        "bundle_sha256": hashlib.sha256(prompt_text.encode("utf8")).hexdigest(),
    }
    return {
        "manifest": manifest,
        "units": kept,
        "all_units": units,
        "prompt_text": prompt_text,
    }
