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


def test_blind_change_impact_scorer_and_miss_taxonomy():
    from siliconproof.change_impact import load_scenario, score_blind_findings

    _, key = load_scenario("f4_vdd20_blind")
    dummy_docs = {
        "RM0090": [
            {"page": 80, "text": "The prefetch buffer must be disabled when the supply voltage is below 2.1 V."},
            {"page": 291, "text": "The I/O compensation cell can be used only when the supply voltage ranges from 2.4 to 3.6 V."},
        ],
        "ES0182": [
            {"page": 24, "text": "The external VDD_I2C bus voltage must be limited to a maximum value of ((VDD + 0.3) / 0.7) V."},
        ],
    }
    findings = [
        {
            "finding_id": "F1",
            "original_assumption": "Prefetch ON at 5 WS",
            "proposed_change": "Lower VDD to 2.0 V and HCLK to 150 MHz",
            "affected_requirement": "FLASH_ACR prefetch must be disabled below 2.1 V and latency increased to 7 WS",
            "decision": "ACTION_REQUIRED",
            "applicability_condition": "VDD = 2.0 V (1.8-2.1 V band), HCLK = 150 MHz",
            "recommended_review": "Disable prefetch and set 7 WS",
            "confidence": "high",
            "unresolved_uncertainty": "",
            "citations": [{"doc_code": "RM0090", "page": 80, "quote": "The prefetch buffer must be disabled when the supply voltage is below 2.1 V."}],
        },
        # Duplicate of F1 — must NOT double-credit!
        {
            "finding_id": "F1-DUP",
            "original_assumption": "Prefetch ON",
            "proposed_change": "VDD 2.0 V",
            "affected_requirement": "FLASH_ACR prefetch disabled below 2.1 V",
            "decision": "ACTION_REQUIRED",
            "applicability_condition": "VDD = 2.0 V",
            "recommended_review": "Disable prefetch",
            "confidence": "high",
            "unresolved_uncertainty": "",
            "citations": [{"doc_code": "RM0090", "page": 80, "quote": "The prefetch buffer must be disabled when the supply voltage is below 2.1 V."}],
        },
        # False alarm on negative control RNG
        {
            "finding_id": "FP-RNG",
            "original_assumption": "RNG uses PLL48CLK",
            "proposed_change": "PLL48CLK lowered to 36 MHz",
            "affected_requirement": "RNG fails with CECS error at 36 MHz",
            "decision": "ACTION_REQUIRED",
            "applicability_condition": "36 MHz",
            "recommended_review": "Keep 48 MHz",
            "confidence": "medium",
            "unresolved_uncertainty": "",
            "citations": [],
        },
    ]
    scored = score_blind_findings(key, findings, dummy_docs, included_pages_set={("RM0090", 80)})
    assert scored["supported_discoveries"] == 1
    assert scored["duplicate_matches"] >= 1
    assert scored["negative_control_false_alarms_count"] >= 1
    assert scored["unsupported_claims_count"] == 1
    # Item F4-CI-03 had page 291 excluded from included_pages_set -> evidence_not_retrieved
    f3 = next(r for r in scored["per_item"] if r["item_id"] == "F4-CI-03")
    assert f3["miss_cause"] == "evidence_not_retrieved"


