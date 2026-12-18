# SiliconProof — Complete Benchmark Results, Token Ledger & Verification Audit

All metrics below are computed deterministically from saved JSON artifacts under [`results/`](results/) with **zero LLM judge**. Every experiment—including retrieval wins on smaller suites, pre-audit (`v2.0`) vs. post-audit (`v2.1`) deltas, negative-control false alarms, and an archived empty-citation v0 run—is reported transparently.

> **Corpus Size vs. Single-Request Context (Explicit Distinction):**
> Our three-family official STMicroelectronics documentation corpus spans **9,751 pages** across **15 PDFs** (`RM0456` 3,651p, `RM0433` 3,329p, `RM0090` 1,743p, `DS13737` 346p, `DS8626` 206p, `ES0392` 75p, `AN2867` 60p, `ES0499` 51p, `AN4488` 50p, `ES0491` 47p, `AN5373` 47p, `ES0182` 45p, `AN4031` 38p, `AN4365` 35p, `AN5652` 28p). We never send all three families in one call; the **largest single Savant request** is **`3,702` manual pages + 101 drivers (`3,725,317` input tokens)** for whole-stack firmware auditing, and **`4,183` manual pages (`3,138,004`–`3,144,131` input tokens)** for the 6-PDF blind STM32U5 Change-Impact V2 audit.

---

## Executive Scientific Summary (Scale Crossover & Multi-Document Discovery)

1. **V2 Unstructured 6-PDF Blind Discovery (`14` Methods × `2` Scenarios = `28` Runs across `6,325` Pages):**
   - Unlike structured V1 dossiers that named peripherals under section headings, V2 supplies **only realistic unstructured BOM CSV, Pinmux table, C source, linker scripts, and raw ECOs** plus **6 independent PDFs per family** (`RM + DS + ES + ANs`), where **20 of 21 items genuinely require combining 2–3 distinct ST PDFs**.
   - **On `4,183` pages (`u5_multidoc_unstructured`, `3.14M` tokens), Full Context decisively beats all 10 retrieval & truncated baselines:**
     - **`full_audited`** (2-pass KV-cached with `3.14M` cached prefix + mechanical `pypdfium2` verification gate): **`7 / 11` (`63.6%`) supported discovery**, **`63.6%` precision**, **`0.6364` F1**, **`0 / 4` negative-control false alarms**, and **`70 / 70` (`100.0%`) exact-page verbatim citations**.
     - **`full_consolidated`** (single-pass `3.14M` consolidated prompt + quote gate): **`6 / 11` (`54.5%`)**, **`54.5%` precision**, **`0.5455` F1**, **`63 / 63` (`100%`) valid citations**, **`0 / 4` NC-FP**.
     - **`full`** (`low` effort single-pass): **`6 / 11` (`54.5%`)**, **`50.0%` precision**, **`0.5217` F1**, **`31 / 31` (`100%`) valid citations**, **`0 / 4` NC-FP**.
     - **Strongest retrieval baselines on identical prompt & quote-gate rules (`V2-B`) and original prompt (`V2-A`):** `section_aware_v2` reached `4/11` (`0.4000` F1); `bm25_128k_expanded` reached `5/11` (`0.2941` F1, `21.7%` precision); `bm25_128k_v2` `3/11` (`0.3158` F1); `iterative_agentic` (`v1`/`v2`) `3/11` (`0.2143`–`0.2609` F1); and `window_512k` **`0/11` (`0.0%`)**.
     - **`full_audited` delivers a `+23.6` F1-point (`+59%` relative) lead over the highest-F1 retrieval baseline (`0.6364` vs. `0.4000`) and `+18.1` to `+63.6` percentage points higher supported recall (`63.6%` vs. `45.5%` best retrieval / `0.0%` 512K).**
   - **Flagship Unretrieved Example (`U5M-03`, OCTOSPI1 `40 MHz` SDR in Range 4 with `DQSE=0`):**
     - **`0 / 10` non-full baselines** across `V2-A` and `V2-B` recovered the full chain (`evidence_not_retrieved`: `9/10` missed `DS13737 p.286` Range 4 `24 MHz` speed cap; `bm25_64k` missed `ES0499 p.19`). Meanwhile **`full`**, **`full_consolidated`**, and **`full_audited`** all linked **all 3 official PDFs** (`ES0499 p.19` + `RM0456 p.1068/1098` + `DS13737 p.286/287`) verbatim. Independently corroborated in upstream `zephyrproject-rtos/zephyr` (`drivers/flash/flash_stm32_ospi.c:1049-1102`) + verified in `STM32U575.svd` (`0x420D1580`) + controlled C11 probe `u5m03_octospi_range4_dqse` (`RED -> GREEN`).
   - **Honest Scale Crossover (`2,142p` STM32F4 vs. `4,183p` STM32U5):**
     - On the smaller `2,142`-page `f4_multidoc_unstructured` corpus, `128K` retrieval covers ~`10%` of pages per pass: `iterative_agentic` v1 reached `7/10` (`0.4828` F1, `0/5` NC-FP) ahead of `full` (`6/10`, `0.4286` F1) and `bm25_128k_v2` (`5/10`, `0.4545` F1, `1/5` NC-FP). Once the multi-document packet doubled to **`4,183` pages** (`u5_multidoc_unstructured`), retrieval hit an `evidence_not_retrieved` ceiling (`27–45%` recall) while Full Context scaled cleanly (`63.6%` recall / `0.6364` F1 / `0/4` NC-FP).
