# SiliconProof — Complete Benchmark Results, Token Ledger & Verification Audit

All metrics below are computed deterministically from saved JSON artifacts under [`results/`](results/) with **zero LLM judge**. Every experiment—including retrieval wins, pre-audit vs. post-audit deltas, low-effort shortfalls, negative-control false alarms, and an archived empty-citation v0 run—is reported transparently.

> **Corpus Size vs. Single-Request Context (Explicit Distinction):**
> Our three-family official STMicroelectronics documentation corpus spans **9,751 pages** across **15 PDFs** (`RM0456` 3,651p, `RM0433` 3,329p, `RM0090` 1,743p, `DS13737` 346p, `DS8626` 206p, `ES0392` 75p, `AN2867` 60p, `ES0499` 51p, `AN4488` 50p, `ES0491` 47p, `AN5373` 47p, `ES0182` 45p, `AN4031` 38p, `AN4365` 35p, `AN5652` 28p). We never send all three families in one call; the **largest single Savant request** is **`3,702` manual pages + 101 drivers (`3,725,317` input tokens)** for whole-stack firmware auditing, and **`4,183` manual pages (`3,137,796` input tokens)** for the 6-PDF blind STM32U5 Change-Impact V2 audit.

---

## Executive Scientific Summary (Where Full Context Wins vs. Where Retrieval Wins)

1. **V2 Unstructured 6-PDF Blind Discovery (`6,325` manual pages across `f4_multidoc_unstructured` 2,142p + `u5_multidoc_unstructured` 4,183p):**
   - Unlike structured V1 dossiers that named peripherals under section headings, V2 supplies **only realistic unstructured BOM CSV, Pinmux table, C source, linker scripts, and raw ECOs** plus **6 independent PDFs per family** (`RM + DS + ES + ANs`), where **20 of 21 items genuinely require combining 2–3 distinct ST documents**.
   - **Combined V2 across 21 items (`v2.1` uniform alternate-official-page audit):** **`full`** (`subq-savant-1.4`) leads all 9 methods at **`12/21` (`57.1%`)** supported multi-document discoveries (`0/9` negative-control false alarms, `adjP = 0.500`, `80/84 = 95.2%` valid citations), followed by **`full_medium`** (`11/21` supported, **`21/21 = 100%` exact engineering decisions**, `0/9` NC-FP, `127/131 = 96.9%` valid citations), ahead of **`iterative_agentic`** (`10/21` = `47.6%`), **`bm25_128k_expanded`** (`9/21` = `42.9%`, `1/9` NC-FP), **`hybrid_128k`** (`8/21` = `38.1%`, `1/9` NC-FP), **`domain_aware_errata_rag`** (`7/21`), **`bm25_64k`** (`7/21`), **`section_aware_128k`** (`6/21`), and **`window_512k`** (**`0/21` = `0.0%`**). *(Under strict pre-audit `v2.0` pages without alternate DS/AN tables, `full` = `8/21` [`4/10` + `4/11`], `full_medium` = `9/21` [`5/10` + `4/11`], `iterative_agentic` = `8/21` [`6/10` + `2/11`], `bm25_128k_expanded` = `9/21` [`4/10` + `5/11`]; both sets are reported in full below.)*
   - **Scale Crossover (`2,142p` → `4,183p`):** On the smaller `2,142`-page STM32F4 V2 suite, 2-pass **`iterative_agentic`** (`227K` tok) achieved `7/10` (`F1 = 0.483`) ahead of `full` (`6/10`, `F1 = 0.429`). When the blind multi-doc suite doubled to **`4,183` pages (`3.14M` tok)** on STM32U5 V2, **`iterative_agentic` collapsed to `3/11` (`F1 = 0.214`)**, while **`full` rose to `6/11` (`54.5%`, `P = 50.0%`, `F1 = 0.522`, `31/31 = 100%` valid citations)**—beating EVERY single non-full baseline on recall, precision, and F1 (`0.522` vs. next best `0.308` `section_aware_128k` / `0.294` `bm25_128k_expanded`).
   - **Decisive Unretrieved Flagship Example (`U5M-03`, OCTOSPI1 at `40 MHz` in Range 4 with `DQSE=0`):** **`0/7` non-full baselines** recovered the supported chain (`bm25_64k`, `bm25_128k_expanded`, `section_aware_128k`, `hybrid_128k`, `domain_aware_errata_rag`, `iterative_agentic`, `window_512k` all missed `DS13737 p.286` Range 4 `24 MHz` limit: `evidence_not_retrieved`). **`full` (`3.14M` tokens)** linked all **3 distinct official PDFs** (`ES0499 p.19` + `RM0456 p.1098` + `DS13737 p.286`) verbatim in one pass.
