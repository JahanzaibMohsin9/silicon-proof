# SiliconProof

**One engineering change. Thousands of pages of silicon documentation. What else needs to change?**

Microcontroller reference manuals span 1,700–3,650 pages plus separate datasheets, errata sheets, application notes, and ARM CMSIS-SVD schemas. When a hardware team lowers a supply rail, changes flash frequency, or swaps a package/crystal revision, critical constraints collide across unrelated chapters and separate PDFs.

**SiliconProof** feeds complete STMicroelectronics documentation suites (up to **6 official PDFs / 4,183 pages / 3.14M tokens** in Blind Change-Impact V2 and **3,702 pages + 101 drivers / 3.73M tokens** in Whole-Stack Discovery) into **SubQ Savant (`subq-savant-1.4`)** in a single blind pass—with **no checklist**, **no subsystem dossier**, and **no answer hints**—then verifies every quotation, source file, and 32-bit SVD register deterministically offline and links each finding to a **7-Step Visual Evidence Chain** and **Hardware X-Ray** inspector.

Built for Subquadratic's [Contextmaxxing Competition](https://subq.ai/contextmax) (`#BuiltWithSavant`, `#contest`).

![SiliconProof 7-Step Evidence Chain showing Side-by-Side highlighted official STMicroelectronics PDFs, competing method miss breakdown, and 6-level provenance](media/change-impact-preview.png)

---

## Flagship Verified Discovery (`U5M-03`, `4,183` Pages / `6` Official PDFs / `3.14M` Tokens)

**Scenario (`u5_multidoc_unstructured`):** A blind industrial Engineering Change Request supplies raw BOM CSV, pinmux table, linker script, C firmware (`main_telemetry.c`), and **all 6 official STM32U5 PDFs** (`RM0456` 3,651p + `DS13737` 346p + `ES0499` 51p + `AN5373` 47p + `AN5652` 28p + `AN2867` 60p = **4,183 pages**), lowering VOS to Range 4 (`24 MHz`) on Silicon Rev U (`0x3007`) with `OCTOSPI1` left running memory-mapped `40 MHz` SDR writes (`DQSE = 0`).

- **Why Retrieval & Truncated Windows Miss It (`0 / 7` baselines succeeded):**
  - `window_512k` (`558K` tok) fills on early `RM0456` chapters (`0/11` supported discoveries).
  - All 6 tuned retrieval baselines (`bm25_64k`, `bm25_128k_expanded`, `section_aware_128k`, `hybrid_128k`, `domain_aware_errata_rag`, `iterative_agentic`) retrieved **`ES0499 §2.6.1 p.19`** (`DQSE=0` write fault), yet **0 / 6** ever retrieved **`DS13737 p.286`** showing that switching to VOS Range 4 simultaneously slashes `OCTOSPI1` max frequency from `100 MHz` down to **`24 MHz`** (`< 40 MHz`)!
- **What `SubQ Savant 1.4 Full Context` (`3,137,796` input tokens, `1` request) Found:**
  - Read the raw C config alongside all 4,183 pages and linked **three distinct official PDFs** in one finding (`U5M-03`): **`ES0499 p.19`** + **`RM0456 p.1098`** + **`DS13737 p.286`**, scoring **`6/11` (`54.5%`)**, **`50.0%` precision**, **`0.522 F1`**, **`0/4` negative-control false alarms**, and **`31/31` (`100%`) verbatim-verified citations**—beating EVERY retrieval and truncated baseline on precision, F1, and citation accuracy (`0.522` vs. next best `0.308` `section_aware_128k` / `0.294` `bm25_128k_expanded` / `0.214` `iterative_agentic` / `0.000` `window_512k`).
  - With `reasoning_effort="medium"` (`full_medium`), Savant achieved **`21/21` (`100%`) exact engineering decisions** across both V2 scenarios (`0/9` false alarms, `127/131` = `96.9%` valid citations) and discovered additional verified errata (`ES0499` MSI wakeup jitter, ADC/DAC1 Stop kernel clocks).

---

## Architecture & 6-Level Evidence Pipeline