2. **Citation Verification Does NOT Equal Engineering Correctness:**
   - Truncated `window_512k` scored **`53 / 55` (`96.4%`)** valid verbatim PDF quotes on V2 while recovering **`0 / 21` (`0.0%`)** supported discoveries. SiliconProof enforces a strict **6-level evidence ladder (`L1`–`L6`)** separating textual grounding from causal correctness, C11 fixtures (`11/11`), and physical silicon (`Not Tested`).

---

## Evaluation 0B (Flagship V2): Unstructured 6-PDF Blind Change-Impact (`28` Runs across `14` Methods)

### Methodology & Symmetric Alternate-Page Audit (`v2.0` Pre-Audit vs. `v2.1` Uniform Audit)
- **Zero-Structure Blind Inputs (`cases/change_impact_inputs/*multidoc_unstructured_input.json`):** Models receive ONLY raw ECO + BOM CSV + netlist excerpt + linker script + C snippets + 6 complete official ST PDFs (`RM + DS + ES + ANs`). Zero subsystem headings, checklists, or hints.
- **`V2-A` vs. `V2-B` Experimental Arms:** `V2-B` applies an identical `SYSTEM_PROMPT_V2` (topic consolidation across RM/DS/ES/AN, `>=25`-char contiguous quotes with zero `...`) + deterministic `pypdfium2` zero-verified-quote drop filter (`ClauseWake`/`DriftRead`-style precision gate) to **both** Full Context (`full_consolidated`, 2-pass KV-cached `full_audited`) **and** the strongest retrieval baselines (`bm25_128k_v2`, `iterative_agentic_v2`, `section_aware_v2`).
- **`v2.1` Symmetric Official Alternate-Page Audit:** Verbatim-verified equivalent ST tables added uniformly across all runs (`F4M-05`: `DS8626 p.111` Table 40; `F4M-08`: `DS8626 p.130` Table 58; `F4M-09`: `AN2867 p.51` §7.4; `U5M-01`: `DS13737 p.34`; `U5M-08`: `DS13737 p.41, 54, 56` Table 12/14; `U5M-09`: `AN2867 p.12`; `U5M-11`: `DS13737 p.156` Table 32). Wrong-subfamily pages (e.g., STM32F42x `RM0090 p.154/164`) remain rejected.

### V2 Scenario A: `u5_multidoc_unstructured` (**`4,183` pages / `6` PDFs / `3.14M` tokens**, `11` items + `4` traps)

