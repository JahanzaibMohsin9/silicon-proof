# SiliconProof

**Make multi-thousand-page silicon manuals understandable, traceable, and independently testable.**

Microcontroller reference manuals span 1,700–3,650 pages plus separate silicon errata sheets and ARM CMSIS-SVD register schemas. A single overlooked voltage threshold, erratum carve-out, or register ordering rule can hang hardware in the field. **SiliconProof** reads complete STMicroelectronics manuals in a single **SubQ Savant (`subq-savant-1.4`)** request, verifies every quotation and register bitfield deterministically offline, and presents the complete evidence chain in the **Hardware X-Ray** inspector.

Built for Subquadratic's [Contextmaxxing Competition](https://subq.ai/contextmax) (`#BuiltWithSavant`, `#contest`).

![SiliconProof Hardware X-Ray Inspector showing highlighted STMicroelectronics PDF evidence, 32-bit CMSIS-SVD register bitmap, controlled C11 simulation trace, and 6-level provenance checklist](media/hardware-xray-preview.png)

---

## One 20-Second Example

In our **STM32F407 Board Rev-B Engineering Change Audit** (`RM0090` 1,743 pages + `ES0182` 45 pages = `1.25M` tokens):

- **The Change:** Board Rev B lowers the MCU supply rail `VDD` from `3.3 V` to `2.0 V`, while leaving an existing `3.3 V` external I2C sensor bus wired to 5V-tolerant pins.
- **Why Single-Document Reading Misses It:** Reading `RM0090`'s GPIO and I2C chapters alone makes 5V-tolerant pins look safe. Buried in **`ES0182` §2.10.6 (page 24)** is a hidden rise-time formula: `VDD_I2C <= (VDD + 0.3) / 0.7`. At `VDD = 3.3 V` the ceiling is `5.14 V` (fine). At `VDD = 2.0 V` the ceiling drops to **`3.286 V < 3.3 V`**, breaking I2C Fast-mode rise times.
- **What Happened Across Methods:**
  - **Complete Context (`Savant 1.4`, `1.25M` tokens, 1 request):** Caught all `8/8` real conflicts/updates with **`0/8` false alarms** (`16/16` binary action accuracy, `16/16` exact-page verbatim quotes, `12/16` strict 4-class joint match) in `265.5s`.
  - **Document-by-Document Map-Reduce (`doc_by_doc`, 9 slices + synthesis):** Used *more* tokens (`1.27M`), took **4.3× longer** (`1,153s`), and threw **`3/8` false alarms** (`9/16` exact, `7/16` strict joint) even though `16/16` of its quotes passed PDF verification.
  - **`512K` Truncated Window:** Silently missed **`4/8`** real hardware conflicts/updates (`8/16` exact, `7/16` strict joint) because pages 774–1,743 and `ES0182` fell past the window—while still verifying `15/16` quotes against early Table-of-Contents pages.

---

## Architecture & 6-Level Evidence Pipeline

```mermaid
flowchart LR
    A["Official Vendor Corpus<br/>RM0456 (3,651p) · RM0433 (3,329p)<br/>RM0090 (1,743p) + 4 Errata + SVDs"] --> B["SubQ Savant 1.4<br/>Single-Pass 1.25M–3.73M Context<br/>Strict JSON Schema + prompt_cache_key"]
    B --> C1["L1 · PDF Verifier<br/>pypdfium2 verbatim quote +<br/>amber page highlighting"]
    B --> C2["L2 · Source Ref Verifier<br/>Exact file + line match<br/>against repo snapshot"]
    B --> C3["L3 · Register Verifier<br/>ARM CMSIS-SVD XML<br/>address & bitfield mask"]
    C1 & C2 & C3 --> D["L4 · Deterministic Scorer<br/>Zero LLM judge: Exact 4-class key<br/>or 2026 upstream commit match"]
    D --> E["L5 · Controlled C11 Fixtures<br/>10 author-written MMIO probes<br/>compiled via ziglang cc (RED → GREEN)"]
    E --> F["Hardware X-Ray UI<br/>Highlighted PDF · 32-bit SVD Map<br/>Recorded Static Replay / Live Local Run<br/>L6 Physical Silicon = Explicitly Unconfirmed"]
```

