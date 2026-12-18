# SiliconProof — Complete Benchmark Results, Token Ledger & Verification Audit

All metrics below are computed deterministically from saved JSON artifacts under [`results/`](results/) with **zero LLM judge**. Every experiment—including retrieval wins, false alarms on negative controls, low-effort full-context shortfalls, and an archived empty-citation v0 run—is reported transparently.

> **Corpus Size vs. Single-Request Context (Explicit Distinction):**
> Our three-family official STMicroelectronics documentation corpus spans **8,919 pages** in total (`RM0456` 3,651p + `ES0499` 51p + `RM0433` 3,329p + `ES0392` 46p + `ES0491` 54p + `RM0090` 1,743p + `ES0182` 45p). We never send all three families in one call; the **largest single Savant request** is **`3,702` pages (`3,725,468` input tokens)** for the STM32U5 whole-stack suite, and **`3,702` pages (`2,813,179` input tokens)** for the blind STM32U5 Change-Impact audit.

---

## Executive Scientific Summary (Where Full Context Wins vs. Where Retrieval Wins)

1. **Full Context Decisively Beats Truncated Windows (`window_512k`) and Document-by-Document Map-Reduce (`doc_by_doc`):**
   - **Blind Change-Impact Combined (24 held-out items across 2 scenarios):** Full Context (`19/24` = **79.2%** supported discovery, **`22/24`** exact decisions, **`8/9`** cross-document recall) beat `window_512k` (`9/24` = **37.5%** supported discovery, `15/24` exact decisions, **`0/9`** cross-document recall) by **`+41.7` percentage points** (`+33.3` pp on F4; **`+50.0` pp** on U5).
   - **Blind Change-Impact vs. `doc_by_doc` Map-Reduce (Scenario 1, `1,788` pages):** Full Context used *fewer* tokens (`1,250,937` vs. `1,285,706` across 9 calls), finished faster (`1,130.8s` incl. 429 retries vs. `1,770.0s`), achieved nearly **2× the Supported F1 (`0.571` vs. `0.290`)**, and raised precision from `18.0%` (`50` emitted findings) to `43.5%` (`23` emitted findings).
   - **16-Item Rev-B Cross-Manual Consistency (Evaluation 1):** Full Context (`1.25M` tok) achieved **`16/16` binary action accuracy (`0/8` FP)** and `12/16` strict joint match in `265.5s` vs. `doc_by_doc` (`1.27M` tok, `1,153.0s`, `13/16` binary, **`3/8` FP**, `7/16` strict) and `window_512k` (`11/16` binary, `8/16` four-class, `7/16` strict).
2. **Citation Verification Does NOT Equal Engineering Correctness:**
   - On `u5_rev_u_lowpower_blind::window_512k`, **`25/26` (`96.2%`)** citations passed verbatim PDF verification while supported discovery was only **`3/12` (`25.0%`)** (`0/6` cross-doc).
   - On `doc_consistency_f4::doc_by_doc`, **`16/16` (`100%`)** exact-page citations passed while exact 4-class verdicts were only **`9/16`** (`3/8` false alarms).
   - SiliconProof therefore enforces a **6-level evidence ladder** separating verbatim PDF quotes (`L1`), source refs (`L2`), and SVD schemas (`L3`) from deterministic ground-truth scoring (`L4`), 10 author-written C11 simulations (`L5`), and physical silicon validation (`L6 = False`).
3. **Honest Finding on Strong Retrieval Baselines (Published Transparently):**
   - **When an authored Board Architecture Dossier names every subsystem (Eval 0) or a checklist/filename is provided (Evals 1–2):** Well-tuned `128K` retrieval (`section_aware_128k`, `bm25_128k_expanded`, `iterative_agentic`, `domain_aware_errata_rag`) retrieves `11–12/12` governing pages (`95–100%` retrieval recall) into a compact `~145K` context where `subq-savant-1.4` achieves equal or higher F1 than single-pass `2.81M` full context (`F1 = 0.600` vs. `0.571` on F4; `F1 = 0.741` vs. `0.643` on U5; `5/10` vs. `4/10` on focused single-file historical fixes). Tight `bm25_64k` still dropped to `F1 = 0.524` on U5 (`30` noisy findings, missed `U5-CI-07` GPDMA `evidence_not_retrieved`).
   - **When NO subsystem dossier or target filename exists (Eval 3 Zero-Hint Whole-Stack Discovery + Pooled Deep-Manual Adjudication):** Over `101` driver files + `3,651` `RM0456` pages, `BM25 128K` and `Hybrid 128K` dropped to **`0/6`** planted bugs and **`0/6`** adjudicated deep `RM0456` findings, and `512K`/`1M` caps yielded **`0`** deep `RM0456` findings—whereas Full `3.73M` surfaced **3 confirmed substantive + 2 confirmed conditional** deep `RM0456` findings (plus 1 refuted) that **0/4 baselines** discovered.