| Method | Group | Total Tok (Cached) | Supported (R) | Prec | adjP | F1 | Exact Dec | NC-FP | Cit Valid | Latency | Miss Causes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`full_audited`** (2-Pass KV) | V2-B Full | **6,282,135** (`3,137,920`) | **7/11 (63.6%)** | **63.6%** | **63.6%** | **0.6364** | 9/11 | **0/4** | **70/70 (100%)** | 744.0s | `2` cross-doc, `2` misunderstood |
| **`full_consolidated`** | V2-B Full | **3,138,004** (`3,137,920`) | **6/11 (54.5%)** | 54.5% | 54.5% | 0.5455 | 9/11 | **0/4** | **63/63 (100%)** | 804.0s | `3` cross-doc, `2` misunderstood |
| **`full` (`low`)** | V2-A Full | **3,137,796** (`0`) | **6/11 (54.5%)** | 50.0% | 50.0% | 0.5217 | 10/11 | **0/4** | **31/31 (100%)** | 442.6s | `4` cross-doc, `1` misunderstood |
| **`full_medium`** | V2-A Full | **3,137,796** (`0`) | **6/11 (54.5%)** | 25.0% | 40.0% | 0.3429 | **11/11** | **0/4** | 75/77 (97.4%) | 985.8s | `4` cross-doc, `1` imp. cited |
| `section_aware_v2` | V2-B Retr | 146,061 (`0`) | 4/11 (36.4%) | 44.4% | 44.4% | 0.4000 | 9/11 | **0/4** | 29/29 (100%) | 286.9s | `5` not retr, `1` misunderst., `1` CD |
| `bm25_128k_v2` | V2-B Retr | 146,921 (`146,816`) | 3/11 (27.3%) | 37.5% | 37.5% | 0.3158 | 8/11 | **0/4** | 38/38 (100%) | 350.3s | `4` not retr, `2` CD, `2` misunderst. |
| `section_aware_128k` | V2-A Retr | 145,853 (`0`) | 4/11 (36.4%) | 26.7% | 28.6% | 0.3077 | 10/11 | **0/4** | 33/35 (94.3%) | 389.8s | `5` not retr, `2` cross-doc |
| `bm25_128k_expanded` | V2-A Retr | 146,713 (`0`) | 5/11 (45.5%) | 21.7% | 25.0% | 0.2941 | 10/11 | **0/4** | 66/69 (95.7%) | 463.1s | `4` not retr, `2` cross-doc |
| `iterative_agentic_v2` | V2-B Retr | 221,633 (`0`) | 3/11 (27.3%) | 25.0% | 27.3% | 0.2609 | 8/11 | **0/4** | 46/46 (100%) | 442.8s | `4` not retr, `2` CD, `2` misunderst. |
| `domain_aware_errata_rag` | V2-A Retr | 152,961 (`0`) | 4/11 (36.4%) | 19.1% | 22.2% | 0.2500 | 10/11 | **0/4** | 59/60 (98.3%) | 560.6s | `4` not retr, `3` cross-doc |
| `hybrid_128k` | V2-A Retr | 146,214 (`0`) | 4/11 (36.4%) | 15.4% | 19.1% | 0.2162 | 10/11 | **0/4** | 61/63 (96.8%) | 549.7s | `4` not retr, `2` CD, `1` misunderst. |
| `iterative_agentic` | V2-A Retr | 220,977 (`74,240`) | 3/11 (27.3%) | 17.6% | 20.0% | 0.2143 | **11/11** | **0/4** | 45/47 (95.7%) | 313.9s | `3` not retr, `5` cross-doc |
| `bm25_64k` | V2-A Retr | 74,018 (`0`) | 3/11 (27.3%) | 16.7% | 18.8% | 0.2069 | 9/11 | **0/4** | 37/38 (97.4%) | 231.8s | `5` not retr, `3` cross-doc |
| `window_512k` | Trunc | 557,820 (`0`) | **0/11 (0.0%)** | 0.0% | 0.0% | **0.0000** | 7/11 | **0/4** | 21/22 (95.5%) | 189.6s | **`11` not retrieved** |

### V2 Scenario B: `f4_multidoc_unstructured` (**`2,142` pages / `6` PDFs / `1.48M` tokens**, `10` items + `5` traps)

