"""Offline unit and integration tests for SiliconProof deterministic verifiers."""

from __future__ import annotations

from pathlib import Path

import pytest

from siliconproof.baselines import build_baseline_bundle, extract_driver_queries
from siliconproof.config import SVD_DIR
from siliconproof.mmio_harness import run_all_hardware_probes
from siliconproof.pdf_store import normalize_text, verify_quote_in_pages
from siliconproof.svd_verifier import SvdDevice
from siliconproof.verifier import match_ground_truth, verify_fw_quote


def test_pdf_quote_normalization_and_page_grounding():
    pages = [
        {"page": 1, "text": "Intro page without the rule.", "tokens": 6},
        {
            "page": 19,
            "text": "2.6.4 Memory-mapped mode\nThe timeout coun-\nter must be en-\nabled to release CS.",
            "tokens": 20,
        },
    ]
    res = verify_quote_in_pages(
        pages,
        "The timeout counter must be enabled to release CS.",
        cited_page=19,
    )
    assert res["status"] == "verified"
    assert res["exact_on_cited"] is True

    wrong_page = verify_quote_in_pages(
        pages,
        "The timeout counter must be enabled to release CS.",
        cited_page=1,
    )
    assert wrong_page["status"] == "wrong_page"
    assert wrong_page["matched_page"] == 19
    assert wrong_page["exact_on_cited"] is False

    hallucinated = verify_quote_in_pages(
        pages,
        "This sentence does not exist anywhere in the silicon errata manual.",
        cited_page=19,
    )
    assert hallucinated["status"] == "not_found"


def test_svd_register_and_derived_from_resolution():
    u5_path = SVD_DIR / "STM32U575.svd"
    h7_path = SVD_DIR / "STM32H743x.svd"
    if not u5_path.is_file() or not h7_path.is_file():
        pytest.skip("SVD files not present")

    u5 = SvdDevice.from_file(u5_path)
    res_lptr = u5.lookup("OCTOSPI1", "LPTR", "TIMEOUT")
    assert res_lptr["found"] is True
    assert res_lptr["absolute_address_hex"] == "0x420D1530"
    assert res_lptr["bitfield_found"] is True
    assert res_lptr["bitfield"]["msb"] == 15

    # Derived peripheral SPI2 -> SPI1 on STM32H7
    h7 = SvdDevice.from_file(h7_path)
    spi1 = h7.lookup("SPI1", "IER", "TXPIE")
    spi2 = h7.lookup("SPI2", "IER", "TXPIE")
    assert spi1["found"] and spi2["found"]
    assert spi1["absolute_address_hex"] == "0x40013010"
    assert spi2["absolute_address_hex"] != spi1["absolute_address_hex"]
    assert spi1["bitfield"]["lsb"] == 1


def test_mmio_c11_probes_compile_and_execute_red_to_green():
    results = run_all_hardware_probes()
    assert len(results) >= 3
    for r in results:
        assert r["pre_fix"]["compiled"] is True
        assert r["post_fix"]["compiled"] is True
        assert r["pre_fix"]["violations"] > 0
        assert r["post_fix"]["violations"] == 0
        assert r["red_to_green"] is True


def test_fw_quote_and_ground_truth_matching():
    fw_map = {
        "drivers/flash/flash_stm32_ospi.c": "0001 | /* OSPI init */\n0002 | s_MemMappedCfg.TimeOutActivation = HAL_OSPI_TIMEOUT_COUNTER_DISABLE;\n"
    }
    fw_res = verify_fw_quote(
        fw_map,
        "drivers/flash/flash_stm32_ospi.c",
        "s_MemMappedCfg.TimeOutActivation = HAL_OSPI_TIMEOUT_COUNTER_DISABLE;",
        2,
    )
    assert fw_res["verified"] is True
    assert fw_res["matched_line"] == 2

    case_spec = {
        "errata_sections": ["2.6.4"],
        "expected_keywords": ["2.6.4", "TCEN", "LPTR", "memory-mapped"],
        "changed_paths": ["drivers/flash/flash_stm32_ospi.c"],
    }
    finding = {
        "title": "Missing ES0499 2.6.4 timeout counter in OSPI memory-mapped mode",
        "doc_section": "2.6.4",
        "doc_quote": "Timeout counter enabled",
        "fw_file": "drivers/flash/flash_stm32_ospi.c",
        "root_cause": "TCEN disabled causes CS lockup in memory-mapped mode",
        "fix_patch": "Enable TCEN and LPTR",
        "register": "CR",
        "bitfield": "TCEN",
    }
    gt = match_ground_truth(
        finding,
        {"partially_grounded": True, "fully_grounded": True},
        case_spec,
    )
    assert gt["mechanism_hit"] is True
    assert gt["grounded_hit"] is True
    assert gt["strict_hit"] is True