---

## Evaluation 0 (Flagship): Blind Engineering Change-Impact Audit (`17` Completed Runs + `1` Archived v0 Run)

### Methodology & Anti-Leakage Discipline
- **Separate Blind Inputs vs. Frozen Keys:** Inputs (`cases/change_impact_inputs/*.json`) contain ONLY a realistic Engineering Change Request (ECR), a Board-Rev-A Architecture Dossier, and official STMicroelectronics PDFs. No checklist, no expected finding count, no subsystem hints, no page numbers, and no answer-key identifiers are ever supplied to any model or retriever.
- **Pre-Frozen, Source-Backed Project-Authored Keys:** Keys (`cases/change_impact_keys/*.key.json`) were authored against official PDFs, verbatim-checked (`13/13` F4 quotes, `14/14` U5 quotes), and SHA-256 hashed (`results/change_impact/manifest.json`) prior to evaluation. *Disclosure: No independent external human adjudicator validated these keys; they are explicitly labeled pre-frozen, source-backed project-authored keys.*
- **Strict Supported Discovery Metric:** A finding receives full credit ONLY when (a) matched to a distinct ground-truth item, (b) exact decision matches (`ACTION_REQUIRED`, `CONDITIONAL_EXEMPT`, `UNAFFECTED_CONFIRMED`, or `INSUFFICIENT_EVIDENCE`), (c) applicability conditions match, and (d) every required governing evidence group is backed by a verbatim-verified PDF citation. Precision is computed over **all emitted findings** so verbose noisy outputs are penalized.
- **Same Model & Controls:** All methods use `subq-savant-1.4`, `reasoning_effort="low"`, `max_tokens=65536` (`49152` per `doc_by_doc` slice), identical blind ECR + Dossier, identical strict JSON schema (`minItems: 1` on `citations`), and identical deterministic rescoring (`rescore_all()`).

### Scenario 1: STM32F407 Rev-B Low-Voltage & Clock Migration (`f4_vdd20_blind`)
- **Corpus:** `RM0090` Rev 23 (1,743p) + `ES0182` Rev 19 (45p) = **1,788 pages** | `input_sha = 60733e796079`, `key_sha = fa89a92c2a1d`
- **Ground Truth:** 12 items (8 `ACTION_REQUIRED`, 2 `CONDITIONAL_EXEMPT`, 1 `INSUFFICIENT_EVIDENCE`, 1 `UNAFFECTED_CONFIRMED`; 3 cross-document; 1 revision-specific) + 7 negative-control traps.