### How We Used SubQ Savant (`subq-savant-1.4`)

1. **Single-Request Whole-Manual Reasoning (`1.25M`–`3.73M` tokens):** `siliconproof/doc_consistency.py`, `siliconproof/whole_stack.py`, `siliconproof/benchmark.py`, and `siliconproof/live_audit.py` pack entire STMicroelectronics Reference Manuals, Errata Sheets, HAL headers, and firmware trees into a single `subq-savant-1.4` request with strict JSON-schema structured outputs (`response_format: json_schema`).
2. **KV Prompt Caching (`prompt_cache_key`):** Repeated family audits reuse the static multi-million-token manual prefix via `prompt_cache_key` (e.g., `3,451,776 / 3,451,880` cached prompt tokens on STM32H7; `3,725,184 / 3,725,273` on STM32U5).
3. **Strict Evidence Separation:** Verified PDF quotes, firmware lines, and CMSIS-SVD register addresses prove textual and schema grounding—they do **not** prove an engineering conclusion is correct. Every UI badge and table separates **Citation Accuracy** from **Engineering Verdict Accuracy**, clearly labels C11 probes as **author-written simulations** (not production firmware execution or physical silicon tests), and labels any `subq-snap-1.3` `noul` scores strictly as **uncalibrated model signals**.

---

## Headline Benchmark Results (Full Details in [RESULTS.md](RESULTS.md))

### 1. Document Intelligence Cross-Manual Consistency (`RM0090 1,743p + ES0182 45p`, 16 Items, 8 Negative Controls)

| Method / Arm | Context Tokens | Latency | Citations Verified | Binary Action Acc. (TP/8, FP/8) | Exact 4-Class (Macro-F1) | Strict Joint (Exact + Gov. Quote) |
|---|---:|---:|---:|---:|---:|---:|
| **`full` (Savant 1.4 Complete)** | **1,250,949** | **265.5s** | **16/16** | **16/16 (`8/8`, `0/8` FP)** | 13/16 (`0.803`) | **12/16** |
| **`doc_by_doc` (9-Slice Map-Reduce)** | 1,272,358 | 1,153.0s | 16/16 | 13/16 (`8/8`, **`3/8` FP**) | 9/16 (`0.535`) | 7/16 |
| **`window_512k` (512K Cap)** | 569,349 | 288.5s | 15/16 | 11/16 (**`4/8`**, `1/8` FP) | 8/16 (`0.481`) | 7/16 |
| **`bm25_128k` (17-Query BM25)** | 148,465 | 184.7s | 16/16 | 16/16 (`8/8`, `0/8` FP) | **14/16** (`0.867`) | **13/16** |
| **`bm25_32k` (17-Query BM25)** | 38,688 | 125.7s | 16/16 | 16/16 (`8/8`, `0/8` FP) | **14/16** (`0.867`) | **13/16** |
| **`hybrid_128k` (17-Query RRF)** | 149,404 | 257.0s | 15/16 | 16/16 (`8/8`, `0/8` FP) | **14/16** (`0.867`) | 10/16 |

### 2. Historical Firmware & Zero-Hint Sweeps (Transparent Reporting Including Retrieval Wins)

