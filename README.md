# SiliconProof

**One engineering change. Thousands of pages of silicon documentation. What else needs to change?**

Microcontroller reference manuals span 1,700–3,650 pages plus separate silicon errata sheets and ARM CMSIS-SVD register schemas. When an engineering team lowers a board's supply rail, shifts clock speeds, or migrates silicon revisions, hidden dependencies break across unrelated chapters and separate errata sheets.

**SiliconProof** feeds complete STMicroelectronics documentation suites into **SubQ Savant (`subq-savant-1.4`)** in a single blind pass—with **no checklist**, **no expected finding count**, and **no answer-key hints**—then verifies every quotation, source reference, and register bitfield deterministically offline and links each finding to an interactive **7-Step Visual Evidence Chain** and **Hardware X-Ray** inspector.

Built for Subquadratic's [Contextmaxxing Competition](https://subq.ai/contextmax) (`#BuiltWithSavant`, `#contest`).

![SiliconProof 7-Step Evidence Chain showing highlighted STMicroelectronics ES0182 page 24 passage, competing method comparison, and explicit 6-level provenance](media/change-impact-preview.png)

---

## One 15-Second Verified Story

**Scenario (`f4_vdd20_blind`, `RM0090` 1,743p + `ES0182` 45p = `1,788` pages / `1.25M` tokens):**

- **The Engineering Change:** A board revision lowers the MCU rail `VDD` from `3.3 V` to `2.0 V` and adjusts clocks on `STM32F407VGT6 Rev Y`, while leaving an existing `3.3 V` external I2C sensor bus connected to 5V-tolerant pins.
- **Why Conventional Review Misses It:** Reading `RM0090`'s GPIO and I2C chapters alone makes 5V-tolerant pins appear safe. Buried in separate silicon errata **`ES0182` §2.10.6 (page 24)** is a hidden voltage-coupling formula: `VDD_I2C <= (VDD + 0.3) / 0.7`. At `VDD = 3.3 V` the ceiling is `5.14 V` (compliant). At `VDD = 2.0 V` it collapses to **`3.286 V < 3.3 V`**, violating Fast-mode rise times.
- **What Happened Across Methods (Same Model, Same Blind Input, Pre-Frozen Key):**
  - **Savant 1.4 Full Context (`1.25M` tok, 1 call):** Caught `10/12` supported discoveries (`11/12` exact decisions, `F1 = 0.571`, `2/3` cross-document dependencies), including `ES0182 §2.10.6 p.24` verbatim.
  - **Truncated `512K` Window (`569K` tok):** Dropped to `6/12` supported (`F1 = 0.387`, **`0/3` cross-doc**) — silently missing `ES0182 p.24` (`evidence_not_retrieved`) while still passing `25/27` (`92.6%`) PDF quote checks! On our larger `3,702`-page STM32U5 blind scenario (`RM0456 + ES0499`), `512K` truncation collapsed to **`3/12` (`0/6` cross-doc)** vs. **`9/12` (`6/6` cross-doc, `11/12` exact decisions, `27/27` valid quotes)** for Full Context (`2.81M` tok) — a **`+50.0` percentage-point** supported recall gain.
  - **Document-by-Document Map-Reduce (`doc_by_doc`, 9 calls):** Consumed *more* tokens (`1,285,706` vs. `1,250,937`), took `1,770s` (`29.5 min`), emitted `50` findings (`P = 18.0%`, **`F1 = 0.290`** vs. **`0.571`** Full Context), and dropped to `6/8` action recall (`9/12` supported).
  - **Strong Multi-Query Retrieval (Reported Honestly):** Because a structured Board Architecture Dossier names every subsystem, well-tuned 128K retrieval (`section_aware_128k`, `iterative_agentic`, `bm25_128k_expanded`) retrieved `11–12/12` governing pages and matched or beat single-pass full context on F1 (`0.600` on F4; `0.741` on U5). Conversely, on **zero-hint whole-stack firmware sweeps** (101 drivers + 3,651 manual pages with no dossier or filename query), 128K retrieval dropped to **`0/6`** planted bugs and **`0/6`** adjudicated deep `RM0456` findings, while `512K`/`1M` windows produced **`0`** deep RM findings and Full `3.73M` surfaced **3 confirmed substantive + 2 confirmed conditional** deep `RM0456` findings.

---

## Architecture & 6-Level Evidence Pipeline