2. **Citation Verification Does NOT Equal Engineering Correctness:**
   - On `u5_rev_u_lowpower_blind::window_512k`, **`25/26` (`96.2%`)** citations passed verbatim PDF verification while supported discovery was only **`3/12` (`25.0%`)** (`0/6` cross-doc). On V2 `window_512k`, citations were `32/33` (F4) and `21/22` (U5) while supported discovery was **`0/10` and `0/11` (`0.0%`)** because `RM0090`/`RM0456` filled the 512K prefix before later chapters, datasheets, errata, or app notes appeared.
   - SiliconProof enforces a **6-level evidence ladder** separating verbatim PDF quotes (`L1`), source refs (`L2`), and SVD schemas (`L3`) from deterministic ground-truth scoring (`L4`), 10 author-written C11 simulations (`L5`), and physical silicon validation (`L6 = False`).
3. **Structured V1 Dossiers & Focused Single-File Benchmarks (Published Transparently):**
   - When a V1 dossier explicitly separates subsystems (`Eval 0A`) or a checklist/driver filename is given (`Evals 1–2`), 128K retrieval matches or beats single-pass full context (`0.741` vs `0.643` F1 on U5 V1; `5/10` vs `4/10` on focused historical fixes). Conversely, on zero-hint whole-stack firmware sweeps (`Eval 3`), `BM25 128K` / `Hybrid 128K` / `512K` / `1M` produced **`0/6`** adjudicated deep `RM0456` findings vs. **3 confirmed substantive** (`U5-08`, `U5-09` independently corroborated in public ST HAL & Zephyr drivers; `U5-13`) + **2 confirmed conditional** + **1 refuted** in Full `3.73M`.

---

## Evaluation 0B (New Flagship V2): Unstructured Multi-Document Blind Change-Impact (`18` Runs across `9` Methods)

### Methodology, Pre-Frozen Provenance & Alternate-Page Audit (`v2.0` vs. `v2.1`)
- **Zero-Structure Inputs (`cases/change_impact_inputs/*multidoc_unstructured_input.json`):** Models receive ONLY an unstructured industrial ECR markdown document + BOM CSV + netlist excerpt + linker script + C snippets + 6 complete official ST PDFs (`RM + DS + ES + ANs`). Zero subsystem headings, zero checklists, zero finding counts, zero hints.
- **Multi-Doc Requirement:** Every cross-doc item (`20/21`) requires verified citations from **2–3 distinct ST PDFs** inside one finding.
- **Two Transparent Reporting Columns (`v2.0` Pre-Frozen → `v2.1` Uniform Alternate Official Page Audit):**
  When auditing V2 JSON outputs across all 18 runs, 6 items had valid alternate official ST tables containing the exact same electrical/system rule (symmetric, blind to method):
  - `F4M-05`: `DS8626 p.111` Table 40 (`Vprog` 8-bit `1.8–3.6 V` vs 32-bit `2.7–3.6 V`) alongside `p.83`.
  - `F4M-08`: `DS8626 p.130` Table 58 (`USB OTG FS down to 2.7 V`) alongside `p.83`.
  - `U5M-01`: `DS13737 p.34` (`SMPS power supply pins only on dedicated package`) alongside `p.36/37/338`.
  - `U5M-08`: `DS13737 p.41` (`GPDMA1 Stop 0/1; LPDMA1 Stop 0/1/2`) alongside Table 10 `p.44`.
  - `U5M-09`: `AN2867 p.12` (`CL = CL1*CL2/(CL1+CL2) + Cs` formula) alongside `p.42`.
  - `U5M-11`: `DS13737 p.156` Table 32 (`VDDIO2 1.08–3.6 V`) alongside `p.37/160`.
  *(Note: We strictly rejected invalid alternate pages such as STM32F42x `RM0090 p.154/164` on STM32F407.)* Both `v2.0` (exact pre-run keys) and `v2.1` (uniform audit) are shown below.

### V2 Scenario A: STM32U575ZIT6 Unstructured 6-PDF Suite (`u5_multidoc_unstructured` — **`4,183` pages / `6` PDFs / `3.14M` tokens**)
- **Docs:** `RM0456` (3,651p) + `DS13737` (346p) + `ES0499` (51p) + `AN5373` (47p) + `AN5652` (28p) + `AN2867` (60p) | `input_sha = bb550d6aa245` | **11 items (10 multi-doc) + 4 negative-control traps**

