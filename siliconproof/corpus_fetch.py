"""Download official vendor PDFs, CMSIS-SVD files, and firmware repositories."""

from __future__ import annotations

import hashlib
import subprocess
import sys
from pathlib import Path
from typing import Dict

import httpx

from .config import PDF_DIR, REPO_DIR, SVD_DIR, ensure_dirs

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

PDF_SOURCES: Dict[str, dict] = {
    "RM0456": {
        "family": "stm32u5",
        "kind": "reference_manual",
        "title": "STM32U5 Series Reference Manual (RM0456)",
        "url": "https://www.st.com/resource/en/reference_manual/rm0456-stm32u5-series-armbased-32bit-mcus-stmicroelectronics.pdf",
        "filename": "RM0456_stm32u5.pdf",
    },
    "ES0499": {
        "family": "stm32u5",
        "kind": "errata_sheet",
        "title": "STM32U575xx/STM32U585xx Device Errata (ES0499)",
        "url": "https://www.st.com/resource/en/errata_sheet/es0499-stm32u575xx-and-stm32u585xx-device-errata-stmicroelectronics.pdf",
        "filename": "ES0499_stm32u5.pdf",
    },
    "RM0433": {
        "family": "stm32h7",
        "kind": "reference_manual",
        "title": "STM32H742/743/753/750 Reference Manual (RM0433)",
        "url": "https://www.st.com/resource/en/reference_manual/rm0433-stm32h742-stm32h743753-and-stm32h750-value-line-advanced-armbased-32bit-mcus-stmicroelectronics.pdf",
        "filename": "RM0433_stm32h7.pdf",
    },
    "ES0392": {
        "family": "stm32h7",
        "kind": "errata_sheet",
        "title": "STM32H742xI/G & STM32H743xI/G Device Errata (ES0392)",
        "url": "https://www.st.com/resource/en/errata_sheet/es0392-stm32h742xig-and-stm32h743xig-device-errata-stmicroelectronics.pdf",
        "filename": "ES0392_stm32h743.pdf",
    },
    "ES0491": {
        "family": "stm32h7",
        "kind": "errata_sheet",
        "title": "STM32H723/725/730/733/735 Device Errata (ES0491)",
        "url": "https://www.st.com/resource/en/errata_sheet/es0491-stm32h723xexg-stm32h725xexg-stm32h730xbxq-stm32h733xg-and-stm32h735xg-device-errata-stmicroelectronics.pdf",
        "filename": "ES0491_stm32h723.pdf",
    },
    "RM0090": {
        "family": "stm32f4",
        "kind": "reference_manual",
        "title": "STM32F405/415/407/417/427/437/429/439 Reference Manual (RM0090)",
        "url": "https://www.st.com/resource/en/reference_manual/rm0090-stm32f405415-stm32f407417-stm32f427437-and-stm32f429439-advanced-armbased-32bit-mcus-stmicroelectronics.pdf",
        "filename": "RM0090_stm32f4.pdf",
    },
    "ES0182": {
        "family": "stm32f4",
        "kind": "errata_sheet",
        "title": "STM32F405xx/407xx/415xx/417xx Device Errata (ES0182)",
        "url": "https://www.st.com/resource/en/errata_sheet/es0182-stm32f405xx407xx-and-stm32f415xx417xx-device-errata-stmicroelectronics.pdf",
        "filename": "ES0182_stm32f4.pdf",
    },
    "DS8626": {
        "family": "stm32f4",
        "kind": "datasheet",
        "title": "STM32F405xx/STM32F407xx Datasheet (DS8626)",
        "url": "https://www.st.com/resource/en/datasheet/stm32f407vg.pdf",
        "filename": "DS8626_stm32f407.pdf",
    },
    "AN4488": {
        "family": "stm32f4",
        "kind": "application_note",
        "title": "Getting started with STM32F4xxxx MCU hardware development (AN4488)",
        "url": "https://www.st.com/resource/en/application_note/an4488-getting-started-with-stm32f4xxxx-mcu-hardware-development-stmicroelectronics.pdf",
        "filename": "AN4488_f4_hw.pdf",
    },
    "AN4031": {
        "family": "stm32f4",
        "kind": "application_note",
        "title": "Using the STM32F2, STM32F4 and STM32F7 Series DMA controller (AN4031)",
        "url": "https://www.st.com/resource/en/application_note/an4031-using-the-stm32f2-stm32f4-and-stm32f7-series-dma-controller-stmicroelectronics.pdf",
        "filename": "AN4031_f4_dma.pdf",
    },
    "AN4365": {
        "family": "stm32f4",
        "kind": "application_note",
        "title": "Using STM32F4 MCU power modes with best dynamic efficiency (AN4365)",
        "url": "https://www.st.com/resource/en/application_note/an4365-using-stm32f4-mcu-power-modes-with-best-dynamic-efficiency-stmicroelectronics.pdf",
        "filename": "AN4365_f4_pwr.pdf",
    },
    "DS13737": {
        "family": "stm32u5",
        "kind": "datasheet",
        "title": "STM32U575xx Datasheet (DS13737)",
        "url": "https://www.st.com/resource/en/datasheet/stm32u575zi.pdf",
        "filename": "DS13737_stm32u575.pdf",
    },
    "AN5373": {
        "family": "stm32u5",
        "kind": "application_note",
        "title": "Getting started with STM32U5 MCU hardware development (AN5373)",
        "url": "https://www.st.com/resource/en/application_note/an5373-getting-started-with-stm32u5-mcu-hardware-development-stmicroelectronics.pdf",
        "filename": "AN5373_u5_hw.pdf",
    },
    "AN5652": {
        "family": "stm32u5",
        "kind": "application_note",
        "title": "How to optimize power consumption on STM32U5 MCUs (AN5652)",
        "url": "https://www.st.com/resource/en/application_note/an5652-how-to-optimize-power-consumption-on-stm32u5-mcus-stmicroelectronics.pdf",
        "filename": "AN5652_u5_opt.pdf",
    },
    "AN2867": {
        "family": "shared",
        "kind": "application_note",
        "title": "Guidelines for oscillator design on STM8AF/AL/S and STM32 MCUs/MPUs (AN2867)",
        "url": "https://www.st.com/resource/en/application_note/an2867-guidelines-for-oscillator-design-on-stm8afals-and-stm32-mcusmpus-stmicroelectronics.pdf",
        "filename": "AN2867_osc.pdf",
    },
}