```mermaid
flowchart LR
    A["Official Vendor Corpus (8,919p total across 3 families)<br/>RM0456 (3,651p) · RM0433 (3,329p) · RM0090 (1,743p)<br/>+ 4 Errata Sheets + ARM CMSIS-SVD XMLs"] --> B["SubQ Savant 1.4<br/>Single-Pass 1.25M–3.73M Context<br/>(max 1 request: 3,702p / 3.73M tok)<br/>Strict JSON Schema + prompt_cache_key"]
    B --> C1["L1 · PDF Verifier<br/>pypdfium2 verbatim quote +<br/>exact vs relocated page + amber highlight"]
    B --> C2["L2 · Source Ref Verifier<br/>Exact file + line match<br/>against repo snapshot"]
    B --> C3["L3 · Register Verifier<br/>ARM CMSIS-SVD XML<br/>address & 32-bit bitfield mask"]
    C1 & C2 & C3 --> D["L4 · Deterministic Scorer<br/>Zero LLM judge: Pre-frozen SHA-256 keys<br/>or 2026 upstream commits + 5-class miss diagnosis"]
    D --> E["L5 · Controlled C11 Fixtures<br/>10 author-written MMIO probes<br/>compiled via ziglang cc (RED → GREEN)"]
    E --> F["Interactive UI (Zero-Key Static / Live Local)<br/>7-Step Evidence Chain · Hardware X-Ray<br/>Competing Method Inspector<br/>L6 Physical Silicon = Explicitly Unconfirmed"]
```

### How We Used SubQ Savant (`subq-savant-1.4`)

1. **Single-Request Whole-Manual Reasoning (`1.25M`–`3.73M` tokens):** `siliconproof/change_impact.py`, `siliconproof/doc_consistency.py`, `siliconproof/whole_stack.py`, `siliconproof/benchmark.py`, and `siliconproof/live_audit.py` pack complete STMicroelectronics Reference Manuals and Errata Sheets (up to `3,702` pages / `3.73M` tokens in a single call; `8,919` pages across the full 3-family project corpus) into one `subq-savant-1.4` request using strict JSON-schema structured outputs (`response_format: json_schema`).
2. **KV Prompt Caching (`prompt_cache_key`):** Repeated family audits reuse static multi-million-token manual prefixes (`11,084,416` cached prompt tokens recorded across our evaluation suite, e.g., `3,451,776 / 3,451,880` on STM32H7).
3. **Strict 6-Level Evidence Separation:** A verified PDF quotation proves textual provenance only—it does **not** prove an engineering conclusion is right. Every view separates **Citation Validity** from **Supported Discovery Accuracy**, clearly distinguishes **10 author-written C11 simulation fixtures** from non-simulated findings and from production firmware execution, marks **Physical Silicon Confirmation = False**, and labels any `subq-snap-1.3` `noul` scores strictly as **uncalibrated model signals**.

---

## Headline Benchmark Summary (Complete Tables & Limitations in [RESULTS.md](RESULTS.md))

### 1. Flagship Blind Engineering Change-Impact Audit (2 Independent Held-Out Scenarios, 17 Completed Runs)

Inputs supply only a realistic ECR + Board Baseline Dossier + official PDFs (no checklist, no expected count, no answer-key hints). Pre-frozen SHA-256 keys (`13/13` F4 and `14/14` U5 quotes verified verbatim before execution; project-authored, no external human adjudicator).

#### Scenario 1: STM32F407 Rev-B Low-Voltage & Clock Migration (`RM0090 1,743p + ES0182 45p`, 12 items, 9 methods)

| Method | Pages / Tokens (Max Call) | Supported Recall | Precision | Supported F1 | Action Recall | Cross-Doc | Neg-Ctrl FP | Citation Validity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`full` (Savant 1.4 Complete)** | **1,788p · 1.25M** (`1.25M`) | **10/12 (83.3%)** | 43.5% | **0.571** | **7/8** | **2/3** | 4/7 | 44/48 (87.5% exPg) |
| `iterative_agentic` (2-Pass 128K) | 204p · 223.4K (`148.2K`) | 9/12 (75.0%) | **50.0%** | **0.600** | **7/8** | 2/3 | 3/7 | 37/39 (94.9% exPg) |
| `section_aware_128k` | 178p · 145.3K (`145.3K`) | **10/12 (83.3%)** | 41.7% | 0.556 | **7/8** | 2/3 | 3/7 | 40/41 (92.7% exPg) |
| `bm25_128k_expanded` | 210p · 149.1K (`149.1K`) | 9/12 (75.0%) | 42.9% | 0.545 | **7/8** | 2/3 | **2/7** | 35/36 (97.2% exPg) |
| `bm25_64k` | 99p · 74.5K (`74.5K`) | 9/12 (75.0%) | 40.9% | 0.529 | **7/8** | 2/3 | 3/7 | 32/33 (93.9% exPg) |
| `hybrid_128k` (RRF) | 214p · 149.2K (`149.2K`) | 9/12 (75.0%) | 37.5% | 0.500 | **7/8** | 2/3 | **2/7** | 39/40 (95.0% exPg) |
| `domain_aware_errata_rag` | 213p · 150.0K (`150.0K`) | 9/12 (75.0%) | 33.3% | 0.462 | **7/8** | 2/3 | 4/7 | 44/47 (93.6% exPg) |
| `window_512k` (Truncated) | 773p · 569.3K (`569.3K`) | 6/12 (50.0%) | 31.6% | 0.387 | 5/8 | **0/3** | 2/7 | 25/27 (92.6% exPg) |
| `doc_by_doc` (8 Slices + Synth) | 1,788p · 1.29M (`188.5K`) | 9/12 (75.0%) | 18.0% | 0.290 | 6/8 | 2/3 | 3/7 | 75/85 (84.7% exPg) |

