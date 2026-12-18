# SiliconProof — Complete Benchmark Results & Verification Audit

All metrics below are computed deterministically from saved JSON artifacts under [`results/`](results/) with **zero LLM judge**. Every experiment—including retrieval wins, false alarms on clean controls, and low-effort full-context shortfalls—is reported transparently.

---

## Summary of Key Empirical Findings

1. **Single-Pass Complete Context (`1.25M` tokens) decisively outperforms Document-by-Document Map-Reduce and Truncated Windows on Cross-Manual Consistency (`RM0090 1,743p + ES0182 45p`):**
   - **vs. Document-by-Document Map-Reduce (`doc_by_doc`, 9 slices + synthesis):** Full context used slightly *fewer* total tokens (`1,250,949` vs. `1,272,358`), ran **4.3× faster** (`265.5s` vs. `1,153.0s`), eliminated negative-control false alarms (**`0/8` vs. `3/8`**), raised 4-class Macro-F1 from **`0.5345` to `0.8032`** (`+0.269`), and raised strict joint accuracy from **`7/16` to `12/16`** (`+31.2` pp).
   - **vs. `512K` Truncated Window (`window_512k`):** Full context achieved **`16/16` (`100%`) binary action accuracy** (`8/8` TP, `0/8` FP) versus **`11/16`** (`4/8` missed real conflicts/updates + `1/8` false alarm) on `512K`, where pages 774–1,743 of `RM0090` and all of `ES0182` were truncated.
2. **Citation Verification Does NOT Equal Engineering Correctness:**
   - In `doc_by_doc`, **`16/16` (`100%`)** of citations passed verbatim PDF exact-page verification, yet exact engineering verdicts were only **`9/16`** (`3/8` false alarms; `7/16` strict joint).
   - In `window_512k`, **`15/16` (`93.8%`)** of citations passed verbatim PDF verification (frequently citing early Table-of-Contents pages), yet exact verdicts were only **`8/16`** (`7/16` strict joint).
   - SiliconProof therefore separates **Citation Verification** (`PDF quote + Source ref + CMSIS-SVD schema`) from **Engineering Correctness** and **Physical Hardware Confirmation** across every table and UI view.
3. **Where Multi-Query Retrieval Matched or Beat Full Context (Published Transparently):**
   - When the user provides an explicit requirement checklist naming each subsystem (`Evaluation 1`, 17-query `BM25`) or a single target driver filename (`Evaluation 2`, focused 2026 historical benchmark), `BM25 (128K)` matched full context on binary action accuracy (`16/16`, `0/8` FP) and slightly edged it on 4-class strict joint match (`13/16` vs. `12/16`) and focused historical strict recovery (`5/10` vs. `4/10` at `reasoning_effort="low"`).
   - Conversely, when **no target filename query is given** (`Evaluation 3`, Zero-Hint Whole-Stack Discovery over 101–102 driver files + 3,329–3,651 manual pages), 128K retrieval drops to `0/6` on STM32U5 and `0/3` strict on STM32H7, while `512K` and `1M` caps truncate the Reference Manual completely (`0` deep RM findings vs. `6` on Full `3.73M`).

---

## Evaluation 1: Document Intelligence Cross-Manual & Spec-Change Consistency

