"""FastAPI loopback server and offline web-bundle exporter for SiliconProof Hardware X-Ray."""

from __future__ import annotations

import hashlib
import json
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .config import CASES_DIR, PDF_DIR, RESULTS_DIR, SVD_DIR, WEB_PUBLIC_DIR, ensure_dirs, get_api_key
from .corpus_fetch import PDF_SOURCES
from .mmio_harness import HARDWARE_PROBES, compile_and_run_c, run_all_hardware_probes
from .packer import FAMILY_DOCS
from .pdf_store import render_page_png
from .svd_verifier import SvdDevice

app = FastAPI(title="SiliconProof", docs_url=None, redoc_url=None)


def _load_json_dir(d: Path) -> List[dict]:
    if not d.is_dir():
        return []
    out = []
    for p in sorted(d.glob("*.json")):
        try:
            out.append(json.loads(p.read_text("utf8")))
        except Exception:
            continue
    return out


def _build_evidence_levels(
    row: dict,
    probe_case_ids: set,
    case_id: Optional[str] = None,
) -> dict:
    """Explicit 6-level evidence breakdown distinguishing citation checks from engineering truth."""
    v = row.get("verification") or {}
    pdf_status = (v.get("pdf_check") or {}).get("status", "not_found")
    pdf_verified = pdf_status == "verified"
    fw_verified = bool((v.get("fw_check") or {}).get("verified"))
    svd_verified = bool((v.get("svd_check") or {}).get("found"))
    gt = row.get("ground_truth")
    if isinstance(gt, dict):
        hist_match: Optional[bool] = bool(gt.get("strict_hit"))
    elif "matched_cases" in row:
        hist_match = bool(row.get("matched_cases"))
    else:
        hist_match = None
    sim_repro = bool(case_id and case_id in probe_case_ids)
    return {
        "pdf_quote_verified": pdf_verified,
        "pdf_quote_status": pdf_status,
        "firmware_ref_verified": fw_verified,
        "register_schema_verified": svd_verified,
        "citations_verified": pdf_verified and fw_verified and svd_verified,
        "historical_ref_matched": hist_match,
        "simulated_behavior_reproduced": sim_repro,
        "physical_hardware_confirmed": False,
        "physical_hardware_note": (
            "Not tested on physical silicon. Historical cases reference merged upstream Zephyr commits "
            "and official STMicroelectronics documentation."
        ),
    }