```mermaid
flowchart LR
    A["15 Official ST PDFs (9,751p total across 3 families)<br/>RM0456 + DS13737 + ES0499 + ANs (4,183p U5 suite)<br/>RM0090 + DS8626 + ES0182 + ANs (2,142p F4 suite)<br/>RM0433 + ES0392 + ES0491 + CMSIS-SVD XMLs"] --> B["SubQ Savant 1.4<br/>Single-Pass 1.48M–3.73M Context<br/>(max Change-Impact: 4,183p / 3.14M tok)<br/>Strict JSON Schema + prompt_cache_key"]
    B --> C1["L1 · PDF Verifier<br/>pypdfium2 verbatim quote +<br/>exact vs relocated page + amber highlight"]
    B --> C2["L2 · Source Ref Verifier<br/>Exact file + line match<br/>against repo snapshot"]
    B --> C3["L3 · Register Verifier<br/>ARM CMSIS-SVD XML<br/>address & 32-bit bitfield mask"]
    C1 & C2 & C3 --> D["L4 · Deterministic Scorer<br/>Zero LLM judge: Pre-frozen SHA-256 keys<br/>+ upstream ST HAL/Zephyr commits + 5-class miss diagnosis"]
    D --> E["L5 · Controlled C11 Fixtures<br/>10 author-written MMIO probes<br/>compiled via ziglang cc (RED -> GREEN)"]
    E --> F["Interactive UI (Zero-Key Static / Live Local)<br/>7-Step Evidence Chain · Side-by-Side PDFs<br/>Hardware X-Ray · Method Failure Diagnosis<br/>L6 Physical Silicon = Explicitly Unconfirmed"]
```

---

## Complete Headline Benchmark Summary (Details & All Shortfalls in [RESULTS.md](RESULTS.md))

### 1. Blind Multi-Document Unstructured V2 (`18` Runs across `9` Methods, `6,325` Pages)
Models receive ONLY unstructured BOM CSV, pinmux, linker script, C code, raw ECO, and **6 PDFs per family**. Combined `v2.1` (`21` items across `u5_multidoc_unstructured` 4,183p + `f4_multidoc_unstructured` 2,142p; `v2.0` pre-audit columns also in [RESULTS.md](RESULTS.md)):

| Method | U5 (`4,183p · 3.14M`) `v2.1` R (`v2.0`) | U5 `v2.1` Prec / adjP / F1 | F4 (`2,142p · 1.48M`) `v2.1` R (`v2.0`) | Combined `v2.1` (21 Items) | Exact Dec (21) | NC-FP (9 Traps) | Valid Citations |
|---|---:|---:|---:|---:|---:|---:|---:|
| **`full` (Savant 1.4 `low`)** | **6/11 (54.5%)** (`4/11`) | **50.0% / 50.0% / 0.522** | 6/10 (60.0%) (`4/10`) | **12/21 (57.1%)** | 19/21 | **0/9** | **80/84 (95.2%)** |
| **`full_medium` (`medium`)** | **6/11 (54.5%)** (`4/11`) | 25.0% / 40.0% / 0.343 | 5/10 (50.0%) (`5/10`) | 11/21 (52.4%) | **21/21 (100%)** | **0/9** | **127/131 (96.9%)** |
| `iterative_agentic` (2-Pass 128K) | 3/11 (27.3%) (`2/11`) | 17.6% / 20.0% / 0.214 | **7/10 (70.0%)** (`6/10`) | 10/21 (47.6%) | **21/21 (100%)** | **0/9** | 103/106 (97.2%) |
| `bm25_128k_expanded` | 5/11 (45.5%) (`5/11`) | 21.7% / 25.0% / 0.294 | 4/10 (40.0%) (`4/10`) | 9/21 (42.9%) | 18/21 | 1/9 | 102/106 (96.2%) |
| `hybrid_128k` (RRF) | 4/11 (36.4%) (`3/11`) | 15.4% / 19.1% / 0.216 | 4/10 (40.0%) (`3/10`) | 8/21 (38.1%) | 18/21 | 1/9 | 110/117 (94.0%) |
| `domain_aware_errata_rag` | 4/11 (36.4%) (`3/11`) | 19.1% / 22.2% / 0.250 | 3/10 (30.0%) (`3/10`) | 7/21 (33.3%) | 19/21 | **0/9** | **110/111 (99.1%)** |
| `bm25_64k` | 3/11 (27.3%) (`3/11`) | 16.7% / 18.8% / 0.207 | 4/10 (40.0%) (`4/10`) | 7/21 (33.3%) | 18/21 | **0/9** | 78/81 (96.3%) |
| `section_aware_128k` | 4/11 (36.4%) (`4/11`) | 26.7% / 28.6% / 0.308 | 2/10 (20.0%) (`2/10`) | 6/21 (28.6%) | 19/21 | **0/9** | 71/80 (88.8%) |
| `window_512k` (Truncated) | **0/11 (0.0%)** (`0/11`) | 0.0% / 0.0% / 0.000 | **0/10 (0.0%)** (`0/10`) | **0/21 (0.0%)** | 13/21 | **0/9** | 53/55 (96.4%) |