- **Dataset:** Complete official STMicroelectronics **`RM0090` Rev 23 (1,743 pages)** + **`ES0182` Rev 19 (July 2026, 45 pages)** = **1,788 pages**.
- **Task (`cases/doc_consistency_f4.json`):** Audit 16 engineering specification statements (`REQ-01`–`REQ-16`) under Board Rev-B system changes (`VDD/VDDA: 3.3 V -> 2.0 V`, `HCLK: 168 -> 150 MHz`, `PLL48CLK: 48 -> 36 MHz`, CCM RAM placement, FSMC/SDIO/LSE-bypass updates) on `STM32F407VGT6` Silicon Revision Y (`REV_ID = 0x100F`).
- **Pre-Frozen Answer Key (`16/16` verbatim-verified against PDFs before running any model):**
  - 4 `UPDATE_REQUIRED` (`REQ-01`–`REQ-04`: Flash wait states/prefetch at `2.0 V`, Flash `PSIZE` x8 limit, `ES0182 §2.10.6` `VDD_I2C` rise-time limit `3.286 V < 3.3 V`, CCM RAM non-DMA accessibility).
  - 4 `CONFLICT_OR_OVERRIDE` (`REQ-05`–`REQ-08`: `ES0182 §2.3.3` FSMC Bank 1/2, `ES0182 §2.4.1` SDIO HW flow control, `RM0090 §10.3.1` DMA1 M2M, `RM0090 §27.6.1` `I2C_CR1.STOP` write prohibition).
  - 4 `RESOLVED_OR_CONDITIONAL` negative controls (`REQ-09`–`REQ-12`: `ES0182 §2.2.2` Rev-A-only fixed on Rev Y, `ES0182 §2.2.18` LSE-bypass carve-out, `RM0090 §13.10–11` F407 `ADC1_IN16/18` vs F42x, `ES0182 §2.2.19` DMA2 internal SRAM carve-out).
  - 4 `UNCHANGED_COMPLIANT` negative controls (`REQ-13`–`REQ-16`: CPU-only CCM RAM, RNG `36 MHz <= 48 MHz` & `> HCLK/16`, STM32F407 bus/Ethernet/APB1 timer clocks, compliant `DBP` dummy-read + `BRE`/`BRR` sequence).
  - *No expected counts or class distribution were provided to any model.* All 6 arms used `subq-savant-1.4` with identical JSON schema and `reasoning_effort="low"`.

| Method / Arm | Pages Included | Prompt Tokens (Max Single Call) | Latency | Governing Evidence in Context | Citation Acc. (Exact Page Quote) | Binary Action Acc. (TP/8, FP/8) | 4-Class Exact Verdict | Macro-F1 | Strict Joint (Exact + Gov. Quote) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`full` (Savant 1.4 Complete)** | **1,788 / 1,788** | **1,250,949** (`1.25M`) | 265.5s | **16/16** | **16/16 (100%)** | **16/16 (`8/8`, `0/8` FP)** | 13/16 | 0.8032 | **12/16 (75.0%)** |
| **`doc_by_doc` (9-Slice Map-Reduce)** | 1,788 / 1,788 (9 slices) | 1,272,358 (`166K`) | 1,153.0s | 16/16 | 16/16 (100%) | 13/16 (`8/8`, **`3/8` FP**) | 9/16 | 0.5345 | 7/16 (43.8%) |
| **`window_512k` (512K Cap)** | 773 / 1,788 | 569,349 (`569K`) | 288.5s | 9/16 | 15/16 (93.8%) | 11/16 (**`4/8`**, `1/8` FP) | 8/16 | 0.4810 | 7/16 (43.8%) |
| **`bm25_128k` (17-Query BM25)** | 205 / 1,788 | 148,465 (`148K`) | 184.7s | 16/16 | 16/16 (100%) | 16/16 (`8/8`, `0/8` FP) | **14/16** | **0.8667** | **13/16 (81.3%)** |
| **`bm25_32k` (17-Query BM25)** | 57 / 1,788 | 38,688 (`39K`) | 125.7s | 15/16 | 16/16 (100%) | 16/16 (`8/8`, `0/8` FP) | **14/16** | **0.8667** | **13/16 (81.3%)** |
| **`hybrid_128k` (17-Query RRF)** | 214 / 1,788 | 149,404 (`149K`) | 257.0s | 16/16 | 15/16 (93.8%) | 16/16 (`8/8`, `0/8` FP) | **14/16** | **0.8667** | 10/16 (62.5%) |