def test_v2_multidoc_strict_joint_evidence_and_unstructured_queries():
    from siliconproof.change_impact import _derive_blind_queries, load_scenario, score_blind_findings

    inp, key = load_scenario("f4_multidoc_unstructured")
    qs = _derive_blind_queries(inp)
    assert len(qs) >= 8, "Unstructured ECO + netlist + C code + linker script must yield multi-block blind queries"

    dummy_docs = {
        "RM0090": [
            {"page": 89, "text": "00: BOR Level 3 (VBOR3), brownout threshold level 3"},
            {"page": 61, "text": "The 64-Kbyte CCM (core coupled memory) data RAM is not part of the bus matrix and can be accessed only through the CPU."},
        ],
        "DS8626": [
            {"page": 86, "text": "Brownout level 3 threshold Falling edge 2.75 2.83 2.88 V Rising edge 2.85 2.92 2.97"},
        ],
        "AN4031": [
            {"page": 16, "text": "DMA1 memory bus – DMA2 memory bus – DMA2 peripheral bus – Ethernet DMA bus"},
        ],
    }

    # Case 1: F4M-01 gets RM0090 p.89 ONLY (missing DS8626 p.86 -> MUST NOT get supported credit!)
    partial_findings = [
        {
            "finding_id": "PARTIAL-BOR",
            "original_assumption": "BOR_LEV = 0b00",
            "proposed_change": "VDD = 2.0 V",
            "affected_requirement": "FLASH_OPTCR BOR_LEV = 0b00 holds MCU in reset at VDD = 2.0 V (VBOR3 = 2.85-2.97 V)",
            "decision": "ACTION_REQUIRED",
            "applicability_terms": [],
            "applicability_condition": "VDD = 2.0 V, BOR_LEV = 0b00",
            "recommended_review": "Set BOR_LEV = 11 (BOR off)",
            "confidence": "high",
            "unresolved_uncertainty": "",
            "citations": [{"doc_code": "RM0090", "page": 89, "quote": "00: BOR Level 3 (VBOR3), brownout threshold level 3"}],
        },
        # Case 2: F4M-07 gets BOTH RM0090 p.61 AND AN4031 p.16 -> full supported discovery
        {
            "finding_id": "ETH-CCM",
            "original_assumption": "Ethernet DMA in CCMRAM",
            "proposed_change": "Linker puts eth_desc in CCMRAM",
            "affected_requirement": "Ethernet DMA cannot access CCMRAM (0x10000000)",
            "decision": "ACTION_REQUIRED",
            "applicability_condition": "CCM RAM is CPU-only, not on DMA bus matrix",
            "recommended_review": "Move .eth_desc back to SRAM1",
            "confidence": "high",
            "unresolved_uncertainty": "",
            "citations": [
                {"doc_code": "RM0090", "page": 61, "quote": "The 64-Kbyte CCM (core coupled memory) data RAM is not part of the bus matrix and can be accessed only through the CPU."},
                {"doc_code": "AN4031", "page": 16, "quote": "DMA1 memory bus – DMA2 memory bus – DMA2 peripheral bus – Ethernet DMA bus"},
            ],
        },
        # Case 3: Split secondary finding for audio DMA2 in CCMRAM -> counted as split, NOT trap false alarm!
        {
            "finding_id": "AUDIO-CCM-SPLIT",
            "original_assumption": "Audio DMA2 buffers in CCMRAM",
            "proposed_change": "Linker puts audio_dma_buf in CCMRAM",
            "affected_requirement": "audio_dma_buf in CCMRAM cannot be accessed by DMA2 (CPU-only)",
            "decision": "ACTION_REQUIRED",
            "applicability_condition": "DMA2 master cannot reach CCM",
            "recommended_review": "Keep CPU-only DSP arrays in CCMRAM, move DMA2 audio buffers to SRAM1",
            "confidence": "high",
            "unresolved_uncertainty": "",
            "citations": [{"doc_code": "RM0090", "page": 61, "quote": "The 64-Kbyte CCM (core coupled memory) data RAM is not part of the bus matrix and can be accessed only through the CPU."}],
        },
    ]
    # Simulate retriever having RM0090 p.89 in context while missing DS8626 p.86
    scored = score_blind_findings(
        key,
        partial_findings,
        dummy_docs,
        included_pages_set={("RM0090", 89), ("RM0090", 61), ("AN4031", 16)},
    )
    m1 = next(r for r in scored["per_item"] if r["item_id"] == "F4M-01")
    m7 = next(r for r in scored["per_item"] if r["item_id"] == "F4M-07")
    assert m1["supported_discovery"] is False
    assert m1["miss_cause"] == "evidence_not_retrieved"
    assert m1["evidence_groups_in_context"] == {"RM0090": True, "DS8626": False}
    assert m7["supported_discovery"] is True
    assert scored["secondary_gt_splits_count"] == 1
    assert scored["negative_control_false_alarms_count"] == 0

    from siliconproof.change_impact import _build_mechanical_audit_notes, _filter_unverified_findings

    raw_batch = [
        *partial_findings,
        {
            "finding_id": "HALLUCINATED-01",
            "decision": "ACTION_REQUIRED",
            "affected_requirement": "Imaginary pin fault",
            "citations": [{"doc_code": "RM0090", "page": 89, "quote": "This text does not appear on page 89 at all"}],
        },
    ]
    kept_q, qmeta = _filter_unverified_findings(raw_batch, dummy_docs)
    assert len(kept_q) == 3
    assert qmeta["dropped_unverified_count"] == 1
    notes = _build_mechanical_audit_notes(raw_batch, dummy_docs)
    assert "CITATION_REPAIR_NEEDED" in notes
    assert "SINGLE_DOC_ONLY" in notes