- **Focused 2026 Historical Fixes (`10` cases, `43` runs, filename supplied):** 128K retrieval baselines (`BM25 5/10`, `Hybrid 5/10`, `2-Pass Agentic 5/10`) outperformed `Savant 4M Full` at `reasoning_effort="low"` (`4/10` strict), while `Firmware Only` (no manuals) scored `0/3`.
- **Zero-Hint Whole-Stack Sweeps (`7` runs, no filename supplied):** `BM25 128K` dropped to `0/6` (STM32U5) and `0/3` (STM32H7); `512K`/`1M` caps yielded `0` deep Reference Manual findings; `Savant 4M Full` (`3.73M` tok) surfaced `15/15` citation-verified findings including `6` deep RM0456 findings (with `1/6` planted-bug recall at low effort).
- **Paired Clean Post-Fix Controls (`5` BM25 runs):** **2/5 false alarms** (`h7_spi_txp_tsize` true false positive; `u5_vrefbuf_ready` automated scorer over-credit on separate unfixed issues in the same file).
- **Controlled C11 MMIO Fixtures:** **10/10** author-written C11 fixtures compile cleanly via `ziglang cc` (`clang 22.1.8`) and reproduce `RED -> GREEN` register assertions.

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

### Static Replay Build (GitHub Pages / Offline Static Hosting)

```powershell
cd web
npm ci
npm run build
```

- On **static hosting** (`web/dist`), the UI detects the absence of `/api/health`, labels every trace **`Recorded Simulation Trace`**, and offers a **`Replay Recorded Simulation`** button without ever faking compilation or making failing `/api/mmio-run` requests.
- On the **local FastAPI server** (`python -m siliconproof.server`), the UI detects `/api/health`, enables **`Compile & Run Live C11 Fixture`** via `ziglang cc`, displays compiler errors visibly if any occur, and marks freshly executed runs **`Fresh Live C11 Execution`**.

---

## Repository Structure

```text
silicon-proof/
├── siliconproof/
│   ├── doc_consistency.py   # 6-arm Cross-Manual & Spec-Change Consistency benchmark
│   ├── benchmark.py         # Focused 2026 historical benchmark & paired clean controls
│   ├── whole_stack.py       # Zero-hint multi-driver whole-stack discovery
│   ├── pdf_store.py         # pypdfium2 extraction, verbatim verification, amber highlighting
│   ├── svd_verifier.py      # ARM CMSIS-SVD XML parser & 32-bit register/bitfield resolver
│   ├── mmio_harness.py      # 10 controlled C11 MMIO hardware register simulation fixtures
│   ├── verifier.py          # Multi-layer deterministic citation & ground-truth checks
│   ├── server.py            # Local FastAPI server (/api/health, /api/mmio-run) & static exporter
│   └── corpus_fetch.py      # Downloads official ST PDFs & upstream repos locally
├── cases/
│   ├── doc_consistency_f4.json  # Independently verified 16-item RM0090+ES0182 answer key
│   └── real_2026_cases.json     # 10 post-cutoff 2026 historical Zephyr STM32 fixes
├── results/                 # All saved JSON benchmark outputs (zero fabrication)
├── web/                     # React + TypeScript Hardware X-Ray UI (static & local server)
├── tests/                   # Offline pytest suite (SVD, PDF, evidence taxonomy, 10 C11 probes)
├── JUDGES.md                # 2-minute offline judge walkthrough
├── RESULTS.md               # Complete empirical tables, scorer audit & limitations
├── SUBMISSION.md            # Entry form copy & X launch post draft
└── LICENSE                  # MIT license + official third-party source attribution
```

---

## Official Source Attribution & Redistribution

- **STMicroelectronics PDFs** (`RM0456`, `RM0433`, `RM0090`, `ES0499`, `ES0392`, `ES0491`, `ES0182`) are copyright STMicroelectronics and are **not redistributed** in this repository (ignored via `.gitignore`). Fetch them directly from `st.com` via `python -m siliconproof.corpus_fetch`.
- **ARM CMSIS-SVD XML schemas** (`STM32U575.svd`, `STM32H743x.svd`, `STM32F407.svd`) originate from `cmsis-svd/cmsis-svd-data` with original license headers preserved.
- **Historical firmware snippets** reference upstream Zephyr RTOS commits (Apache-2.0 License).