#### Scenario 2: STM32U575 Silicon Rev U & Range-4 Low-Power Migration (`RM0456 3,651p + ES0499 51p`, 12 items, 8 methods)

| Method | Pages / Tokens (Max Call) | Supported Recall | Precision | Supported F1 | Action Recall | Cross-Doc | Neg-Ctrl FP | Citation Validity |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| **`full` (Savant 1.4 Complete)** | **3,702p · 2.81M** (`2.81M`) | 9/12 (75.0%) | 56.2% | 0.643 | 6/7 | **6/6** | 1/5 | **27/27 (100%)** |
| `section_aware_128k` | 179p · 144.8K (`144.8K`) | 10/12 (83.3%) | **66.7%** | **0.741** | **7/7** | **6/6** | **0/5** | **39/39 (100%)** |
| `bm25_128k_expanded` | 191p · 146.9K (`146.9K`) | **11/12 (91.7%)** | 55.0% | 0.688 | **7/7** | **6/6** | **0/5** | **42/42 (100%)** |
| `domain_aware_errata_rag` | 212p · 153.3K (`153.3K`) | 10/12 (83.3%) | 55.6% | 0.667 | 6/7 | **6/6** | **0/5** | **29/29 (100%)** |
| `iterative_agentic` (2-Pass 128K) | 192p · 221.6K (`147.1K`) | **11/12 (91.7%)** | 47.8% | 0.629 | **7/7** | **6/6** | **0/5** | 52/54 (96.3%) |
| `hybrid_128k` (RRF) | 202p · 147.7K (`147.7K`) | 10/12 (83.3%) | 40.0% | 0.540 | **7/7** | **6/6** | **0/5** | **51/51 (100%)** |
| `bm25_64k` | 95p · 74.5K (`74.5K`) | **11/12 (91.7%)** | 36.7% | 0.524 | 6/7 | **6/6** | **0/5** | **71/71 (100%)** |
| `window_512k` (Truncated) | 539p · 557.5K (`557.5K`) | **3/12 (25.0%)** | 21.4% | 0.231 | 2/7 | **0/6** | **0/5** | 25/26 (96.2%) |

### 2. Additional Evaluations Preserved Transparently ([RESULTS.md](RESULTS.md))

- **16-Item Rev-B Cross-Manual Consistency (`RM0090 + ES0182`, 6 arms):** Full `1.25M` hit **`16/16` binary action accuracy (`8/8` TP, `0/8` FP)** and `12/16` strict joint vs. `13/16` binary (`3/8` FP, `7/16` strict, 4.3× slower) on `doc_by_doc` and `11/16` binary (`8/16` four-class, `7/16` strict) on `window_512k`, while 17-query `BM25` achieved `14/16` exact (`13/16` strict).
- **Zero-Hint Whole-Stack Discovery (`7` runs) + Pooled Adjudication of 6 Deep `RM0456` Findings:** On `3.73M` STM32U5 with no target file query, Full Context surfaced **3 confirmed substantive** (`U5-08`, `U5-09` GPDMA `SUSPF` abort; `U5-13` OSPI `__DSB()` barrier) + **2 confirmed conditional** (`U5-14`, `U5-10`) + **1 refuted** (`U5-15`) deep `RM0456` findings—**`0/6`** were found by `BM25 128K`, `Hybrid 128K`, `512K`, or `1M` caps.
- **Focused 2026 Historical Fixes (`10` cases, `43` runs) & Paired Clean Controls (`5` runs):** When the target driver file is provided up front, 128K retrieval (`5/10` strict) beat low-effort `Full 4M` (`4/10` strict), while `Firmware Only` scored `0/3` and post-fix `BM25` controls exhibited `2/5` false alarms.
- **Controlled C11 MMIO Fixtures (`10 / 10` RED → GREEN):** 10 author-written C11 fixtures compile cleanly via `ziglang cc` (`clang 22.1.8`) and reproduce documented register invariants. *(Clearly distinguished from non-simulated findings and physical silicon.)*