def _build_featured_walkthroughs(
    cases_by_id: Dict[str, dict],
    ensure_crop_fn,
    register_svd_fn,
) -> List[dict]:
    """Curated, judge-friendly historical walkthroughs with highlighted PDFs and plain-English chains."""
    specs = [
        {
            "id": "u5_stop2_errata",
            "badge": "Historical 2026 Fix · STM32U5",
            "headline": "Deep-sleep wake-up hang & instruction-cache corruption",
            "plain_summary": (
                "When an STM32U5 microcontroller wakes up from deep sleep (Stop 2/3) right as it enters sleep, "
                "official silicon erratum ES0499 §2.2.5 warns the chip can hang unless software disables the SHSI "
                "oscillator first—and §2.2.11 warns the instruction cache can corrupt unless ICACHE is disabled before "
                "Stop entry. Both workarounds were merged into Zephyr RTOS on 2026-11-27 (commit 0523bcbc)."
            ),
            "family": "stm32u5",
            "doc_code": "ES0499",
            "doc_section": "2.2.5 & 2.2.11",
            "doc_page": 8,
            "doc_quote": "If PLL2, PLL3, HSI48, or SHSI is activated when entering Stop 2 or Stop 3 mode, there are a few clock cycles during the low-power entry sequence where a wakeup request can lead to a device hang-up.",
            "fw_file": "soc/st/stm32/stm32u5x/power.c",
            "fw_ref": "Upstream Zephyr commit 0523bcbc (2026-11-27, parent pre-fix vs patched)",
            "before_snippet": (
                "/* Pre-fix: entered Stop 2/3 directly without disabling SHSI or ICACHE */\n"
                "LL_PWR_SetPowerMode(LL_PWR_MODE_STOP2);\n"
                "LL_LPM_EnableDeepSleep();\n"
                "k_cpu_idle();"
            ),
            "after_snippet": (
                "/* Patched (0523bcbc): apply ES0499 §2.2.5 + §2.2.11 workarounds */\n"
                "LL_RCC_SHSI_Disable();\n"
                "LL_ICACHE_Disable();\n"
                "LL_PWR_SetPowerMode(LL_PWR_MODE_STOP2);\n"
                "k_cpu_idle();"
            ),
            "peripheral": "RCC",
            "register": "RCC_CR",
            "bitfield": "SHSION",
            "probe_id": "0523bcbc_stop_u5",
            "what_sim_proves": (
                "An author-written C11 register-state fixture verifies that the pre-fix register write sequence "
                "leaves RCC_CR.SHSION=1 and ICACHE_CR.EN=1 at Stop entry (failing the ES0499 invariant assertions), "
                "whereas the patched sequence clears both bits before Stop entry and passes."
            ),
            "what_sim_does_not_prove": (
                "This does NOT execute the full Zephyr kernel binary or run on a physical STM32U5 silicon die; "
                "it checks the documented register-state invariant deterministically."
            ),
            "historical_commit": "0523bcbc",
        },
        {
            "id": "h7_dma_trbuff",
            "badge": "Historical 2026 Fix · STM32H7",
            "headline": "Missing DMA TRBUFF bit risks silent UART data corruption",
            "plain_summary": (
                "On STM32H7 microcontrollers, Reference Manual RM0433 and Errata ES0392 require setting bit 20 "
                "(TRBUFF) in the DMA stream configuration register (DMA_SxCR) whenever a DMA stream services UART/USART "
                "peripherals. The historical Zephyr STM32 DMA driver left TRBUFF=0 until upstream commit 416e1fd5 (2026-12-04)."
            ),
            "family": "stm32h7",
            "doc_code": "RM0433",
            "doc_section": "15.5.5 (DMA_SxCR) / ES0392 §2.20.4",
            "doc_page": 662,
            "doc_quote": "This bit must be set to 1 if the DMA stream manages UART/USART/LPUART transfers.",
            "fw_file": "drivers/dma/dma_stm32.c",
            "fw_ref": "Upstream Zephyr commit 416e1fd5 (2026-12-04, STM32H7 DMA TRBUFF fix)",
            "before_snippet": (
                "/* Pre-fix: DMA_SxCR programmed without checking UART/USART TRBUFF requirement */\n"
                "LL_DMA_ConfigTransfer(dma, id, direction | mode | periph_inc | mem_inc);"
            ),
            "after_snippet": (
                "/* Patched (416e1fd5): enable bufferable transfers (bit 20) for UART DMA streams */\n"
                "if (dma_stm32_needs_trbuff(slot)) {\n"
                "    LL_DMA_EnableBufferableTransfer(dma, id);\n"
                "}"
            ),
            "peripheral": "DMA1",
            "register": "S0CR",
            "bitfield": "TRBUFF",
            "probe_id": "h7_dma_trbuff",
            "what_sim_proves": (
                "An author-written C11 fixture verifies bit 20 (mask 0x00100000) in the memory-mapped DMA_S0CR "
                "register word: pre-fix leaves bit 20 cleared (FAIL), while the patched sequence sets bit 20 (PASS)."
            ),
            "what_sim_does_not_prove": (
                "This simulates the register-write contract in isolation; it does not reproduce physical AHB/APB "
                "bus-bridge timing on real STM32H7 silicon."
            ),
            "historical_commit": "416e1fd5",
        },
        {
            "id": "u5_vrefbuf_ready",
            "badge": "Historical 2026 Fix · STM32U5",
            "headline": "Analog voltage reference enabled without waiting for ready flag",
            "plain_summary": (
                "RM0456 Section 36.3 (page 1488) explicitly states that after enabling the internal voltage reference "
                "buffer (VREFBUF_CSR.ENVR = 1, HIZ = 0), software must wait until the hardware sets the VRR ready bit "
                "(bit 3). Zephyr's STM32 VREFBUF driver previously returned before VRR became 1, fixed in commit 9ca80eca."
            ),
            "family": "stm32u5",
            "doc_code": "RM0456",
            "doc_section": "36.3",
            "doc_page": 1488,
            "doc_quote": "the user must wait until VRR bit is set, meaning that the voltage reference output has reached its expected value.",
            "fw_file": "drivers/regulator/regulator_stm32_vrefbuf.c",
            "fw_ref": "Upstream Zephyr commit 9ca80eca (VREFBUF VRR wait fix)",
            "before_snippet": (
                "/* Pre-fix: enabled VREFBUF and returned immediately before VRR=1 */\n"
                "LL_VREFBUF_Enable();\n"
                "return 0;"
            ),
            "after_snippet": (
                "/* Patched (9ca80eca): poll VREFBUF_CSR.VRR until hardware signals output stable */\n"
                "LL_VREFBUF_Enable();\n"
                "while (!LL_VREFBUF_IsVREFReady()) { /* wait for VRR */ }\n"
                "return 0;"
            ),
            "peripheral": "VREFBUF",
            "register": "VREFBUF_CSR",
            "bitfield": "VRR",
            "probe_id": "9ca80eca_vrefbuf_u5",
            "what_sim_proves": (
                "An author-written C11 fixture models VREFBUF_CSR settling cycles: the pre-fix path reads analog "
                "output while VRR=0 (FAIL), whereas the patched polling loop waits until VRR=1 (PASS)."
            ),
            "what_sim_does_not_prove": (
                "This checks the polling sequence against a synthetic settling model; it does not measure analog "
                "millivolt settling curves on an oscilloscope."
            ),
            "historical_commit": "9ca80eca",
        },
        {
            "id": "f4_i2c_cr1_stop",
            "badge": "Manual Rule Audit · STM32F4",
            "headline": "Writing I2C_CR1 while hardware STOP bit is still pending",
            "plain_summary": (
                "RM0090 Section 27.6.1 (page 857) forbids software from performing any write access to I2C_CR1 while "
                "STOP, START, or PEC is still set by hardware, because it can trigger a duplicate bus condition. "
                "An audit of drivers/i2c/i2c_stm32_v1.c line 41 flagged a read-modify-write clearing STOP directly."
            ),
            "family": "stm32f4",
            "doc_code": "RM0090",
            "doc_section": "27.6.1",
            "doc_page": 857,
            "doc_quote": "When the STOP, START or PEC bit is set, the software must not perform any write access to I2C_CR1 before this bit is cleared by hardware.",
            "fw_file": "drivers/i2c/i2c_stm32_v1.c",
            "fw_ref": "drivers/i2c/i2c_stm32_v1.c:41 (RM0090 §27.6.1 prohibition)",
            "before_snippet": (
                "/* Observed source line 41: writes I2C_CR1 while STOP bit is still 1 */\n"
                "if (cr1 & I2C_CR1_STOP) {\n"
                "    stm32_reg_write(&i2c->CR1, cr1 & ~I2C_CR1_STOP);\n"
                "}"
            ),
            "after_snippet": (
                "/* Proposed fix: poll until hardware clears STOP (or reset via SWRST on timeout) */\n"
                "while (stm32_reg_read(&i2c->CR1) & I2C_CR1_STOP) {\n"
                "    if (timed_out) { i2c_stm32_reset(dev); break; }\n"
                "}"
            ),
            "peripheral": "I2C1",
            "register": "CR1",
            "bitfield": "STOP",
            "probe_id": "head_f4_i2c_cr1_stop",
            "what_sim_proves": (
                "An author-written C11 MMIO bus-monitor fixture traps any write to I2C1_CR1 while bit 9 (STOP) is "
                "still 1 (FAIL), and verifies that waiting for hardware to clear STOP avoids the illegal write (PASS)."
            ),
            "what_sim_does_not_prove": (
                "This verifies the RM0090 register-access rule in simulation; physical I2C bus waveforms on an "
                "STM32F407 board have not been captured."
            ),
            "historical_commit": "RM0090-27.6.1",
        },
    ]

    out = []
    for sp in specs:
        crop = ensure_crop_fn(sp["family"], sp["doc_code"], sp["doc_page"], sp["doc_quote"])
        register_svd_fn(sp["family"], sp["peripheral"], sp["register"])
        c_meta = cases_by_id.get(sp["id"])
        out.append({
            **sp,
            "crop_path": crop,
            "patch": (c_meta or {}).get("patch", ""),
            "svd_key": f"{sp['family']}:{sp['peripheral'].upper()}:{sp['register'].upper()}",
        })
    return out