| Method | Group | Total Tok (Cached) | Supported (R) | Prec | adjP | F1 | Exact Dec | NC-FP | Cit Valid | Latency | Miss Causes |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| `iterative_agentic` | V2-A Retr | 227,038 (`0`) | **7/10 (70.0%)** | 36.8% | **50.0%** | **0.4828** | **10/10** | **0/5** | 58/59 (98.3%) | 414.8s | `2` not retr, `1` cross-doc |
| `bm25_128k_v2` | V2-B Retr | 150,935 (`150,912`) | 5/10 (50.0%) | **41.7%** | **50.0%** | 0.4545 | 8/10 | **1/5** | 26/26 (100%) | 451.1s | `4` not retr, `1` cross-doc |
| `iterative_agentic_v2` | V2-B Retr | 225,909 (`0`) | 5/10 (50.0%) | 38.5% | 45.5% | 0.4348 | 7/10 | **1/5** | 84/84 (100%) | 570.5s | `3` not retr, `2` misunderstood |
| **`full` (`low`)** | V2-A Full | **1,475,379** (`0`) | 6/10 (60.0%) | 33.3% | **50.0%** | 0.4286 | 9/10 | **0/5** | 49/53 (92.5%) | 431.5s | `3` cross-doc, `1` misunderstood |
| **`full_audited`** (2-Pass KV) | V2-B Full | **2,958,519** (`2,688`) | 5/10 (50.0%) | 35.7% | **50.0%** | 0.4167 | 9/10 | **0/5** | **49/49 (100%)** | 214.7s | `3` cross-doc, `1` misunderst., `1` IC |
| `full_consolidated` | V2-B Full | **1,475,587** (`2,688`) | 4/10 (40.0%) | 28.6% | 40.0% | 0.3333 | 9/10 | **0/5** | 36/36 (100%) | 447.2s | `4` cross-doc, `1` misunderst., `1` IC |
| `full_medium` | V2-A Full | **1,475,379** (`0`) | 5/10 (50.0%) | 25.0% | 38.5% | 0.3333 | **10/10** | **0/5** | 52/54 (96.3%) | 649.2s | `4` cross-doc, `1` imp. cited |
| `bm25_128k_expanded` | V2-A Retr | 150,727 (`0`) | 4/10 (40.0%) | 28.6% | 33.3% | 0.3333 | 8/10 | **1/5** | 36/37 (97.3%) | 474.4s | `4` not retr, `2` cross-doc |
| `bm25_64k` | V2-A Retr | 75,765 (`0`) | 4/10 (40.0%) | 21.1% | 26.7% | 0.2759 | 9/10 | **0/5** | 41/43 (95.3%) | 314.5s | `3` not retr, `3` cross-doc |
| `hybrid_128k` | V2-A Retr | 151,389 (`0`) | 4/10 (40.0%) | 18.2% | 23.5% | 0.2500 | 8/10 | **1/5** | 49/54 (90.7%) | 408.1s | `5` not retr, `1` cross-doc |
| `section_aware_v2` | V2-B Retr | 145,099 (`0`) | 3/10 (30.0%) | 21.4% | 27.3% | 0.2500 | 9/10 | **1/5** | 52/52 (100%) | 774.0s | `5` not retr, `2` cross-doc |
| `domain_aware_errata_rag` | V2-A Retr | 151,784 (`0`) | 3/10 (30.0%) | 14.3% | 23.1% | 0.1935 | 9/10 | **0/5** | **51/51 (100%)** | 448.0s | `4` not retr, `3` cross-doc |
| `section_aware_128k` | V2-A Retr | 144,891 (`0`) | 2/10 (20.0%) | 10.0% | 14.3% | 0.1333 | 9/10 | **0/5** | 38/45 (84.4%) | 329.9s | `5` not retr, `2` cross-doc, `1` IC |
| `window_512k` | Trunc | 569,765 (`0`) | **0/10 (0.0%)** | 0.0% | 0.0% | **0.0000** | 6/10 | **0/5** | 32/33 (97.0%) | 233.6s | **`10` not retrieved** |

---