| Method | Total Tok (Max Call) | Emitted | `v2.0` Strict | **`v2.1` Supported (R)** | `v2.1` Prec | **`v2.1` adjP** | **`v2.1` F1** | Exact Dec | NC-FP | Cit Valid | Latency | Miss Causes (`v2.1`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`full` (Savant 1.4 `low`)** | **3,137,796** (`3.14M`) | 12 | 4/11 | **6/11 (54.5%)** | **50.0%** | **50.0%** | **0.522** | 10/11 | **0/4** | **31/31 (100%)** | 442.6s | `4` cross-doc, `1` misunderstood |
| **`full_medium` (`medium`)** | **3,137,796** (`3.14M`) | 24 | 4/11 | **6/11 (54.5%)** | 25.0% | 40.0% | 0.343 | **11/11** | **0/4** | 75/77 (97.4%) | 985.8s | `4` cross-doc, `1` imp. cited |
| `bm25_128k_expanded` | 146,713 (`146.7K`) | 23 | **5/11** | 5/11 (45.5%) | 21.7% | 25.0% | 0.294 | 10/11 | **0/4** | 66/69 (95.7%) | 463.1s | `4` not retr, `2` cross-doc |
| `section_aware_128k` | 145,853 (`145.9K`) | 15 | 4/11 | 4/11 (36.4%) | 26.7% | 28.6% | 0.308 | 10/11 | **0/4** | 33/35 (94.3%) | 389.8s | `5` not retr, `2` cross-doc |
| `domain_aware_errata_rag` | 152,961 (`153.0K`) | 21 | 3/11 | 4/11 (36.4%) | 19.1% | 22.2% | 0.250 | 10/11 | **0/4** | 59/60 (98.3%) | 560.6s | `4` not retr, `3` cross-doc |
| `hybrid_128k` (RRF) | 146,214 (`146.2K`) | 26 | 3/11 | 4/11 (36.4%) | 15.4% | 19.1% | 0.216 | 10/11 | **0/4** | 61/63 (96.8%) | 549.7s | `5` not retr, `2` cross-doc |
| `iterative_agentic` (2-Pass) | 220,977 (`147.1K`) | 17 | 2/11 | 3/11 (27.3%) | 17.6% | 20.0% | 0.214 | **11/11** | **0/4** | 45/47 (95.7%) | 313.9s | `4` not retr, `4` cross-doc |
| `bm25_64k` | 74,018 (`74.0K`) | 18 | 3/11 | 3/11 (27.3%) | 16.7% | 18.8% | 0.207 | 9/11 | **0/4** | 37/38 (97.4%) | 231.8s | `5` not retr, `3` cross-doc |
| `window_512k` (Truncated) | 557,820 (`557.8K`) | 21 | 0/11 | **0/11 (0.0%)** | 0.0% | 0.0% | **0.000** | 7/11 | **0/4** | 21/22 (95.5%) | 189.6s | **`11` not retrieved** |

### V2 Scenario B: STM32F407VGT6 Unstructured 6-PDF Suite (`f4_multidoc_unstructured` — **`2,142` pages / `6` PDFs / `1.48M` tokens**)
- **Docs:** `RM0090` (1,743p) + `DS8626` (206p) + `ES0182` (45p) + `AN4488` (50p) + `AN4031` (38p) + `AN2867` (60p) | `input_sha = c0c147541490` | **10 multi-doc items + 5 negative-control traps**

| Method | Total Tok (Max Call) | Emitted | `v2.0` Strict | **`v2.1` Supported (R)** | `v2.1` Prec | **`v2.1` adjP** | **`v2.1` F1** | Exact Dec | NC-FP | Cit Valid | Latency | Miss Causes (`v2.1`) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| **`iterative_agentic`** (2-Pass) | 227,038 (`150.8K`) | 19 | **6/10** | **7/10 (70.0%)** | **36.8%** | **50.0%** | **0.483** | **10/10** | **0/5** | 58/59 (98.3%) | 414.8s | `2` not retr, `1` cross-doc |
| **`full` (Savant 1.4 `low`)** | **1,475,379** (`1.48M`) | 18 | 4/10 | **6/10 (60.0%)** | 33.3% | **50.0%** | 0.429 | 9/10 | **0/5** | 49/53 (92.5%) | 431.5s | `3` cross-doc, `1` misunderstood |
| **`full_medium` (`medium`)** | **1,475,379** (`1.48M`) | 20 | 5/10 | 5/10 (50.0%) | 25.0% | 38.5% | 0.333 | **10/10** | **0/5** | 52/54 (96.3%) | 649.2s | `4` cross-doc, `1` imp. cited |
| `bm25_128k_expanded` | 150,727 (`150.7K`) | 14 | 4/10 | 4/10 (40.0%) | 28.6% | 33.3% | 0.333 | 8/10 | **1/5** | 36/37 (97.3%) | 474.4s | `4` not retr, `1` cross-doc, `1` IC |
| `bm25_64k` | 75,765 (`75.8K`) | 19 | 4/10 | 4/10 (40.0%) | 21.0% | 26.7% | 0.276 | 9/10 | **0/5** | 41/43 (95.3%) | 314.5s | `3` not retr, `2` cross-doc, `1` IC |
| `hybrid_128k` (RRF) | 151,389 (`151.4K`) | 22 | 3/10 | 4/10 (40.0%) | 18.2% | 23.5% | 0.250 | 8/10 | **1/5** | 49/54 (90.7%) | 408.1s | `5` not retr, `1` cross-doc |
| `domain_aware_errata_rag` | 151,784 (`151.8K`) | 21 | 3/10 | 3/10 (30.0%) | 14.3% | 23.1% | 0.194 | 9/10 | **0/5** | **51/51 (100%)** | 448.0s | `4` not retr, `2` cross-doc, `1` IC |
| `section_aware_128k` | 144,891 (`144.9K`) | 20 | 2/10 | 2/10 (20.0%) | 10.0% | 14.3% | 0.133 | 9/10 | **0/5** | 38/45 (84.4%) | 329.9s | `5` not retr, `1` cross-doc, `2` IC |
| `window_512k` (Truncated) | 569,765 (`569.8K`) | 16 | 0/10 | **0/10 (0.0%)** | 0.0% | 0.0% | **0.000** | 6/10 | **0/5** | 32/33 (97.0%) | 233.6s | **`10` not retrieved** |

*Why does `full_medium` hit `21/21` (`100%`) exact decisions while emitting more findings (`44` vs `30` across both V2 scenarios)? Higher reasoning effort thoroughly enumerates real bonus findings (including verified extra `ES0499` errata like `§2.2.15` MSI jitter and `§2.3.1` ADC/DAC1 kernel clocks) and decomposes multi-cause items into single-topic findings, which slightly increases single-doc splits under strict multi-doc scoring.*

---

## Evaluation 0A (V1 Dossier Suite): Structured Blind Change-Impact (`17` Runs, Uniform `change_impact_v2_multidoc` Scorer)

Note: Under `change_impact_v2_multidoc`, V1 negative-control traps were tightened from loose single keywords (`"vbat"`, `"spi"`, `"36 mhz"`) to compound false-claim traps (`AND`-of-ORs), eliminating false-positive over-flagging of valid extra discoveries (`0/7` F4 and `0/5` U5 across all 17 runs), alongside `adjusted_discovery_precision` (`adjP`) separating duplicates/valid extra findings from unverified noise.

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

*\*`full` elapsed times include org-wide concurrent-token 429 retry backoff.*
*Post-hoc Audit (`U5-CI-10` & `archive_v0_empty_citations__u5_full.json`): Key `U5-CI-10` remained frozen (`INSUFFICIENT_EVIDENCE` vs Savant's `ACTION_REQUIRED` on `RM0456 p.406`), and the initial schema-bug `v0` run (`2.81M` tok, empty citations) is preserved rather than deleted.*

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

### Pooled Adjudication & Independent Published HAL/Zephyr Corroboration (`results/u5_deep_manual_adjudication.json`)
*Validation Disclosure (`u5_deep_manual_adjudication_v2`): **3 findings (`U5-08`, `U5-09`, `U5-10`)** are independently corroborated by public upstream **`STMicroelectronics/stm32u5xx-hal-driver`** and **`zephyrproject-rtos/zephyr`** sources; **`U5-13`, `U5-14`, `U5-15`** remain project self-adjudication (`independent_external_human_validation: false`).*

| ID | `RM0456` Ref | Local Source Checked | Verdict & Independent Published Evidence | Found by Baselines |
|---|---|---|---|---|
| `U5-08` | `§17.4.4 p.696` | `drivers/dma/dma_stm32u5.c:285-288` | **Confirmed Substantive · Independent Upstream Match:** Zephyr `dma_stm32u5.c:285-288` calls Suspend+Reset without polling `SUSPF=1`; public ST HAL `HAL_DMA_Abort` (`Src/stm32u5xx_hal_dma.c:622-654`) explicitly polls `__HAL_DMA_GET_FLAG(..., DMA_FLAG_SUSPF)` before `RESET`. | **0 / 4** |
| `U5-09` | `§17.4.4 p.696` | `stm32u5xx_ll_dma.h:1456-1461` | **Confirmed Substantive · Independent Upstream Match:** ST LL header ORs `SUSP \| RESET` without `SUSPF` wait (acknowledged in Zephyr `drivers/dma/dma_stm32u5.c:988-1003` vs HAL `HAL_DMA_Abort`). | **0 / 4** |
| `U5-13` | `§28.4.19 p.1076` | `drivers/flash/flash_stm32_ospi.c:1208,1491` | **Confirmed Substantive · Project Self-Adjudication Only:** Zero `__DSB()` barrier in `stm32_ospi_abort()` and `stm32u5xx_hal_ospi.c:2398` (external silicon failure not observed). | **0 / 4** |
| `U5-14` | `§10.7.11 p.437` | `soc/st/stm32/common/poweroff.c:23` | **Confirmed Conditional · Project Self-Adjudication Only:** `poweroff.c:23` does not clear `PWR_BDCR1.BREN` (secondary `soc.c:70-73` ref imprecise). | **0 / 4** |
| `U5-10` | `§10.4.4 p.406` | `drivers/regulator/regulator_stm32_vrefbuf.c:79` | **Confirmed Conditional · Independent Upstream Match:** ST HAL `HAL_PWREx_EnableVddA` (`stm32u5xx_hal_pwr_ex.c:1279-1281`) and Zephyr `adc_stm32.c:2606` explicitly set `PWR_SVMCR_ASV`, whereas `regulator_stm32_vrefbuf.c` relies on SoC init. | **0 / 4** |
| `U5-15` | `§10.5.4 p.410` | `drivers/clock_control/clock_stm32_ll_u5.c:918` | **Refuted / Unsupported · Project Self-Adjudication:** `set_regu_voltage()` (`lines 460–544`) already enables EPOD booster before >55 MHz transition. | **0 / 4** |

---

## Evaluation 4 & Evaluation 5: Paired Clean Controls & 10 C11 MMIO Fixtures

- **Paired Clean Post-Fix Controls (`5` BM25 runs):** `2/5` false alarms (`h7_spi_txp_tsize` true FP at `spi_stm32.h:320-324`; `u5_vrefbuf_ready` keyword over-credit on separate unfixed issues; `3/5` clean passes).
- **Controlled C11 MMIO Fixtures (`10 / 10` RED → GREEN):** 10 author-written C11 fixtures in [`siliconproof/mmio_harness.py`](siliconproof/mmio_harness.py) compile natively via `ziglang cc` (`clang 22.1.8`) and reproduce documented register invariants (`af71b820_spi_h7`, `31bd0c2f_ospi_u5`, `0523bcbc_stop_u5`, `head_u5_wakeup_order`, `h7_dma_trbuff`, `803ad83f_epod_u5`, `9ca80eca_vrefbuf_u5`, `head_u5_s3wu_nvic`, `head_h7_hash_trbuff`, `head_f4_i2c_cr1_stop`). *Scope boundary: author-written C11 register simulations ONLY; not production firmware binaries and not physical silicon tests.*

---

## Public Competition Landscape Comparison (Self-Reported Competitor READMEs, Verified Dec 18, 2026)

| Project | Domain & Single-Pass Context | Reported Long-Context vs. Baseline | Ground-Truth Basis | Interactive & Verification Artifacts |
|---|---|---|---|---|
| **Faultline** | Cloud incident traces (`3.04M` tok/trial) | `24/25` faults, `0/30` RH vs. `0–1/5` RAG (`432/432` cites) | Author-seeded incident faults | RCA graph + citation resolver |
| **ClauseWake** | Procurement contract (`856p` PDF) | `10/10` vs. `7/10` BM25/Hybrid, `5/10` dense | Pre-seeded / public tender clauses | Public Railway demo accepting user PDFs |
| **Resident** | Repo architecture (`1.30M–3.33M` tok) | `15/16` aiohttp vs `0–3/16` split; `10/12` prom vs `0/12` 1M | SHA-256 sealed architectural keys | CLI + MCP server + `78` tests |
| **RecallRadar** | Automotive NHTSA (`0.92M–3.66M` tok) | `3/5` real recalls 6 mo pre-action (`625/625` ODI IDs) | Real NHTSA recall dates + blind Dec watchlist | Complaint evidence dashboard |
| **SiliconProof** | Official STMicroelectronics PDFs (`2,142–4,183p`, `1.25M–3.73M` tok) + firmware + SVD | V2 U5 (`4,183p`): `6/11` (`0.522` F1, `31/31` cites) vs `0/11` 512K, `3/11` agentic; Eval 3: `5` confirmed deep RM vs `0/4` RAG | Pre-frozen ST keys (`70/70` verbatim quotes) + upstream ST HAL/Zephyr commits + `10/10` C11 probes | 7-step Evidence Chain, Hardware X-Ray, dual PDF highlighter, 32-bit SVD bitfields, zero-key replay + live local server |

---

## Complete API Token, Cache, Latency & Cost Ledger (`100` Saved Runs / `131` Underlying API Calls)

Verified on [`https://subq.ai/pricing`](https://subq.ai/pricing): SubQ Savant (`subq-savant-1.4`) and Snap (`subq-snap-1.3`) are **$0.00 (Free for a limited time)** during the Contextmaxxing Competition. Every run saved under `results/` is accounted below:

| Evaluation Suite | Saved Runs | API Calls | Total Input Tokens | Cached Prompt Tokens | Total Output Tokens | Total Wall-Clock Time | Verified Cost |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Eval 0 (V1 + V2 + v0):** Blind Change-Impact | 36 | 48 | 23,212,509 | 5,185,152 | 1,127,639 | 17,537.2s | $0.00 |
| **Eval 1:** 16-Item Rev-B Doc Consistency (`6` arms) | 6 | 15 | 3,429,213 | 0 | 179,574 | 2,274.4s | $0.00 |
| **Eval 2:** Focused 2026 Historical (`43` trials) | 43 | 53 | 41,406,696 | 7,480,576 | 605,495 | 11,966.0s | $0.00 |
| **Eval 3:** Zero-Hint Whole-Stack Discovery (`7` sweeps) | 7 | 7 | 5,714,147 | 256 | 112,155 | 1,687.3s | $0.00 |
| **Eval 4:** Paired Clean Post-Fix Controls (`5` controls) | 5 | 5 | 754,041 | 151,808 | 0* | 835.4s | $0.00 |
| **Archived:** Multi-Driver Reference Audits (`results/live/`) | 3 | 3 | 9,333,643 | 3,451,776 | 96,061 | 3,265.1s | $0.00 |
| **TOTAL ALL SAVED SAVANT ARTIFACTS** | **100** | **131** | **83,850,249** | **16,269,568** | **2,120,924** | **37,565.4s** | **$0.00** |

*\*Control summary files logged prompt/cached tokens without persisting completion-token counts.*

---

## Automated Scorer Audit & Known Limitations

1. **Multi-Doc V2 (`57.1%` combined) vs. Structured V1 (`79.2%`):** Requiring genuinely unstructured inputs (BOM CSV, netlist, linker scripts, C snippets) and strict 2–3-PDF joint citation proves hard even for full context (`6/10` F4, `6/11` U5), though `full` (`3.14M`) beats all retrieval and truncated baselines on precision (`50.0%`), F1 (`0.522`), and multi-doc recovery at `4,183` pages (`6/11` vs `3–5/11` retrieval, `0/11` 512K).
2. **`effort=medium` Granularity Trade-Off:** Raising `reasoning_effort` from `low` to `medium` lifted exact engineering decisions to **`21/21` (`100%`)** across both V2 scenarios and discovered additional real errata, while splitting some multi-document findings into single-PDF items (`adjP = 38.5–40.0%` vs `50.0%`).
3. **Structured V1 Dossiers Help Multi-Query Retrieval:** On V1 (`f4_vdd20_blind`, `u5_rev_u_lowpower_blind`), structured subsystem headings allowed 128K retrieval to match/beat single-pass full context (`0.741` vs `0.643` F1).
4. **Pre-Frozen Project-Authored Keys (`v2.0` -> `v2.1` Audit Disclosed):** Keys were authored against official ST PDFs and verified (`70/70` reference quotes verbatim) without an external human review panel; exact deltas from adding 6 equivalent alternate datasheet/AN pages (`v2.0` -> `v2.1`) are reported side-by-side.
5. **No Physical Silicon Testing:** `physical_hardware_confirmed = False` everywhere.
