"""Offline deterministic static scan of Zephyr C drivers against ARM CMSIS-SVD rules."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Dict, List

from .config import REPO_DIR, RESULTS_DIR, SVD_DIR, ensure_dirs
from .packer import FAMILY_DOCS
from .svd_verifier import SvdDevice

# Matches direct C register read-modify-write ops like `RCC->CR |= ...`, `SET_BIT(PWR->WUCR1, ...)`
_RMW_RE = re.compile(
    r"(?:([A-Za-z0-9_]+)->([A-Za-z0-9_]+)\s*(?:\|=|&=)|"
    r"(?:SET_BIT|CLEAR_BIT|MODIFY_REG)\s*\(\s*([A-Za-z0-9_]+)->([A-Za-z0-9_]+)\s*,)"
)


def scan_c_tree(family: str) -> List[dict]:
    """Scan local Zephyr STM32 C drivers for RMW operations on W1C/rc_w0/rc_w1 registers."""
    svd_path = SVD_DIR / FAMILY_DOCS[family]["svd"]
    if not svd_path.is_file():
        return []
    svd = SvdDevice.from_file(svd_path)
    hazards = {(h["peripheral"].upper(), h["register"].upper()): h for h in svd.find_w1c_or_rc_hazards()}

    zephyr = REPO_DIR / "zephyr"
    series_tag = family.replace("stm32", "")
    hits: List[dict] = []
    for base_rel in ("drivers", f"soc/st/stm32/stm32{series_tag}x", "soc/st/stm32/common"):
        base = zephyr / base_rel
        if not base.exists():
            continue
        for cfile in sorted(base.rglob("*.[ch]")):
            nm = cfile.name.lower()
            if "stm32" not in nm and base_rel == "drivers":
                continue
            rel = cfile.relative_to(zephyr).as_posix()
            lines = cfile.read_text("utf8", errors="replace").splitlines()
            for idx, ln in enumerate(lines, 1):
                for m in _RMW_RE.finditer(ln):
                    periph = (m.group(1) or m.group(3) or "").upper()
                    reg = (m.group(2) or m.group(4) or "").upper()
                    if not periph or not reg:
                        continue
                    lookup = svd.lookup(periph, reg)
                    if not lookup.get("found"):
                        continue
                    p_canon = lookup["peripheral"].upper()
                    r_canon = lookup["register"].upper()
                    if (p_canon, r_canon) in hazards:
                        hits.append(
                            {
                                "family": family,
                                "file": rel,
                                "line": idx,
                                "code": ln.strip()[:160],
                                "peripheral": lookup["peripheral"],
                                "register": lookup["register"],
                                "address_hex": lookup["absolute_address_hex"],
                                "w1c_rc_fields": hazards[(p_canon, r_canon)]["fields"],
                            }
                        )
    return hits


def main() -> None:
    ensure_dirs()
    all_hits: Dict[str, List[dict]] = {}
    for fam in ("stm32u5", "stm32h7", "stm32f4"):
        h = scan_c_tree(fam)
        all_hits[fam] = h
        print(f"[svd-scan] {fam}: {len(h)} RMW sites on W1C/rc_w0/rc_w1 registers", flush=True)
    (RESULTS_DIR / "static_svd_rmw_scan.json").write_text(
        json.dumps(all_hits, indent=2), encoding="utf8"
    )


if __name__ == "__main__":
    main()