def build_web_bundle(dest_dir: Path | None = None) -> dict:
    """Export all verified benchmark runs, doc consistency results, SVD schemas, MMIO probes, and highlighted PDF crops."""
    ensure_dirs()
    dest_dir = dest_dir or WEB_PUBLIC_DIR
    crops_out = dest_dir / "crops"
    crops_out.mkdir(parents=True, exist_ok=True)

    cases = []
    cases_by_id: Dict[str, dict] = {}
    cfile = CASES_DIR / "real_2026_cases.json"
    if cfile.is_file():
        raw_cases = json.loads(cfile.read_text("utf8"))
        for c in raw_cases:
            item = {
                "id": c["id"],
                "family": c["family"],
                "fix_sha": c["fix_sha"],
                "parent_sha": c.get("parent_sha", ""),
                "date": c["date"],
                "errata_doc": c["errata_doc"],
                "errata_sections": c["errata_sections"],
                "rm_doc": c["rm_doc"],
                "peripheral": c["peripheral"],
                "registers": c["registers"],
                "title": c["title"],
                "changed_paths": c["changed_paths"],
                "patch": c.get("patch", ""),
            }
            cases.append(item)
            cases_by_id[item["id"]] = item

    runs = _load_json_dir(RESULTS_DIR / "runs")
    controls = _load_json_dir(RESULTS_DIR / "controls")
    unfocused_runs = _load_json_dir(RESULTS_DIR / "unfocused")
    live_runs = _load_json_dir(RESULTS_DIR / "live")

    # Run all controlled C11 fixtures and label bundled outputs clearly as recorded traces
    recorded_ts = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    mmio_probes = run_all_hardware_probes()
    for p in mmio_probes:
        p["provenance"] = "recorded_simulation_trace"
        p["recorded_at_utc"] = recorded_ts
        p["author_written_fixture"] = True
        p["production_firmware_executed"] = False
        p["physical_silicon_tested"] = False
    probe_case_ids = {p["case_id"] for p in mmio_probes}

    # Load SVD schemas
    svds: Dict[str, SvdDevice] = {}
    for fam, info in FAMILY_DOCS.items():
        svd_p = SVD_DIR / info["svd"]
        if svd_p.is_file():
            svds[fam] = SvdDevice.from_file(svd_p)

    svd_schemas: Dict[str, dict] = {}

    def register_svd(family: str, peripheral: str, reg: str) -> None:
        if family not in svds or not peripheral or not reg:
            return
        key = f"{family}:{peripheral.upper()}:{reg.upper()}"
        if key in svd_schemas:
            return
        res = svds[family].lookup(peripheral, reg)
        if res.get("found"):
            svd_schemas[key] = res

    def ensure_crop(
        family: str,
        doc_code: str,
        page: int,
        highlight_quote: Optional[str] = None,
    ) -> str | None:
        if not page or doc_code not in PDF_SOURCES:
            return None
        pdf_path = PDF_DIR / PDF_SOURCES[doc_code]["filename"]
        if not pdf_path.is_file():
            return None
        if highlight_quote and len(highlight_quote.strip()) >= 6:
            qhash = hashlib.sha1(highlight_quote.strip().encode("utf-8")).hexdigest()[:8]
            fname = f"{family}_{doc_code}_p{page}_hl_{qhash}.png"
        else:
            fname = f"{family}_{doc_code}_p{page}.png"
        dest = crops_out / fname
        if not dest.is_file():
            try:
                render_page_png(
                    pdf_path,
                    page,
                    dest,
                    scale=1.6,
                    highlight_quote=highlight_quote,
                )
            except Exception:
                return None
        return f"crops/{fname}"

    for c in cases:
        for reg in c.get("registers", []):
            register_svd(c["family"], c["peripheral"], reg)

    for run in runs:
        fam = run.get("family", "stm32u5")
        cid = run.get("case_id")
        for row in run.get("findings", []):
            f = row.get("finding", {})
            v = row.get("verification", {})
            row["evidence_levels"] = _build_evidence_levels(row, probe_case_ids, cid)
            register_svd(fam, f.get("peripheral", ""), f.get("register", ""))
            mp = v.get("pdf_check", {}).get("matched_page")
            code = v.get("pdf_check", {}).get("resolved_doc_code") or f.get("doc_code", "").upper()
            if mp and row.get("ground_truth", {}).get("mechanism_hit"):
                crop = ensure_crop(fam, code, mp, f.get("doc_quote"))
                if crop:
                    row["crop_path"] = crop

    for ctrl in controls:
        fam = ctrl.get("family", "stm32u5")
        cid = ctrl.get("case_id")
        for row in ctrl.get("findings", []):
            f = row.get("finding", {})
            row["evidence_levels"] = _build_evidence_levels(row, probe_case_ids, cid)
            register_svd(fam, f.get("peripheral", ""), f.get("register", ""))

    for lrun in live_runs:
        fam = lrun.get("family", "stm32u5")
        for row in lrun.get("findings", []):
            f = row.get("finding", {})
            v = row.get("verification", {})
            row["evidence_levels"] = _build_evidence_levels(row, probe_case_ids, None)
            register_svd(fam, f.get("peripheral", ""), f.get("register", ""))
            mp = v.get("pdf_check", {}).get("matched_page")
            code = v.get("pdf_check", {}).get("resolved_doc_code") or f.get("doc_code", "").upper()
            if mp:
                crop = ensure_crop(fam, code, mp, f.get("doc_quote"))
                if crop:
                    row["crop_path"] = crop

    for urun in unfocused_runs:
        fam = urun.get("family", "stm32u5")
        for row in urun.get("findings", []):
            f = row.get("finding", {})
            v = row.get("verification", {})
            row["evidence_levels"] = _build_evidence_levels(row, probe_case_ids, None)
            register_svd(fam, f.get("peripheral", ""), f.get("register", ""))
            mp = v.get("pdf_check", {}).get("matched_page")
            code = v.get("pdf_check", {}).get("resolved_doc_code") or f.get("doc_code", "").upper()
            if mp and row.get("matched_cases"):
                crop = ensure_crop(fam, code, mp, f.get("doc_quote"))
                if crop:
                    row["crop_path"] = crop

    # Load Document Intelligence Cross-Manual Consistency Benchmark
    doc_consistency: dict = {"spec": None, "arms": []}
    dc_spec_path = CASES_DIR / "doc_consistency_f4.json"
    if dc_spec_path.is_file():
        dc_spec = json.loads(dc_spec_path.read_text("utf8"))
        # Render highlighted crops for every item's governing page
        for it in dc_spec.get("items", []):
            dcode = (it.get("governing_docs") or [""])[0]
            pg = (it.get("governing_pages") or [0])[-1]
            if dcode and pg:
                crop = ensure_crop("stm32f4", dcode, pg, it.get("reference_quote"))
                if crop:
                    it["crop_path"] = crop
        doc_consistency["spec"] = dc_spec

    dc_dir = RESULTS_DIR / "doc_consistency"
    if dc_dir.is_dir():
        for p in sorted(dc_dir.glob("doc_consistency_f4_v1__*.json")):
            try:
                doc_consistency["arms"].append(json.loads(p.read_text("utf8")))
            except Exception:
                continue

    # Load Blind Engineering Change-Impact Audit scenarios, frozen manifest, and method runs
    change_impact: dict = {"manifest": None, "scenarios": [], "blinded_review_queue": []}
    ci_keys_dir = CASES_DIR / "change_impact_keys"
    ci_inputs_dir = CASES_DIR / "change_impact_inputs"
    ci_out_dir = RESULTS_DIR / "change_impact"
    m_path = ci_keys_dir / "manifest.sha256.json"
    if m_path.is_file():
        change_impact["manifest"] = json.loads(m_path.read_text("utf8"))
    q_path = ci_out_dir / "blinded_review_queue.json"
    if q_path.is_file():
        change_impact["blinded_review_queue"] = json.loads(q_path.read_text("utf8"))

    for in_file, key_file in [
        ("u5_multidoc_unstructured_input.json", "u5_multidoc_unstructured.key.json"),
        ("f4_multidoc_unstructured_input.json", "f4_multidoc_unstructured.key.json"),
        ("f4_vdd20_input.json", "f4_vdd20.key.json"),
        ("u5_rev_u_lowpower_input.json", "u5_rev_u_lowpower.key.json"),
    ]:
        ip = ci_inputs_dir / in_file
        kp = ci_keys_dir / key_file
        if not (ip.is_file() and kp.is_file()):
            continue
        inp_obj = json.loads(ip.read_text("utf8"))
        key_obj = json.loads(kp.read_text("utf8"))
        fam = inp_obj["family"]
        sid = inp_obj["scenario_id"]
        for it in key_obj.get("items", []):
            crops = []
            for rq in it.get("reference_quotes", []):
                cp = ensure_crop(fam, rq["doc_code"], int(rq["page"]), rq["quote"])
                if cp:
                    crops.append({"doc_code": rq["doc_code"], "page": int(rq["page"]), "crop_path": cp, "quote": rq["quote"]})
            it["crops"] = crops
        method_runs = []
        if ci_out_dir.is_dir():
            for rp in sorted(ci_out_dir.glob(f"{sid}__*.json")):
                try:
                    rec = json.loads(rp.read_text("utf8"))
                    # Omit redundant raw_findings from web bundle to keep data.json lean
                    rec.pop("raw_findings", None)
                    method_runs.append(rec)
                except Exception:
                    continue
        change_impact["scenarios"].append({
            "scenario_id": sid,
            "input": inp_obj,
            "key": key_obj,
            "runs": method_runs,
        })

    # Load Section 8 STM32U5 deep-manual pooled adjudication + render highlighted PDF crops
    u5_deep_adj = None
    adj_path = RESULTS_DIR / "u5_deep_manual_adjudication.json"
    if adj_path.is_file():
        u5_deep_adj = json.loads(adj_path.read_text("utf8"))
        adj_quotes = {
            "U5-08": (696, "The software polls suspended flag GPDMA_CxSR.SUSPF until SUSPF = 1"),
            "U5-09": (696, "The software polls suspended flag GPDMA_CxSR.SUSPF until SUSPF = 1"),
            "U5-13": (1076, "After a memory-mapped read, the software must perform a synchronization barrier than an abort."),
            "U5-14": (437, "The Shutdown mode cannot be entered if the BREN bit is set in the PWR backup domain control register 1"),
            "U5-10": (406, "The isolation must be removed before using the analog peripherals, by setting the ASV bit in the PWR_SVMCR register"),
            "U5-15": (410, "The EPOD"),
        }
        for af in u5_deep_adj.get("findings", []):
            pg_q = adj_quotes.get(af["id"])
            if pg_q:
                af["crop_path"] = ensure_crop("stm32u5", "RM0456", pg_q[0], pg_q[1])

    u5m03_val = None
    val_path = RESULTS_DIR / "u5m03_validation.json"
    if val_path.is_file():
        u5m03_val = json.loads(val_path.read_text("utf8"))
        register_svd("stm32u5", "OCTOSPI1", "WCCR")
        register_svd("stm32u5", "PWR", "PWR_VOSR")
        for doc_entry in u5m03_val.get("documents_linked", []):
            cp = ensure_crop("stm32u5", doc_entry["doc_code"], int(doc_entry["page"]), doc_entry["quote"])
            if cp:
                doc_entry["crop_path"] = cp

    featured_walkthroughs = _build_featured_walkthroughs(cases_by_id, ensure_crop, register_svd)

    # Copy any existing crops in results/crops
    res_crops = RESULTS_DIR / "crops"
    if res_crops.is_dir():
        for png in res_crops.glob("*.png"):
            target = crops_out / png.name
            if not target.is_file():
                shutil.copy2(png, target)

    bundle = {
        "bundle_generated_at_utc": recorded_ts,
        "change_impact": change_impact,
        "u5_deep_manual_adjudication": u5_deep_adj,
        "u5m03_validation": u5m03_val,
        "featured_walkthroughs": featured_walkthroughs,
        "doc_consistency": doc_consistency,
        "cases": cases,
        "runs": runs,
        "controls": controls,
        "unfocused_runs": unfocused_runs,
        "live_runs": live_runs,
        "mmio_probes": mmio_probes,
        "svd_schemas": svd_schemas,
    }
    (dest_dir / "data.json").write_text(
        json.dumps(bundle, ensure_ascii=False), encoding="utf8"
    )
    print(
        f"[pack] Exported web/public/data.json ({len(change_impact['scenarios'])} blind CI scenarios, "
        f"{sum(len(s['runs']) for s in change_impact['scenarios'])} CI runs, "
        f"{len(runs)} benchmark runs, {len(controls)} clean controls, {len(unfocused_runs)} unfocused runs, "
        f"{len(live_runs)} live audits, {len(doc_consistency['arms'])} doc-consistency arms, "
        f"{len(mmio_probes)} MMIO probes, {len(svd_schemas)} SVD schemas)",
        flush=True,
    )
    return bundle