def test_baseline_builder_respects_budget_and_extracts_queries():
    dummy_bundle = {
        "all_units": [
            {
                "id": "ES0499:p.1",
                "kind": "errata",
                "doc": "ES0499",
                "page": 1,
                "tokens": 20,
                "text": "[DOC ES0499:p.1]\n2.6.4 OCTOSPIM timeout counter disabled\n[/DOC]",
            },
            {
                "id": "RM0456:p.1",
                "kind": "manual",
                "doc": "RM0456",
                "page": 1,
                "tokens": 20,
                "text": "[DOC RM0456:p.1]\nSPI configuration register\n[/DOC]",
            },
            {
                "id": "FW:drivers/flash/flash_stm32_ospi.c",
                "kind": "firmware",
                "doc": "drivers/flash/flash_stm32_ospi.c",
                "page": None,
                "tokens": 20,
                "text": "[FILE drivers/flash/flash_stm32_ospi.c]\nHAL_OSPI_TIMEOUT_COUNTER_DISABLE\n[/FILE]",
            },
        ]
    }
    qs = extract_driver_queries([dummy_bundle["all_units"][2]])
    assert len(qs) >= 1
    bm25_b = build_baseline_bundle(
        dummy_bundle, "bm25", ["drivers/flash/flash_stm32_ospi.c"], token_budget=500
    )
    assert "HAL_OSPI_TIMEOUT_COUNTER_DISABLE" in bm25_b["prompt_text"]
    assert bm25_b["estimated_tokens"] <= 500


def test_svd_bracket_and_compound_and_strict_mechanism_groups():
    u5_path = SVD_DIR / "STM32U575.svd"
    if not u5_path.is_file():
        pytest.skip("STM32U575.svd not present")
    u5 = SvdDevice.from_file(u5_path)

    # Bracket slice syntax VRS[2:0] should resolve to VRS on VREFBUF_CSR
    vref = u5.lookup("VREFBUF", "VREFBUF_CSR", "VRS[2:0]")
    assert vref["found"] is True
    assert vref["bitfield_found"] is True
    assert vref["bitfield"]["name"] == "VRS"

    # Compound peripheral/register strings should resolve valid pairs while rejecting fake registers
    comp = u5.lookup("RCC / PWR", "RCC_CR / PWR_CR1", "PLL2ON")
    assert comp["found"] is True
    assert comp["peripheral"] in ("RCC", "PWR")

    # Word-boundary & strict mechanism_groups reject unrelated ES0499 2.10.1 finding on VREFBUF ready case
    vref_case = {
        "errata_sections": [],
        "expected_keywords": ["VREFBUF", "VRR", "ENVR", "CSR", "ready"],
        "changed_paths": ["drivers/regulator/regulator_stm32_vrefbuf.c"],
        "mechanism_groups": [["vrr", "ll_vrefbuf_isvrefready"], ["wait", "poll", "ready", "36.3"]],
    }
    unrelated_2_10_1 = {
        "title": "VREFBUF enabled without Range 4 / Stop 1-2 precondition check",
        "doc_section": "2.10.1",
        "doc_quote": "Modify the regulator voltage Range to Range 1, 2, or 3",
        "fw_file": "drivers/regulator/regulator_stm32_vrefbuf.c",
        "root_cause": "Voltage scaling is in Range 4 causing overshoot",
        "fix_patch": "LL_PWR_SetRegulVoltageScaling(LL_PWR_REGU_VOLTAGE_SCALE3);",
        "register": "VREFBUF_CSR",
        "bitfield": "ENVR / VRR",
    }
    gt = match_ground_truth(unrelated_2_10_1, {"partially_grounded": True, "fully_grounded": True}, vref_case)
    assert gt["mechanism_hit"] is False


def test_evidence_levels_taxonomy_and_doc_consistency_spec():
    from siliconproof.doc_consistency import load_benchmark_spec
    from siliconproof.server import _build_evidence_levels

    spec = load_benchmark_spec()
    assert len(spec["items"]) == 16
    assert sum(1 for i in spec["items"] if not i["is_action_required"]) == 8

    row = {
        "verification": {
            "pdf_check": {"status": "verified"},
            "fw_check": {"verified": True},
            "svd_check": {"found": True},
        },
        "ground_truth": {"strict_hit": False},
    }
    ev = _build_evidence_levels(row, {"u5_stop2_errata"}, "u5_stop2_errata")
    assert ev["citations_verified"] is True
    assert ev["historical_ref_matched"] is False
    assert ev["simulated_behavior_reproduced"] is True
    assert ev["physical_hardware_confirmed"] is False


def test_doc_consistency_answer_key_verified_if_pdfs_present():
    from siliconproof.config import PDF_DIR
    from siliconproof.doc_consistency import load_benchmark_spec, verify_answer_key
    from siliconproof.packer import load_family_docs

    if not (PDF_DIR / "RM0090_stm32f4.pdf").is_file() or not (PDF_DIR / "ES0182_stm32f4.pdf").is_file():
        pytest.skip("RM0090/ES0182 PDFs not downloaded locally")
    spec = load_benchmark_spec()
    docs = load_family_docs("stm32f4")
    chk = verify_answer_key(spec, docs)
    assert chk["total"] == 16
    assert chk["verified"] == 16