## Evaluation 0A (V1 Dossier Suite): Structured Blind Change-Impact (`17` Runs, Uniform Scorer)

Note: Under `change_impact_v2_multidoc`, V1 negative-control traps were tightened from loose single keywords (`"vbat"`, `"spi"`, `"36 mhz"`) to compound false-claim traps (`AND`-of-ORs), eliminating false-positive over-flagging (`0/7` F4 and `0/5` U5 across all 17 V1 runs).

### V1 Scenario 1: `f4_vdd20_blind` (`RM0090 1,743p + ES0182 45p`, `1,788p`, 12 items + 7 traps)

| Method | Total Tok (Max Call) | Emitted | Supported (R) | Prec | adjP | F1 | Exact Dec | Cross-Doc | NC-FP | Cit Valid | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`full` (Savant 1.4)** | **1,250,937** (`1.25M`) | 23 | **10/12 (83.3%)** | 43.5% | **62.5%** | 0.571 | **11/12** | **2/3** | **0/7** | 44/48 | 1,130.8s* |
| `iterative_agentic` | 223,415 (`148.2K`) | 18 | 9/12 (75.0%) | **50.0%** | 60.0% | **0.600** | **11/12** | **2/3** | **0/7** | 37/39 | 416.4s |
| `section_aware_128k` | 145,325 (`145.3K`) | 24 | **10/12 (83.3%)** | 41.7% | 55.6% | 0.556 | **11/12** | **2/3** | **0/7** | 40/41 | 447.9s |
| `bm25_128k_expanded` | 149,118 (`149.1K`) | 21 | 9/12 (75.0%) | 42.9% | 52.9% | 0.545 | **11/12** | **2/3** | **0/7** | 35/36 | 470.2s |
| `bm25_64k` | 74,470 (`74.5K`) | 22 | 9/12 (75.0%) | 40.9% | 56.2% | 0.529 | 10/12 | **2/3** | **0/7** | 32/33 | 393.9s |
| `hybrid_128k` | 149,242 (`149.2K`) | 24 | 9/12 (75.0%) | 37.5% | 45.0% | 0.500 | **11/12** | **2/3** | **0/7** | 39/40 | 419.4s |
| `domain_aware_errata_rag` | 150,029 (`150.0K`) | 27 | 9/12 (75.0%) | 33.3% | 47.4% | 0.462 | **11/12** | **2/3** | **0/7** | 44/47 | 668.1s |
| `window_512k` | 569,337 (`569.3K`) | 19 | **6/12 (50.0%)** | 31.6% | 40.0% | 0.387 | 9/12 | **0/3** | **0/7** | 25/27 | 289.2s |
| `doc_by_doc` (9 calls) | 1,285,706 (`188.5K`) | 50 | 9/12 (75.0%) | 18.0% | 30.0% | 0.290 | **11/12** | **2/3** | **0/7** | 75/85 | 1,770.0s |

### V1 Scenario 2: `u5_rev_u_lowpower_blind` (`RM0456 3,651p + ES0499 51p`, `3,702p`, 12 items + 5 traps)