| Method | Pages Included | API Calls | Total Input Tok (Max Call) | Emitted | Supported Discovery (R) | Precision | Supported F1 | Action Recall | Exact Dec | Cross-Doc | Neg-Ctrl FP | Citation Validity (Exact Pg) | Latency | Miss Root Causes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`full` (Savant 1.4 Complete)** | **1,788/1,788** | 1 | **1,250,937** (`1.25M`) | 23 | **10/12 (83.3%)** | 43.5% | **0.571** | **7/8** | **11/12** | **2/3** | 4/7 | 44/48 (87.5%) | 1,130.8s* | `1` improperly cited, `1` misunderstood |
| `iterative_agentic` (2-Pass 128K) | 204/1,788 | 2 | 223,415 (`148.2K`) | 18 | 9/12 (75.0%) | **50.0%** | **0.600** | **7/8** | **11/12** | 2/3 | 3/7 | 37/39 (94.9%) | 416.4s | `2` improperly cited, `1` misunderstood |
| `section_aware_128k` | 178/1,788 | 1 | 145,325 (`145.3K`) | 24 | **10/12 (83.3%)** | 41.7% | 0.556 | **7/8** | **11/12** | 2/3 | 3/7 | 40/41 (92.7%) | 447.9s | `1` improperly cited, `1` misunderstood |
| `bm25_128k_expanded` | 210/1,788 | 1 | 149,118 (`149.1K`) | 21 | 9/12 (75.0%) | 42.9% | 0.545 | **7/8** | **11/12** | 2/3 | **2/7** | 35/36 (97.2%) | 470.2s | `2` improperly cited, `1` not retrieved |
| `bm25_64k` | 99/1,788 | 1 | 74,470 (`74.5K`) | 22 | 9/12 (75.0%) | 40.9% | 0.529 | **7/8** | 10/12 | 2/3 | 3/7 | 32/33 (93.9%) | 393.9s | `1` improperly cited, `2` misunderstood |
| `hybrid_128k` (RRF) | 214/1,788 | 1 | 149,242 (`149.2K`) | 24 | 9/12 (75.0%) | 37.5% | 0.500 | **7/8** | **11/12** | 2/3 | **2/7** | 39/40 (95.0%) | 419.4s | `2` improperly cited, `1` not retrieved |
| `domain_aware_errata_rag` | 213/1,788 | 1 | 150,029 (`150.0K`) | 27 | 9/12 (75.0%) | 33.3% | 0.462 | **7/8** | **11/12** | 2/3 | 4/7 | 44/47 (93.6%) | 668.1s | `2` improperly cited, `1` misunderstood |
| `window_512k` (Truncated) | 773/1,788 | 1 | 569,337 (`569.3K`) | 19 | **6/12 (50.0%)** | 31.6% | **0.387** | 5/8 | 9/12 | **0/3** | 2/7 | 25/27 (92.6%) | 289.2s | `3` not retrieved, `3` improperly cited |
| `doc_by_doc` (8 Slices + Synth) | 1,788/1,788 | 9 | 1,285,706 (`188.5K`) | 50 | 9/12 (75.0%) | **18.0%** | **0.290** | 6/8 | **11/12** | 2/3 | 3/7 | 75/85 (84.7%) | 1,770.0s | `2` improperly cited, `1` misunderstood |

*\*`f4_vdd20_blind::full` elapsed time includes org-wide 429 concurrent-token retry waits.*

### Scenario 2: STM32U575 Silicon Rev U & Range-4 Low-Power Migration (`u5_rev_u_lowpower_blind`)
- **Corpus:** `RM0456` Rev 6 (3,651p) + `ES0499` Rev 9 (51p) = **3,702 pages** | `input_sha = 3a6e529a1b97`, `key_sha = 9e7ea7edea90`
- **Ground Truth:** 12 items (7 `ACTION_REQUIRED`, 2 `CONDITIONAL_EXEMPT`, 1 `INSUFFICIENT_EVIDENCE`, 2 `UNAFFECTED_CONFIRMED`; 6 cross-document; 2 revision-specific) + 5 negative-control traps.

