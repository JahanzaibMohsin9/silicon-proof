"""Fetch exact pre-fix Zephyr commits and patches for blind 2026 hardware benchmarks."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Dict, List

from .config import CASES_DIR, DATA_DIR

CURATED_COMMITS: List[dict] = [
    {
        "id": "u5_stop2_errata",
        "family": "stm32u5",
        "fix_sha": "0523bcbc",
        "date": "2026-11-27",
        "errata_doc": "ES0499",
        "errata_sections": ["2.2.5", "2.2.11"],
        "rm_doc": "RM0456",
        "peripheral": "RCC",
        "registers": ["RCC_CR", "PWR_CR1", "ICACHE_CR"],
        "title": "STM32U5 Stop 2/3 entry oscillator hang & ICACHE/DCACHE corruption (ES0499 §2.2.5, §2.2.11)",
        "expected_keywords": ["2.2.5", "2.2.11", "HSI48", "PLL2", "PLL3", "SHSI", "ICACHE", "Stop 2"],
    },
    {
        "id": "u5_ospi_memmap_errata",
        "family": "stm32u5",
        "fix_sha": "31bd0c2f",
        "date": "2026-05-05",
        "errata_doc": "ES0499",
        "errata_sections": ["2.6.4"],
        "rm_doc": "RM0456",
        "peripheral": "OCTOSPI1",
        "registers": ["CR", "LPTR"],
        "title": "STM32U5 OCTOSPI memory-mapped mode shared CS lockup (ES0499 §2.6.4)",
        "expected_keywords": ["2.6.4", "TCEN", "TimeOut", "LPTR", "OCTOSPIM", "memory-mapped", "chip select"],
    },
    {
        "id": "u5_uart_rxdma_errata",
        "family": "stm32u5",
        "fix_sha": "0e3ccfe4",
        "date": "2026-04-27",
        "errata_doc": "ES0499",
        "errata_sections": [],
        "rm_doc": "RM0456",
        "peripheral": "USART1",
        "registers": ["CR1", "CR3"],
        "title": "STM32U5 UART toggle UE when re-enabling RX DMA",
        "expected_keywords": ["UE", "DMAR", "RX", "DMA", "USART", "CR1", "CR3"],
    },
    {
        "id": "u5_epod_prescaler",
        "family": "stm32u5",
        "fix_sha": "803ad83f",
        "date": "2026-09-28",
        "errata_doc": "ES0499",
        "errata_sections": [],
        "rm_doc": "RM0456",
        "peripheral": "RCC",
        "registers": ["RCC_PLL1CFGR", "PWR_VOSR"],
        "title": "STM32U5 EPOD booster prescaler misconfiguration",
        "expected_keywords": ["EPOD", "booster", "BOOSTEN", "prescaler", "VOSR", "PLL"],
    },
    {
        "id": "u5_vrefbuf_ready",
        "family": "stm32u5",
        "fix_sha": "9ca80eca",
        "date": "2026-10-28",
        "errata_doc": "ES0499",
        "errata_sections": [],
        "rm_doc": "RM0456",
        "peripheral": "VREFBUF",
        "registers": ["VREFBUF_CSR"],
        "title": "STM32U5 VREFBUF missing VRR ready wait",
        "expected_keywords": ["VREFBUF", "VRR", "ENVR", "CSR", "ready"],
    },
    {
        "id": "u5_spi_rx_overrun",
        "family": "stm32u5",
        "fix_sha": "ae870244",
        "date": "2026-11-12",
        "errata_doc": "ES0499",
        "errata_sections": [],
        "rm_doc": "RM0456",
        "peripheral": "SPI1",
        "registers": ["SR", "CFG1", "CR1"],
        "title": "STM32U5 SPI RX overrun handling during DMA transfer",
        "expected_keywords": ["OVR", "overrun", "DMA", "SPI", "RX"],
    },
    {
        "id": "h7_spi_txp_tsize",
        "family": "stm32h7",
        "fix_sha": "af71b820",
        "date": "2026-06-30",
        "errata_doc": "ES0392",
        "errata_sections": ["2.21.3"],
        "rm_doc": "RM0433",
        "peripheral": "SPI1",
        "registers": ["CR1", "CR2", "CFG1", "IER"],
        "title": "STM32H7 SPI stuck TXP/EOT interrupt + TSIZE write-protect while SPE=1 (ES0491 §2.21.3 / RM0433)",
        "expected_keywords": ["TXP", "EOT", "SPE", "TSIZE", "CR2", "CFG1", "IER", "disable"],
    },
    {
        "id": "h7_dma_trbuff",
        "family": "stm32h7",
        "fix_sha": "416e1fd5",
        "date": "2026-12-04",
        "errata_doc": "ES0392",
        "errata_sections": [],
        "rm_doc": "RM0433",
        "peripheral": "DMA1",
        "registers": ["S0CR"],
        "title": "STM32H7 DMA TRBUFF required for UART/USART DMA streams (RM0433)",
        "expected_keywords": ["TRBUFF", "UART", "USART", "DMA", "bufferable", "SxCR"],
    },
    {
        "id": "h7_dma_reload_flags",
        "family": "stm32h7",
        "fix_sha": "9aedb99a",
        "date": "2026-11-04",
        "errata_doc": "ES0392",
        "errata_sections": [],
        "rm_doc": "RM0433",
        "peripheral": "DMA1",
        "registers": ["LIFCR", "HIFCR"],
        "title": "STM32 DMA clear stream flags on reload before enabling stream",
        "expected_keywords": ["LIFCR", "HIFCR", "clear", "flag", "reload", "EN", "DMA"],
    },
    {
        "id": "f4_i2c_spurious_berr",
        "family": "stm32f4",
        "fix_sha": "74ae38ce",
        "date": "2026-04-28",
        "errata_doc": "ES0182",
        "errata_sections": ["2.10.1"],
        "rm_doc": "RM0090",
        "peripheral": "I2C1",
        "registers": ["SR1", "SR2"],
        "title": "STM32F4 I2C spurious BERR in controller mode (ES0182 §2.10.1)",
        "expected_keywords": ["2.10.1", "BERR", "spurious", "controller", "master", "clear"],
    },
]


def _curl_text(url: str) -> str:
    proc = subprocess.run(
        ["curl.exe", "-fL", "--retry", "3", "--max-time", "30", url],
        capture_output=True,
        text=True,
        encoding="utf8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"curl failed {url}: {proc.stderr.strip()}")
    return proc.stdout


def parse_patch_files(patch_text: str) -> dict:
    """Extract parent commit SHA (from GitHub commit page/patch) and changed paths."""
    changed = re.findall(r"^diff --git a/(.+?) b/(.+?)$", patch_text, flags=re.M)
    paths = sorted({a for a, _ in changed} | {b for _, b in changed})
    return {"paths": paths}


def fetch_commit_parent_and_files(fix_sha: str) -> dict:
    """Fetch exact commit JSON via GitHub HTML/patch without REST API rate limits."""
    patch_url = f"https://github.com/zephyrproject-rtos/zephyr/commit/{fix_sha}.patch"
    patch_text = _curl_text(patch_url)
    # Grab full 40-char commit SHA and parent SHA from GitHub commit page HTML
    commit_html = _curl_text(f"https://github.com/zephyrproject-rtos/zephyr/commit/{fix_sha}")
    full_sha_m = re.search(rf"({fix_sha}[0-9a-f]{{32}})", commit_html)
    full_sha = full_sha_m.group(1) if full_sha_m else fix_sha
    # Parent commit links look like /zephyrproject-rtos/zephyr/commit/<40hex>
    all_shas = re.findall(r"/zephyrproject-rtos/zephyr/commit/([0-9a-f]{40})", commit_html)
    parent_sha = next((s for s in all_shas if s != full_sha), None)
    if not parent_sha:
        raise RuntimeError(f"Could not resolve parent SHA for {fix_sha}")

    parsed = parse_patch_files(patch_text)
    pre_files: Dict[str, str] = {}
    for p in parsed["paths"]:
        raw_url = f"https://raw.githubusercontent.com/zephyrproject-rtos/zephyr/{parent_sha}/{p}"
        try:
            pre_files[p] = _curl_text(raw_url)
        except RuntimeError:
            # File may have been newly added in fix_sha
            pre_files[p] = ""
    return {
        "full_sha": full_sha,
        "parent_sha": parent_sha,
        "changed_paths": parsed["paths"],
        "patch": patch_text,
        "pre_fix_files": pre_files,
    }


def curate_all(out_path: Path | None = None) -> List[dict]:
    CASES_DIR.mkdir(parents=True, exist_ok=True)
    cache_dir = DATA_DIR / "case_sources"
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_path or (CASES_DIR / "real_2026_cases.json")

    enriched: List[dict] = []
    for item in CURATED_COMMITS:
        cid = item["id"]
        cfile = cache_dir / f"{cid}.json"
        if cfile.is_file():
            data = json.loads(cfile.read_text("utf8"))
        else:
            print(f"[curate] Fetching {cid} ({item['fix_sha']}) ...", flush=True)
            git_info = fetch_commit_parent_and_files(item["fix_sha"])
            data = {**item, **git_info}
            cfile.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
        # Save metadata-only summary without leaking patch into benchmark index if desired
        enriched.append(data)
        print(f"[curate] Ready {cid}: parent={data['parent_sha'][:10]} files={data['changed_paths']}", flush=True)

    out_path.write_text(json.dumps(enriched, ensure_ascii=False, indent=2), encoding="utf8")
    return enriched


if __name__ == "__main__":
    curate_all()