---

## Quick Start (Zero API Key Required)

See [JUDGES.md](JUDGES.md) for the complete 2-minute walkthrough.

```powershell
# 1. Install Python dependencies and run offline unit tests + 10 C11 MMIO fixtures
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q

# 2. Launch local server (genuine live C11 compilation + Hardware X-Ray UI on http://127.0.0.1:8851)
.\.venv\Scripts\python.exe -m siliconproof.server
```

### Static Zero-Key Replay (`web/dist`)

```powershell
cd web
npm ci
npm run build
```

- On **static hosting** (`web/dist`), the UI detects the absence of `/api/health`, labels every trace **`Recorded Simulation Trace`**, offers **`Replay Recorded Simulation`** (never fakes compilation or makes failing `/api/mmio-run` calls), and disables live custom Savant audits with a clear local-server notice.
- On the **local FastAPI server**, the UI enables genuine live `ziglang cc` compilation for the 10 controlled C11 fixtures and—when `SUBQ_API_KEY` is configured server-side—a guarded custom ECR live audit drawer.

---

## Repository Structure

```text
silicon-proof/
├── siliconproof/
│   ├── change_impact.py     # Flagship Blind Engineering Change-Impact benchmark (9 methods + 5-class miss scorer)
│   ├── doc_consistency.py   # 6-arm 16-item Cross-Manual Consistency benchmark
│   ├── benchmark.py         # Focused 2026 historical benchmark & paired clean controls
│   ├── whole_stack.py       # Zero-hint multi-driver whole-stack discovery
│   ├── pdf_store.py         # pypdfium2 extraction, verbatim verification, amber passage highlighting
│   ├── svd_verifier.py      # ARM CMSIS-SVD XML parser & 32-bit register/bitfield resolver
│   ├── mmio_harness.py      # 10 author-written C11 MMIO hardware register simulation fixtures
│   ├── verifier.py          # Multi-layer deterministic citation & ground-truth checks
│   ├── server.py            # Local FastAPI server (/api/health, /api/mmio-run, /api/live-change-impact) & static exporter
│   └── corpus_fetch.py      # Downloads official ST PDFs & upstream repos locally
├── cases/
│   ├── change_impact_inputs/  # Separate blind ECR + Board Baseline inputs (zero answer hints)
│   ├── change_impact_keys/    # Pre-frozen SHA-256 answer keys (never exposed to models/retrievers)
│   ├── doc_consistency_f4.json
│   └── real_2026_cases.json
├── results/                 # All 82 saved Savant runs + adjudication + manifests (zero fabrication)
├── web/                     # React + TypeScript UI (Change Impact, Hardware X-Ray, Benchmarks, C11, Protocol)
├── tests/                   # Offline pytest suite (SVD, PDF, evidence taxonomy, blind scorer, 10 C11 fixtures)
├── media/                   # Screenshots for documentation (change-impact-preview.png, hardware-xray-preview.png)
├── JUDGES.md                # 2-minute offline judge walkthrough
├── RESULTS.md               # Complete empirical tables, API token/cost ledger, scorer audit & limitations
├── SUBMISSION.md            # Entry form copy, X post draft & video shot outline
└── LICENSE                  # MIT license + official third-party source attribution
```

---

## Official Source Attribution & Redistribution

- **STMicroelectronics PDFs** (`RM0456`, `RM0433`, `RM0090`, `ES0499`, `ES0392`, `ES0491`, `ES0182` — `8,919` pages across all three MCU families) are copyright STMicroelectronics and are **not redistributed** in this repository (ignored via `.gitignore`). Fetch them directly from `st.com` via `python -m siliconproof.corpus_fetch`.
- **ARM CMSIS-SVD XML schemas** (`STM32U575.svd`, `STM32H743x.svd`, `STM32F407.svd`) originate from `cmsis-svd/cmsis-svd-data` with original license headers preserved.
- **Historical firmware snippets** reference upstream Zephyr RTOS commits (Apache-2.0 License).