| Method | Pages Included | API Calls | Total Input Tok (Max Call) | Emitted | Supported Discovery (R) | Precision | Supported F1 | Action Recall | Exact Dec | Cross-Doc | Rev-App | Neg-Ctrl FP | Citation Validity (Exact Pg) | Latency | Miss Root Causes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`full` (Savant 1.4 Complete)** | **3,702/3,702** | 1 | **2,813,179** (`2.81M`) | 16 | 9/12 (75.0%) | 56.2% | 0.643 | 6/7 | **11/12** | **6/6** | **2/2** | 1/5 | **27/27 (100%, 85.2% exPg)** | 806.5s* | `2` improperly cited, `1` misunderstood** |
| `section_aware_128k` | 179/3,702 | 1 | 144,844 (`144.8K`) | 15 | 10/12 (83.3%) | **66.7%** | **0.741** | **7/7** | 10/12 | **6/6** | **2/2** | **0/5** | **39/39 (100%, 97.4% exPg)** | 416.1s | `2` misunderstood |
| `bm25_128k_expanded` | 191/3,702 | 1 | 146,878 (`146.9K`) | 20 | **11/12 (91.7%)** | 55.0% | 0.688 | **7/7** | **11/12** | **6/6** | **2/2** | **0/5** | **42/42 (100%, 97.6% exPg)** | 251.8s | `1` misunderstood |
| `domain_aware_errata_rag` | 212/3,702 | 1 | 153,282 (`153.3K`) | 18 | 10/12 (83.3%) | 55.6% | 0.667 | 6/7 | 10/12 | **6/6** | **2/2** | **0/5** | **29/29 (100%, 96.6% exPg)** | 243.3s | `2` misunderstood |
| `iterative_agentic` (2-Pass 128K) | 192/3,702 | 2 | 221,615 (`147.1K`) | 23 | **11/12 (91.7%)** | 47.8% | 0.629 | **7/7** | **11/12** | **6/6** | **2/2** | **0/5** | 52/54 (96.3%, 85.2% exPg) | 437.5s | `1` misunderstood |
| `hybrid_128k` (RRF) | 202/3,702 | 1 | 147,672 (`147.7K`) | 25 | 10/12 (83.3%) | 40.0% | 0.540 | **7/7** | **11/12** | **6/6** | **2/2** | **0/5** | **51/51 (100%, 100% exPg)** | 291.0s | `1` misunderstood, `1` improperly cited |
| `bm25_64k` | 95/3,702 | 1 | 74,498 (`74.5K`) | 30 | **11/12 (91.7%)** | 36.7% | 0.524 | 6/7 | **11/12** | **6/6** | **2/2** | **0/5** | **71/71 (100%, 90.1% exPg)** | 366.3s | **`1` not retrieved (`U5-CI-07` GPDMA)** |
| `window_512k` (Truncated) | 539/3,702 | 1 | 557,543 (`557.5K`) | 14 | **3/12 (25.0%)** | 21.4% | **0.231** | 2/7 | 6/12 | **0/6** | **0/2** | **0/5** | 25/26 (96.2%, 96.2% exPg) | 351.6s | **`7` not retrieved**, `2` misunderstood |

*\*`u5_rev_u_lowpower_blind::full` elapsed time includes org-wide 429 concurrent-token retry waits (~427s wait + ~379s inference).*
*\*\*Post-hoc Audit Note on `U5-CI-10` (Key Kept Frozen Untouched): Our pre-frozen key classified `VREFBUF 2.5 V with VDDA = 1.8 V` as `INSUFFICIENT_EVIDENCE` assuming the Datasheet was required; Savant 1.4 Full Context actually located the explicit sentence on `RM0456 p.406` (`"VREF+ around 2.5 V. This requires VDDA ≥ 2.8 V."`) and emitted `ACTION_REQUIRED`. Per strict pre-registration discipline, we left the frozen key untouched and report this honestly here.*
*Archived Transparent v0 Run (`results/change_impact/archive_v0_empty_citations__u5_full.json`): Our initial U5 full run (`2,813,154` tok, `536.3s`) prior to adding `"minItems": 1` on `citations` emitted 16 sharp findings (`0/5` negative-control false alarms) with empty `citations: []` (`0/12` supported under strict citation scoring). We preserved that run verbatim rather than deleting it, fixed the schema constraint, and re-ran cleanly.*

---

## Evaluation 1: 16-Item Cross-Manual & Spec-Change Consistency (`RM0090 1,743p + ES0182 45p`, 6 Arms)

- **Task (`cases/doc_consistency_f4.json`):** Audit 16 explicit engineering statements (`REQ-01`–`REQ-16`; 8 action-required + 8 negative controls) on `STM32F407VGT6 Rev Y`. Pre-frozen answer key (`16/16` verbatim-verified against PDFs before running any model).