| Method | Total Tok (Max Call) | Emitted | Supported (R) | Prec | adjP | F1 | Exact Dec | Cross-Doc | Rev-App | NC-FP | Cit Valid | Latency |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **`full` (Savant 1.4)** | **2,813,179** (`2.81M`) | 16 | 9/12 (75.0%) | 56.2% | 60.0% | 0.643 | **11/12** | **6/6** | **2/2** | **0/5** | **27/27 (100%)** | 806.5s* |
| `section_aware_128k` | 144,844 (`144.8K`) | 15 | 10/12 (83.3%) | **66.7%** | **71.4%** | **0.741** | 10/12 | **6/6** | **2/2** | **0/5** | **39/39 (100%)** | 416.1s |
| `bm25_128k_expanded` | 146,878 (`146.9K`) | 20 | **11/12 (91.7%)** | 55.0% | 64.7% | 0.688 | **11/12** | **6/6** | **2/2** | **0/5** | **42/42 (100%)** | 251.8s |
| `domain_aware_errata_rag` | 153,282 (`153.3K`) | 18 | 10/12 (83.3%) | 55.6% | 58.8% | 0.667 | 10/12 | **6/6** | **2/2** | **0/5** | **29/29 (100%)** | 243.3s |
| `iterative_agentic` | 221,615 (`147.1K`) | 23 | **11/12 (91.7%)** | 47.8% | 55.0% | 0.629 | **11/12** | **6/6** | **2/2** | **0/5** | 52/54 (96.3%) | 437.5s |
| `hybrid_128k` | 147,672 (`147.7K`) | 25 | 10/12 (83.3%) | 40.0% | 58.8% | 0.540 | **11/12** | **6/6** | **2/2** | **0/5** | **51/51 (100%)** | 291.0s |
| `bm25_64k` | 74,498 (`74.5K`) | 30 | **11/12 (91.7%)** | 36.7% | 52.4% | 0.524 | **11/12** | **6/6** | **2/2** | **0/5** | **71/71 (100%)** | 366.3s |
| `window_512k` | 557,543 (`557.5K`) | 14 | **3/12 (25.0%)** | 21.4% | 27.3% | **0.231** | 6/12 | **0/6** | **0/2** | **0/5** | 25/26 (96.2%) | 351.6s |

*\*Includes org-wide 429 retry waits; `archive_v0_empty_citations__u5_full.json` (schema v0) is preserved transparently.*

---

## Supplementary Evaluations (Eval 1–5 + Upstream ST HAL & Zephyr Corroboration)

- **Evaluation 1 (`16`-Item Rev-B Doc Consistency, `6` Arms):** Full `1.25M` hit `16/16` binary accuracy (`0/8` FP) and `12/16` strict joint vs. `doc_by_doc` (`13/16` binary, `3/8` FP, `7/16` strict, 4.3× slower) and `window_512k` (`11/16` binary, `7/16` strict); 17-query `BM25` reached `13/16` strict.
- **Evaluation 2 (Focused 2026 Historical Fixes, `43` Trials):** When driver filename is given upfront, `128K` retrieval reached `5/10` strict vs. `4/10` `full` (`low` effort) and `0/3` `firmware_only`.
- **Evaluation 3 (`7` Zero-Hint Whole-Stack Sweeps) + Independent Upstream Validation (`results/u5_deep_manual_adjudication.json`):** Over `101` drivers + `3,651` `RM0456` pages, `BM25 128K`, `Hybrid 128K`, `512K`, and `1M` caps yielded **`0 / 6`** adjudicated deep `RM0456` findings, whereas Full `3.73M` surfaced **3 confirmed substantive + 2 confirmed conditional + 1 refuted**. **`U5-08`/`U5-09`** (`GPDMA SUSPF` polling) and **`U5-10`** (`VREFBUF ASV`) are independently corroborated in public `STMicroelectronics/stm32u5xx-hal-driver` (`Src/stm32u5xx_hal_dma.c:622-654`, `Src/stm32u5xx_hal_pwr_ex.c:1279-1281`) and `zephyrproject-rtos/zephyr` (`drivers/dma/dma_stm32u5.c:988-1003`, `adc_stm32.c:2606`).
- **Evaluation 4 (`5` Clean Controls):** `bm25_128k` triggered `2/5` automated false alarms (`h7_spi_txp_tsize` true FP; `u5_vrefbuf_ready` keyword over-credit).
- **Evaluation 5 (`11 / 11` Controlled C11 MMIO Fixtures RED → GREEN):** Author-written C11 fixtures compiled via `ziglang cc` (`clang 22.1.8`), now including **`u5m03_octospi_range4_dqse`** (`PWR_VOSR` Range 4 `24 MHz` + `OCTOSPI1_WCCR.DQSE`). *Explicit scope: author-written C11 simulations ONLY; not production firmware binaries or physical silicon tests.*

---

## Public Competition Landscape Comparison (Verified Competitor READMEs, Dec 18, 2026)