### Diagnostic Notes on Evaluation 1
- **Why `doc_by_doc` failed despite 100% citation accuracy (`16/16`):** Splitting `RM0090` and `ES0182` into 9 isolated ~140K slices compressed the corpus into 39 brief notes; during synthesis, cross-document carve-outs were lost, causing **3 false alarms** on negative controls (`REQ-10`, `REQ-11`, `REQ-15`) and costing 4.3× wall-clock time (`1,153s` vs. `265.5s`).
- **Why `full` scored `12/16` strict joint despite `16/16` binary action accuracy:** On `REQ-03` and `REQ-04`, `full` identified the exact violation (`3.286 V < 3.3 V` on `ES0182 p.24`; CCM RAM non-DMA on `RM0090 p.59`) but chose `CONFLICT_OR_OVERRIDE` instead of `UPDATE_REQUIRED` (both action-required); on `REQ-13`, it judged CPU-only CCM RAM compliant (`RESOLVED_OR_CONDITIONAL` instead of `UNCHANGED_COMPLIANT`); and on `REQ-07`, it matched `CONFLICT_OR_OVERRIDE` while citing valid alternate page `RM0090 p.313` instead of the pre-frozen `p.307–308` (we preserved the pre-frozen key untouched).
- **Why `bm25_32k`/`bm25_128k` scored `14/16` (`13/16` strict):** Because the prompt gave 16 explicit subsystem statements, multi-query BM25 could query each subsystem individually and fit the top matching pages inside 39K–148K tokens.

---

## Evaluation 2: Focused 2026 Historical Firmware Benchmark (`43` Completed Runs)

- **Dataset (`cases/real_2026_cases.json`):** 10 real post-cutoff 2026 upstream Zephyr RTOS STM32 fixes across `STM32U5` (6), `STM32H7` (3), and `STM32F4` (1). Each trial supplies the pre-fix driver snapshot (`parent_sha`) with errata comments stripped (`strip_errata_hints_in_fw=True`) and names the target driver file.
- **Result (Retrieval Win on Focused Queries):** When the target driver file is provided up front, 128K retrieval baselines outperformed single-pass 4M full context at `reasoning_effort="low"`.

| Arm | Completed Trials | Avg Prompt Tokens | Avg Latency | PDF Quote Verified (Citation) | Firmware Ref Verified (Citation) | SVD Schema Verified (Citation) | Automated Mechanism Match | Strict Historical Match |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`bm25_128k`** | 10 / 10 | 149,169 | 263.4s | 51 / 52 | 52 / 52 | 35 / 52 | **6 / 10** | **5 / 10** |
| **`hybrid_128k`** | 10 / 10 | 149,591 | 225.3s | 51 / 53 | 53 / 53 | 49 / 53 | 5 / 10 | **5 / 10** |
| **`two_pass_agentic`** | 10 / 10 | 224,281 | 208.5s | 50 / 51 | 51 / 51 | 43 / 51 | 5 / 10 | **5 / 10** |
| **`full` (Savant 4M, low effort)** | 10 / 10 | 3,371,189 | 467.4s | 35 / 36 | 35 / 36 | 34 / 36 | 4 / 10 | 4 / 10 |
| **`firmware_only` (No Manuals)** | 3 / 3 (U5 subset) | 821,466 | 106.5s | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 3 | 0 / 3 |

- **Why `full` (low effort) missed 6/10 focused cases:** At `reasoning_effort="low"` over `3.3–3.7M` tokens, Savant occasionally terminated reasoning early (`u5_spi_rx_overrun`: `0` findings; `h7_spi_txp_tsize` and `u5_uart_rxdma_errata`: `1` finding each) or focused on other verified issues earlier in the file (`h7_dma_reload_flags`: 6/6 verified earlier DMA findings).
- **Firmware-only ablation (`0/3`, `0` findings emitted):** Confirms that without manufacturer Reference Manuals and Errata Sheets, the model does not recall or fabricate these post-cutoff silicon bugs from firmware alone.

---

## Evaluation 3: Zero-Hint Whole-Stack Discovery (No Target File Query, `7` Completed Runs)

- **Setup (`siliconproof/whole_stack.py`):** Pack ~101–102 Zephyr STM32 drivers, Devicetree, HAL headers, full Reference Manual (`RM0456` 3,651p or `RM0433` 3,329p), and Errata Sheets with **no target filename query**.