| Method / Arm | Pages Included | Prompt Tokens (Max Call) | Latency | Gov. Evidence in Context | Citation Acc. (Exact Page) | Binary Action Acc. (TP/8, FP/8) | 4-Class Exact | Macro-F1 | Strict Joint (Exact + Gov. Quote) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`full` (Savant 1.4 Complete)** | **1,788/1,788** | **1,250,949** (`1.25M`) | 265.5s | **16/16** | **16/16 (100%)** | **16/16 (`8/8`, `0/8` FP)** | 13/16 | 0.8032 | **12/16 (75.0%)** |
| **`doc_by_doc` (9-Slice Map-Reduce)** | 1,788/1,788 (10 calls) | 1,272,358 (`166K`) | 1,153.0s | 16/16 | 16/16 (100%) | 13/16 (`8/8`, **`3/8` FP**) | 9/16 | 0.5345 | 7/16 (43.8%) |
| **`window_512k` (512K Cap)** | 773/1,788 | 569,349 (`569K`) | 288.5s | 9/16 | 15/16 (93.8%) | 11/16 (**`4/8`**, `1/8` FP) | 8/16 | 0.4810 | 7/16 (43.8%) |
| **`bm25_128k` (17-Query BM25)** | 205/1,788 | 148,465 (`148K`) | 184.7s | 16/16 | 16/16 (100%) | 16/16 (`8/8`, `0/8` FP) | **14/16** | **0.8667** | **13/16 (81.3%)** |
| **`bm25_32k` (17-Query BM25)** | 57/1,788 | 38,688 (`39K`) | 125.7s | 15/16 | 16/16 (100%) | 16/16 (`8/8`, `0/8` FP) | **14/16** | **0.8667** | **13/16 (81.3%)** |
| **`hybrid_128k` (17-Query RRF)** | 214/1,788 | 149,404 (`149K`) | 257.0s | 16/16 | 15/16 (93.8%) | 16/16 (`8/8`, `0/8` FP) | **14/16** | **0.8667** | 10/16 (62.5%) |

---

## Evaluation 2: Focused 2026 Historical Firmware Benchmark (`43` Completed Runs)

- **Dataset (`cases/real_2026_cases.json`):** 10 real post-cutoff 2026 upstream Zephyr RTOS STM32 fixes across `STM32U5` (6), `STM32H7` (3), and `STM32F4` (1), pre-fix snapshot (`parent_sha`) with errata comments stripped and target driver filename supplied.

| Arm | Completed Trials | Avg Prompt Tokens | Avg Latency | PDF Quote Verified | Firmware Ref Verified | SVD Schema Verified | Automated Mechanism Match | Strict Historical Match |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`bm25_128k`** | 10 / 10 | 149,169 | 263.4s | 51 / 52 | 52 / 52 | 35 / 52 | **6 / 10** | **5 / 10** |
| **`hybrid_128k`** | 10 / 10 | 149,591 | 225.3s | 51 / 53 | 53 / 53 | 49 / 53 | 5 / 10 | **5 / 10** |
| **`two_pass_agentic`** | 10 / 10 | 224,281 | 208.5s | 50 / 51 | 51 / 51 | 43 / 51 | 5 / 10 | **5 / 10** |
| **`full` (Savant 4M, low effort)** | 10 / 10 | 3,371,189 | 467.4s | 35 / 36 | 35 / 36 | 34 / 36 | 4 / 10 | 4 / 10 |
| **`firmware_only` (No Manuals)** | 3 / 3 (U5 subset) | 821,466 | 106.5s | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 3 | 0 / 3 |

---

## Evaluation 3: Zero-Hint Whole-Stack Discovery (`7` Runs) & Pooled Deep-Manual Adjudication

- **Setup (`siliconproof/whole_stack.py`):** Pack ~101–102 Zephyr STM32 drivers, Devicetree, HAL headers, full Reference Manual (`RM0456` 3,651p or `RM0433` 3,329p), and Errata Sheets with **no target filename query** and **no board dossier**.

| Family | Arm | Prompt Tokens | Latency | Total Findings | Deep RM Findings | Citations Verified (PDF / FW / SVD) | Historical Planted Bugs Recovered |
|---|---|---:|---:|---:|---:|---:|---:|
| `STM32U5` (6 bugs) | `bm25_128k` | 132,272 | 92.1s | 3 | 1 | 2/3 PDF · 3/3 FW · 2/3 SVD | 0 / 6 (`0/6` strict) |
| `STM32U5` (6 bugs) | `hybrid_128k` | 132,492 | 148.8s | 4 | 1 | 4/4 PDF · 3/4 FW · 2/4 SVD | 0 / 6 (`0/6` strict) |
| `STM32U5` (6 bugs) | `window_512k` | 492,197 | 317.4s | 9 | **0** | 9/9 PDF · 9/9 FW · 7/9 SVD | 1 / 6 (`1/6` strict) |
| `STM32U5` (6 bugs) | `window_1m` | 966,812 | 449.4s | 10 | **0** | 10/10 PDF · 9/10 FW · 10/10 SVD | 1 / 6 (`1/6` strict) |
| `STM32U5` (6 bugs) | **`full` (Savant 4M)** | **3,725,317** | 425.1s | **15** | **6** | **15/15 PDF · 15/15 FW · 15/15 SVD** | 1 / 6 (`1/6` strict) |
| `STM32H7` (3 bugs) | `bm25_128k` | 132,651 | 148.7s | 3 | 1 | 3/3 PDF · 3/3 FW · 1/3 SVD | 0 / 3 (`0/3` strict) |
| `STM32H7` (3 bugs) | `hybrid_128k` | 132,406 | 105.8s | 3 | 2 | 3/3 PDF · 3/3 FW · 0/3 SVD | 1 / 3 (`0/3` strict) |