class MmioProbeReq(BaseModel):
    case_id: str = Field(..., max_length=64)
    variant: str = Field("pre_fix", pattern="^(pre_fix|post_fix)$")


@app.get("/api/health")
def api_health():
    return {
        "ok": True,
        "mode": "local_server",
        "compiler": "ziglang cc (clang 22.1.8)",
        "live_mmio_enabled": True,
        "live_savant_enabled": bool(get_api_key()),
        "server_time_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


class CustomAuditReq(BaseModel):
    family: str = Field("stm32f4", pattern="^(stm32f4|stm32u5)$")
    ecr_text: str = Field(..., min_length=20, max_length=6000)
    board_dossier: str = Field(..., min_length=20, max_length=12000)


@app.post("/api/live-change-impact")
def api_live_change_impact(req: CustomAuditReq):
    """Run a genuine live SubQ Savant 1.4 change-impact audit on custom user-supplied text (local server only)."""
    if not get_api_key():
        raise HTTPException(400, "SUBQ_API_KEY is not configured on the local server.")
    from .change_impact import CHANGE_IMPACT_SCHEMA, SYSTEM_PROMPT, build_page_units
    from .pdf_store import verify_quote_in_pages
    from .savant_client import call_savant

    docs = (
        ["RM0090", "DS8626", "ES0182", "AN4488", "AN4031", "AN2867"]
        if req.family == "stm32f4"
        else ["RM0456", "DS13737", "ES0499", "AN5373", "AN5652", "AN2867"]
    )
    units, docs_cache = build_page_units(req.family, docs)
    # Treat user-supplied text strictly as untrusted data separated by explicit delimiters
    user_prompt = (
        "<<<UNTRUSTED_USER_ECR>>>\n"
        f"{req.ecr_text.strip()}\n"
        "<<<END_UNTRUSTED_USER_ECR>>>\n\n"
        "<<<UNTRUSTED_USER_BOARD_BASELINE>>>\n"
        f"{req.board_dossier.strip()}\n"
        "<<<END_UNTRUSTED_USER_BOARD_BASELINE>>>\n\n"
        "=== OFFICIAL MANUFACTURER DOCUMENTATION ===\n"
        + "".join(u["text"] for u in units)
    )
    res = call_savant(
        system_prompt=SYSTEM_PROMPT,
        user_text=user_prompt,
        schema_name="engineering_change_impact",
        json_schema=CHANGE_IMPACT_SCHEMA,
        reasoning_effort="low",
        max_tokens=32768,
        prompt_cache_key=f"custom_live_{req.family}_v2",
        timeout_s=600.0,
    )
    findings = (res.get("parsed") or {}).get("findings", [])
    checked = []
    for f in findings:
        cits = []
        for c in f.get("citations", []):
            dc = str(c.get("doc_code", "")).strip().upper()
            pg = int(c.get("page", 0) or 0)
            qt = str(c.get("quote", "")).strip()
            pages = docs_cache.get(dc, [])
            chk = verify_quote_in_pages(pages, qt, pg) if pages else {"status": "unknown_doc", "matched_page": None}
            cits.append({**c, "status": chk.get("status"), "matched_page": chk.get("matched_page")})
        checked.append({"finding": f, "citations_checked": cits})
    return {
        "provenance": "live_savant_unevaluated_custom_input",
        "disclaimer": "Unevaluated user-provided input. Citations are checked verbatim against local PDFs, but no independent ground-truth accuracy claim applies.",
        "family": req.family,
        "prompt_tokens": res["prompt_tokens"],
        "cached_tokens": res["cached_tokens"],
        "elapsed_s": res["elapsed_s"],
        "findings": checked,
    }


@app.get("/api/status")
def api_status():
    return {
        "mode": "local_server",
        "api_key_present": bool(get_api_key()),
        "pdfs": [p.name for p in PDF_DIR.glob("*.pdf")] if PDF_DIR.is_dir() else [],
        "svds": [p.name for p in SVD_DIR.glob("*.svd")] if SVD_DIR.is_dir() else [],
    }


@app.get("/api/data")
def api_data():
    data_file = WEB_PUBLIC_DIR / "data.json"
    if data_file.is_file():
        return JSONResponse(json.loads(data_file.read_text("utf8")))
    return JSONResponse(build_web_bundle())


@app.post("/api/mmio-run")
def api_mmio_run(req: MmioProbeReq):
    spec = HARDWARE_PROBES.get(req.case_id)
    if not spec:
        raise HTTPException(404, "Unknown MMIO probe")
    res = compile_and_run_c(spec[f"{req.variant}_c"], f"{req.case_id}_{req.variant}")
    return {
        **res,
        "provenance": "fresh_live_c11_execution",
        "executed_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "author_written_fixture": True,
        "production_firmware_executed": False,
        "physical_silicon_tested": False,
    }


dist_dir = Path(__file__).resolve().parent.parent / "web" / "dist"
if dist_dir.is_dir():
    app.mount("/", StaticFiles(directory=str(dist_dir), html=True), name="static")


def main() -> None:
    import sys

    if "--export" in sys.argv:
        build_web_bundle()
        return
    uvicorn.run(app, host="127.0.0.1", port=8851)


if __name__ == "__main__":
    main()