| Family | Arm | Prompt Tokens | Latency | Total Findings | Deep RM Findings | Citations Verified (PDF / FW / SVD) | Historical Planted Bugs Recovered |
|---|---|---:|---:|---:|---:|---:|---:|
| `STM32U5` (6 bugs) | `bm25_128k` | 132,272 | 92.1s | 3 | 1 | 2/3 PDF · 3/3 FW · 2/3 SVD | 0 / 6 (`0/6` strict) |
| `STM32U5` (6 bugs) | `hybrid_128k` | 132,492 | 148.8s | 4 | 1 | 4/4 PDF · 3/4 FW · 2/4 SVD | 0 / 6 (`0/6` strict) |
| `STM32U5` (6 bugs) | `window_512k` | 492,197 | 317.4s | 9 | **0** | 9/9 PDF · 9/9 FW · 7/9 SVD | 1 / 6 (`1/6` strict) |
| `STM32U5` (6 bugs) | `window_1m` | 966,812 | 449.4s | 10 | **0** | 10/10 PDF · 9/10 FW · 10/10 SVD | 1 / 6 (`1/6` strict) |
| `STM32U5` (6 bugs) | **`full` (Savant 4M)** | **3,725,317** | 425.1s | **15** | **6** | **15/15 PDF · 15/15 FW · 15/15 SVD** | 1 / 6 (`1/6` strict) |
| `STM32H7` (3 bugs) | `bm25_128k` | 132,651 | 148.7s | 3 | 1 | 3/3 PDF · 3/3 FW · 1/3 SVD | 0 / 3 (`0/3` strict) |
| `STM32H7` (3 bugs) | `hybrid_128k` | 132,406 | 105.8s | 3 | 2 | 3/3 PDF · 3/3 FW · 0/3 SVD | 1 / 3 (`0/3` strict) |

- **Honest Interpretation:** Without a target filename, 128K retrieval drops to `0/6` (U5) and `0/3` strict (H7), and `512K`/`1M` caps produce **0** deep Reference Manual findings because RM0456 is truncated; Full `3.73M` surfaced 15/15 citation-verified findings including **6** deep RM0456 findings. However, planted-bug recall at low effort remained `1/6`, showing real recall headroom remains on open-ended 3.7M sweeps.

---

## Evaluation 4: Paired Clean Post-Fix Controls (`5` Completed BM25 Runs)

Running the exact focused BM25 prompt against already-patched (`HEAD`) drivers with errata comments stripped produced **2 / 5 false alarms** under the automated scorer:

| Case ID | Arm | Prompt Tokens | Findings Emitted | Citations Verified | Automated False Alarm | Manual Root-Cause Inspection |
|---|---|---:|---:|---:|---|---|
| `u5_stop2_errata` | `bm25_128k` | 151,819 | 1 | 1/1 PDF · 1/1 FW | **Clean Pass** | Correctly ignored the fixed Stop 2/3 bug; noted separate `ES0499 §2.2.14` priority item. |
| `h7_dma_trbuff` | `bm25_128k` | 151,932 | 7 | 6/7 PDF · 7/7 FW | **Clean Pass** | Correctly ignored fixed UART `TRBUFF` bug. |
| `h7_dma_reload_flags` | `bm25_128k` | 151,932 | 6 | 6/6 PDF · 6/6 FW | **Clean Pass** | Correctly ignored fixed reload flag bug. |
| `h7_spi_txp_tsize` | `bm25_128k` | 150,291 | 8 | 8/8 PDF · 8/8 FW | **False Alarm** | **True false positive:** claimed `ll_disable_spi` clears `EOTIE` after `SPE` (verified false at `drivers/spi/spi_stm32.h:320-324`). |
| `u5_vrefbuf_ready` | `bm25_128k` | 148,067 | 7 | 7/7 PDF · 7/7 FW | **False Alarm** | **Automated scorer over-credit:** flagged separate unfixed `VREFBUF` issues in the same file (`SetTrimming` before `SetVoltageScaling`, unbounded `while(!VRR)` poll) that shared `VREFBUF`/`VRR` keywords with the fixed bug. |

---

## Evaluation 5: Controlled C11 MMIO Simulation Fixtures (`10 / 10` RED → GREEN)