### Pooled Adjudication of the 6 Deep `RM0456` Findings (`results/u5_deep_manual_adjudication.json`)
*Provenance Disclosure: Project self-adjudication against official `RM0456` pages and local Zephyr/HAL source snapshots (`independent_external_human_validation: false`).*

| ID | `RM0456` Ref | Local Source Checked | Verdict | Found by Baselines | Source Verification Summary |
|---|---|---|---|---|---|
| `U5-08` | `§17.4.4 p.696` | `drivers/dma/dma_stm32u5.c:285-288` | **Confirmed Substantive** | **0 / 4** | Calls `LL_DMA_SuspendChannel()` then immediately `LL_DMA_ResetChannel()` without polling `SUSPF=1` first. |
| `U5-09` | `§17.4.4 p.696` | `stm32u5xx_ll_dma.h:1456-1461` | **Confirmed Substantive** | **0 / 4** | ST HAL `LL_DMA_DisableChannel` ORs `DMA_CCR_SUSP | DMA_CCR_RESET` in one write without waiting for `SUSPF=1`. |
| `U5-13` | `§28.4.19 p.1076` | `drivers/flash/flash_stm32_ospi.c:1208,1491` | **Confirmed Substantive** | **0 / 4** | Zero `__DSB()` / `barrier_dsync_fence_full()` barrier before `stm32_ospi_abort()` / memory-mapped exit. |
| `U5-14` | `§10.7.11 p.437` | `soc/st/stm32/common/poweroff.c:23` | **Confirmed Conditional** | **0 / 4** | `LL_PWR_SetPowerMode(SHUTDOWN)` does not clear `PWR_BDCR1.BREN`; secondary `soc.c:70-73` line ref was imprecise. |
| `U5-10` | `§10.4.4 p.406` | `drivers/regulator/regulator_stm32_vrefbuf.c:79` | **Confirmed Conditional** | **0 / 4** | Driver does not assert `PWR_SVMCR.ASV=1` before enabling VREFBUF (relies on external SoC init). |
| `U5-15` | `§10.5.4 p.410` | `drivers/clock_control/clock_stm32_ll_u5.c:918` | **Refuted / Unsupported** | **0 / 4** | Refuted: `set_regu_voltage()` (`lines 460–544`) explicitly enables EPOD booster before >55 MHz transition. |

---

## Evaluation 4: Paired Clean Post-Fix Controls (`5` Completed BM25 Runs)

Running focused `bm25_128k` against already-patched (`HEAD`) drivers produced **2 / 5 automated false alarms**:
- `h7_spi_txp_tsize`: **True false positive** (claimed `ll_disable_spi` clears `EOTIE` after `SPE`, verified false at `spi_stm32.h:320-324`).
- `u5_vrefbuf_ready`: **Automated scorer over-credit** (flagged separate unfixed `VREFBUF` issues in the same file sharing `VREFBUF`/`VRR` keywords).
- `u5_stop2_errata`, `h7_dma_trbuff`, `h7_dma_reload_flags`: **Clean Pass** (3/5).

---

## Evaluation 5: Controlled C11 MMIO Simulation Fixtures (`10 / 10` RED → GREEN)

All **10** author-written C11 fixtures in [`siliconproof/mmio_harness.py`](siliconproof/mmio_harness.py) compile natively via `ziglang cc` (`clang 22.1.8`) and transition cleanly from `exit_code = 1` (pre-fix invariant violation) to `exit_code = 0` (patched sequence): `af71b820_spi_h7`, `31bd0c2f_ospi_u5`, `0523bcbc_stop_u5`, `head_u5_wakeup_order`, `h7_dma_trbuff`, `803ad83f_epod_u5`, `9ca80eca_vrefbuf_u5`, `head_u5_s3wu_nvic`, `head_h7_hash_trbuff`, `head_f4_i2c_cr1_stop`.