| Project | Domain & Context Scale | Reported Long-Context vs. Baseline | Ground-Truth Basis | Interactive & Verification Artifacts |
|---|---|---|---|---|
| **Faultline** | Cloud incident traces (`3.04M` tok/trial) | `24/25` faults, `0/30` RH vs `0–1/5` RAG (`432/432` cites) | Author-seeded incident faults | RCA graph + citation resolver |
| **ClauseWake** | Procurement contract (`856p` PDF) | `10/10` vs `7/10` BM25/Hybrid, `5/10` dense | Pre-seeded / public tender clauses | Public Railway demo accepting user PDFs + 41s video |
| **Resident** | Code architecture (`1.30M–3.33M` tok) | `15/16` aiohttp vs `0–3/16` split; `10/12` prom vs `0/12` 1M | SHA-256 sealed architectural keys | CLI + MCP server + 78 tests |
| **Spall** | CA ADU ordinances & HCD letters (`16` cities) | Pooled 44% vs 46% section-BM25 (`p=0.475`); caught cross-city cutoff RAG missed | Pre-registered blind test + HCD letters | Word-for-word quote-checked HTML report |
| **RecallRadar** | Automotive NHTSA (`0.92M–3.66M` tok) | `3/5` real recalls 6 mo pre-action (`625/625` ODI IDs) | Real NHTSA dates + `subq-snap-1.3` gates | Live Vercel dashboard |
| **DriftRead** | Spec + Code + Docs (`3.6M` tok) | Mechanical quote-checked doc-vs-spec audit + multi-run `merge` | Planted fault keys + real specs | CLI corpus builder & report |
| **SiliconProof** | Official ST PDFs (`2,142–4,183p`, `1.25M–3.73M` tok) + firmware + SVD | **U5 V2 (`4,183p`): `63.6%` R / `0.636` F1 (`full_audited`) & `0.545` F1 (`full_consolidated`) vs `0.294`–`0.400` retrieval & `0.000` 512K; `70/70` cites; `U5M-03` `3/4` full vs `0/10` baselines** | Pre-frozen ST keys (`70/70` quotes) + ST HAL / Zephyr commits + `11/11` C11 probes | 7-step Evidence Chain, Side-by-Side PDFs, Hardware X-Ray, 32-bit SVD bitfields, 11 C11 probes, zero-key static replay |

---

## Complete API Token, Cache, Latency & Cost Ledger (`110` Saved Runs / `135` API Calls)

Verified on [`https://subq.ai/pricing`](https://subq.ai/pricing): SubQ Savant (`subq-savant-1.4`) and Snap (`subq-snap-1.3`) are **$0.00 (Free for a limited time)** during the Contextmaxxing Competition:

| Evaluation Suite | Saved Runs | API Calls | Total Input Tokens | Cached Prompt Tokens | Total Output Tokens | Wall-Clock Time | Verified Cost |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Eval 0 (V1 + V2-A + V2-B + v0):** Blind Change-Impact | 46 | 62 | 38,103,312 | 11,764,096 | 1,545,588 | 22,622.8s | $0.00 |
| **Eval 1:** 16-Item Rev-B Doc Consistency (`6` arms) | 6 | 15 | 3,429,213 | 0 | 179,574 | 2,274.4s | $0.00 |
| **Eval 2:** Focused 2026 Historical (`43` trials) | 43 | 53 | 41,406,696 | 7,480,576 | 605,495 | 11,966.0s | $0.00 |
| **Eval 3:** Zero-Hint Whole-Stack Discovery (`7` sweeps) | 7 | 7 | 5,714,147 | 256 | 112,155 | 1,687.3s | $0.00 |
| **Eval 4:** Paired Clean Post-Fix Controls (`5` controls) | 5 | 5 | 754,041 | 151,808 | 0* | 835.4s | $0.00 |
| **Archived:** Multi-Driver Reference Audits (`results/live/`) | 3 | 3 | 9,333,643 | 3,451,776 | 96,061 | 3,265.1s | $0.00 |
| **TOTAL ALL SAVED SAVANT ARTIFACTS** | **110** | **135** | **98,741,052** | **22,848,512** | **2,538,873** | **42,651.0s** | **$0.00** |

*\*Control summary files logged prompt/cached tokens without persisting completion-token counts.*