SVD_SOURCES: Dict[str, str] = {
    "STM32U575.svd": "https://raw.githubusercontent.com/cmsis-svd/cmsis-svd-data/main/data/STMicro/STM32U575.svd",
    "STM32U585.svd": "https://raw.githubusercontent.com/cmsis-svd/cmsis-svd-data/main/data/STMicro/STM32U585.svd",
    "STM32H743x.svd": "https://raw.githubusercontent.com/cmsis-svd/cmsis-svd-data/main/data/STMicro/STM32H743x.svd",
    "STM32H7x3.svd": "https://raw.githubusercontent.com/cmsis-svd/cmsis-svd-data/main/data/STMicro/STM32H7x3.svd",
    "STM32F407.svd": "https://raw.githubusercontent.com/cmsis-svd/cmsis-svd-data/main/data/STMicro/STM32F407.svd",
    "STM32F412.svd": "https://raw.githubusercontent.com/cmsis-svd/cmsis-svd-data/main/data/STMicro/STM32F412.svd",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def download_with_curl(url: str, dest: Path) -> None:
    tmp = dest.with_suffix(dest.suffix + ".part")
    cmd = [
        "curl.exe",
        "-fL",
        "--retry",
        "3",
        "--retry-delay",
        "2",
        "--max-time",
        "180",
        "-A",
        USER_AGENT,
        "-o",
        str(tmp),
        url,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not tmp.exists() or tmp.stat().st_size < 10_000:
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"Failed downloading {url}: {proc.stderr.strip()}")
    head = tmp.read_bytes()[:5]
    if head != b"%PDF-":
        tmp.unlink(missing_ok=True)
        raise RuntimeError(f"Downloaded non-PDF from {url}: {head!r}")
    tmp.replace(dest)


def fetch_pdfs(families: set[str] | None = None) -> Dict[str, Path]:
    ensure_dirs()
    out: Dict[str, Path] = {}
    for code, info in PDF_SOURCES.items():
        if families and info["family"] not in families and info["family"] != "shared":
            continue
        dest = PDF_DIR / info["filename"]
        if not dest.exists() or dest.stat().st_size < 10_000:
            print(f"[pdf] Downloading {code} -> {dest.name} ...", flush=True)
            download_with_curl(info["url"], dest)
        out[code] = dest
        print(f"[pdf] Ready {code}: {dest.stat().st_size / 1e6:.2f} MB", flush=True)
    return out


def fetch_svds() -> Dict[str, Path]:
    ensure_dirs()
    out: Dict[str, Path] = {}
    with httpx.Client(timeout=30.0, follow_redirects=True) as client:
        for name, url in SVD_SOURCES.items():
            dest = SVD_DIR / name
            if not dest.exists() or dest.stat().st_size < 10_000:
                print(f"[svd] Downloading {name} ...", flush=True)
                resp = client.get(url)
                resp.raise_for_status()
                dest.write_bytes(resp.content)
            out[name] = dest
            print(f"[svd] Ready {name}: {dest.stat().st_size / 1e6:.2f} MB", flush=True)
    return out


def fetch_repos(case_shas: list[str] | None = None) -> None:
    ensure_dirs()
    zephyr = REPO_DIR / "zephyr"
    if not (zephyr / ".git").is_dir():
        print("[git] Fast shallow sparse clone of zephyrproject-rtos/zephyr ...", flush=True)
        subprocess.run(
            [
                "git",
                "clone",
                "--depth=1",
                "--filter=blob:none",
                "--no-tags",
                "--sparse",
                "https://github.com/zephyrproject-rtos/zephyr.git",
                str(zephyr),
            ],
            check=True,
        )
        subprocess.run(
            [
                "git",
                "-C",
                str(zephyr),
                "sparse-checkout",
                "set",
                "drivers",
                "soc/st",
                "dts/arm/st",
                "dts/bindings",
                "include/zephyr/drivers",
                "include/zephyr/dt-bindings",
            ],
            check=True,
        )
    else:
        print("[git] Zephyr repo already present.", flush=True)

    if case_shas:
        print(f"[git] Fetching {len(case_shas)} historical case commits (--depth=2) ...", flush=True)
        for sha in case_shas:
            subprocess.run(
                ["git", "-C", str(zephyr), "fetch", "--depth=2", "--filter=blob:none", "origin", sha],
                check=True,
            )

    hal = REPO_DIR / "hal_stm32"
    if not (hal / ".git").is_dir():
        print("[git] Shallow sparse clone of zephyrproject-rtos/hal_stm32 ...", flush=True)
        subprocess.run(
            [
                "git",
                "clone",
                "--filter=blob:none",
                "--depth=1",
                "--no-tags",
                "--sparse",
                "https://github.com/zephyrproject-rtos/hal_stm32.git",
                str(hal),
            ],
            check=True,
        )
        subprocess.run(
            [
                "git",
                "-C",
                str(hal),
                "sparse-checkout",
                "set",
                "stm32cube/stm32u5xx/drivers/include",
                "stm32cube/stm32h7xx/drivers/include",
                "stm32cube/stm32f4xx/drivers/include",
                "stm32cube/stm32u5xx/soc",
                "stm32cube/stm32h7xx/soc",
                "stm32cube/stm32f4xx/soc",
            ],
            check=True,
        )
    else:
        print("[git] hal_stm32 repo already present.", flush=True)


def main() -> None:
    families = set(sys.argv[1:]) if len(sys.argv) > 1 else None
    fetch_svds()
    fetch_pdfs(families)
    fetch_repos()


if __name__ == "__main__":
    main()