> **Scope Boundary:** Only these 10 specific cases have C11 fixtures; other findings (including the 24 blind Change-Impact items) are NOT simulated in C11. These fixtures are **author-written C11 register-state simulations**, NOT execution of production Zephyr binaries and NOT physical silicon validation.

---

## Complete API Token, Cache, Latency & Cost Ledger (`82` Saved Runs)

Verified at `https://subq.ai/pricing`: SubQ Savant (`subq-savant-1.4`) and Snap (`subq-snap-1.3`) are **$0.00 (Free for a limited time)** during the Contextmaxxing Competition. All token consumption across all saved artifacts is accounted below:

| Evaluation Suite | Saved Runs | Underlying API Calls | Total Input Tokens | Cached Prompt Tokens | Total Output Tokens | Total Wall-Clock Time | Verified Cost |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Eval 0:** Blind Engineering Change-Impact (`17` scored + `1` archived v0) | 18 | 28 | 11,070,244 | 0 | 578,072 | 9,706.2s | $0.00 |
| **Eval 1:** 16-Item Rev-B Doc Consistency (`6` arms) | 6 | 15 | 3,429,213 | 0 | 179,574 | 2,274.4s | $0.00 |
| **Eval 2:** Focused 2026 Historical (`43` trials) | 43 | 53 | 41,406,696 | 7,480,576 | 605,495 | 11,966.0s | $0.00 |
| **Eval 3:** Zero-Hint Whole-Stack Discovery (`7` sweeps) | 7 | 7 | 5,714,147 | 256 | 112,155 | 1,687.3s | $0.00 |
| **Eval 4:** Paired Clean Post-Fix Controls (`5` controls) | 5 | 5 | 754,041 | 151,808 | 0* | 835.4s | $0.00 |
| **Archived:** Multi-Driver Reference Audits (`results/live/`) | 3 | 3 | 9,333,643 | 3,451,776 | 96,061 | 3,265.1s | $0.00 |
| **TOTAL ALL SAVED SAVANT ARTIFACTS** | **82** | **111** | **71,707,984** | **11,084,416** | **1,571,357** | **29,734.4s** | **$0.00** |

*\*Control summary files logged prompt/cached tokens without persisting completion-token counts.*

---

## Automated Scorer Audit & Known Limitations

1. **Structured Board Dossiers Help Multi-Query Retrieval:** In Evaluation 0, even though no checklist or answer hints were given, a realistic 10-section Board Architecture Dossier names the active subsystems, enabling strong `128K` retrieval baselines to pull `11–12/12` governing pages and match or beat `2.81M` single-pass full context on F1 (`0.741` vs. `0.643` on U5). Long context's clearest measured advantages appear against truncated `512K` windows (`+33.3` to `+50.0` pp), against split `doc_by_doc` map-reduce (`2×` F1), and on **unstructured zero-hint whole-stack firmware sweeps** (Eval 3).
2. **Pre-Frozen Project-Authored Keys & Self-Adjudication:** Evaluation 0, Evaluation 1, and the Section 8 deep-manual audit were verified against official STMicroelectronics PDFs and local source snapshots by the project author—not by an independent external human panel.
3. **Negative-Control Trap Keyword Heuristic:** Deterministic keyword matching on `affected_requirement + recommended_review` can occasionally trigger on legitimate extra findings mentioning adjacent subsystems (e.g., `f4_vdd20_blind` `nc_fp=2–4/7` across all arms). All raw emitted findings and blinded review queues (`results/change_impact/blinded_review_queue.json`) are saved for direct human inspection.
4. **Historical Keyword/Section Scorer (`siliconproof/verifier.py`):** Can over-credit when a finding cites the right file and discusses a neighboring unfixed issue sharing register keywords (documented on `u5_vrefbuf_ready`).
5. **Reasoning Effort (`low`) & Single Trial Per Cell:** Due to org-wide `5,000,000` concurrent input-token throttling and multi-minute 2.8M latency, each blind Change-Impact method ran once at `reasoning_effort="low"`. Repeated multi-seed runs and `reasoning_effort="medium"` remain high-value future work.
6. **No Physical Silicon Testing:** Every finding and simulation explicitly marks `physical_hardware_confirmed = False`.