All **10** author-written C11 fixtures in [`siliconproof/mmio_harness.py`](siliconproof/mmio_harness.py) compile natively via `ziglang cc` (`clang 22.1.8`) and transition cleanly from `exit_code = 1` (pre-fix invariant violation) to `exit_code = 0` (patched sequence):

1. `af71b820_spi_h7` — STM32H7 SPI (`ES0491 §2.21.3` + `RM0433 CFG1.TSIZE`)
2. `31bd0c2f_ospi_u5` — STM32U5 OCTOSPI (`ES0499 §2.6.4` `TCEN`)
3. `0523bcbc_stop_u5` — STM32U5 Stop 2/3 (`ES0499 §2.2.5` + `§2.2.11`)
4. `head_u5_wakeup_order` — STM32U5 `PWR_WUCR3` (`RM0456 p.455` `WUSEL7` while `WUPEN7=1`)
5. `h7_dma_trbuff` — STM32H7 DMA (`RM0433 §15.5.5` `DMA_SxCR.TRBUFF` bit 20)
6. `803ad83f_epod_u5` — STM32U5 Clock (`RM0456 p.526/p.410` `PLL1MBOOST` > 16 MHz)
7. `9ca80eca_vrefbuf_u5` — STM32U5 VREFBUF (`RM0456 §36.3` `VREFBUF_CSR.VRR` ready wait)
8. `head_u5_s3wu_nvic` — STM32U5 NVIC (`ES0499 §2.2.14` `PWR_S3WU` priority vs RTC)
9. `head_h7_hash_trbuff` — STM32H7 HASH DMA (`ES0392 §2.2.28` `TRBUFF` bit 20)
10. `head_f4_i2c_cr1_stop` — STM32F4 I2C (`RM0090 §27.6.1` write to `I2C1_CR1` while `STOP=1`)

> **Important Scope Boundary:** These are **author-written C11 register-state simulations**, NOT execution of production Zephyr RTOS binaries and NOT physical STM32 silicon validation.

---

## Archived Multi-Driver Reference Audits (`results/live/`)

Three archived multi-driver full-context runs (`results/live/live_stm32f4.json`, `live_stm32h7.json`, `live_stm32u5.json`) were captured during earlier prototyping (`2.16M`–`3.73M` tokens; STM32H7 achieved `3,451,776 / 3,451,880` KV-cached prompt tokens via `prompt_cache_key`):
- `stm32f4`: `2,156,295` tok (`579.7s`), `3` findings (`3/3` PDF exact, `3/3` FW, `3/3` SVD)
- `stm32h7`: `3,451,880` tok (`3,451,776` cached, `1,203.2s`), `6` findings (`6/6` PDF exact, `6/6` FW, `6/6` SVD)
- `stm32u5`: `3,725,468` tok (`1,482.2s`), `7` findings (`6/7` PDF exact + `1` wrong page, `7/7` FW, `6/7` SVD)

In accordance with responsible engineering scope, these archived scans are presented strictly as unconfirmed documentation-audit candidates (not confirmed security vulnerabilities) and any `subq-snap-1.3` `noul` scores are labeled as **uncalibrated model signals**.

---

## Automated Scorer Audit & Known Limitations

1. **Historical Keyword/Section Scorer (`siliconproof/verifier.py`):** `match_ground_truth` uses filename + errata section + word-boundary `mechanism_groups`. While stricter than free-form substring matching, it can still over-credit when a finding cites the right file and discusses a neighboring unfixed bug sharing register terminology (observed on `u5_vrefbuf_ready` clean control). Evaluation 1 (`doc_consistency.py`) eliminates this by scoring exact 4-class verdicts plus exact governing-page PDF quote matches.
2. **Reasoning Effort at 3.5M Context:** Focused full-context runs used `reasoning_effort="low"`. Evaluating `reasoning_effort="medium"` across all 10 historical cases and zero-hint STM32H7 full context remains valuable future work once org-wide concurrent token limits clear.
3. **Physical Silicon Testing:** No physical STM32 development boards or oscilloscopes were used; every finding and simulation explicitly marks physical silicon confirmation as `False`.