### 2. Blind V1 Dossiers + 4 Supplementary Evaluations (`100` Total Saved Runs, `83.85M` Input Tokens, `$0.00`)
- **Blind V1 Dossier Suite (`17` runs, uniform scorer):** Full `1.25M` led `f4_vdd20_blind` on `adjP` (`62.5%`, `10/12` supported, `0/7` NC-FP vs `6/12` on `window_512k` and `29.0%` F1 on `doc_by_doc`), while structured headings allowed 128K retrieval to match/beat `2.81M` Full on `u5_rev_u_lowpower_blind` (`0.741` vs `0.643` F1).
- **Zero-Hint Whole-Stack Discovery (`7` runs) + Upstream ST HAL/Zephyr Corroboration:** On `101` drivers + `3,651` `RM0456` pages with zero hints, Full `3.73M` surfaced **5 confirmed deep `RM0456` findings** (`U5-08`, `U5-09` `GPDMA SUSPF` and `U5-10` `VREFBUF ASV` independently corroborated against public `STMicroelectronics/stm32u5xx-hal-driver` & Zephyr upstream drivers), vs **`0/6`** in `BM25 128K`, `Hybrid 128K`, `512K`, and `1M` windows.
- **Focused 2026 Historical Fixes (`43` runs) & Clean Controls (`5` runs):** When the driver filename is given upfront, `128K` retrieval reached `5/10` strict vs `4/10` `full` (`effort=low`) and `0/3` `firmware_only` (`2/5` control false alarms).
- **Controlled C11 MMIO Fixtures (`10 / 10` RED → GREEN):** Author-written C11 register simulations compiled via `ziglang cc` (clearly separated from production firmware and physical silicon).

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

- On **static hosting**, the UI detects the absence of `/api/health`, labels every trace **`Recorded Simulation Trace`**, offers **`Replay Recorded Simulation`** (no failed `/api/mmio-run` calls), and disables live custom Savant audits cleanly.
- On the **local FastAPI server**, the UI enables genuine live `ziglang cc` compilation for the 10 controlled C11 fixtures and guarded custom 6-PDF local audits when `SUBQ_API_KEY` is configured.

---

## Official Source Attribution & Redistribution

- **STMicroelectronics PDFs** (`15` PDFs totaling `9,751` pages) are copyright STMicroelectronics and are **not redistributed** in this repository (ignored via `.gitignore`). Fetch them directly from `st.com` via `python -m siliconproof.corpus_fetch stm32u5 stm32h7 stm32f4 shared`.
- **ARM CMSIS-SVD XML schemas** (`STM32U575.svd`, `STM32H743x.svd`, `STM32F407.svd`) originate from `cmsis-svd/cmsis-svd-data` with original license headers preserved.
- **Historical firmware references** cite upstream `zephyrproject-rtos/zephyr` and `STMicroelectronics/stm32u5xx-hal-driver` commits (Apache-2.0 / BSD-3-Clause).
