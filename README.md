# SiliconProof

[**Open the interactive demo**](https://jahanzaibmohsin9.github.io/silicon-proof/) · [Judge walkthrough](JUDGES.md) · [Benchmark results](RESULTS.md)

**One engineering change. Thousands of pages of silicon documentation. What else needs to change?**

Microcontroller reference manuals span 1,700–3,650 pages plus separate datasheets, silicon errata sheets, application notes, and ARM CMSIS-SVD register blueprints. When a hardware team lowers a core regulator voltage, changes flash frequency, or swaps a package revision, critical constraints collide across unrelated chapters and separate PDFs.

**SiliconProof** feeds complete STMicroelectronics documentation suites (up to **6 official PDFs / `4,183` pages / `3.14M` tokens** in Blind Change-Impact V2 and **`3,702` pages + `101` drivers / `3.73M` tokens** in Whole-Stack Discovery across a **`9,751`-page, 15-PDF corpus**) into **SubQ Savant (`subq-savant-1.4`)** in one blind pass—with **no checklist**, **no subsystem dossier**, and **no answer hints**—then verifies every quotation, source file, and 32-bit SVD register deterministically offline and links each finding to an interactive **7-Step Visual Evidence Chain**, **Side-by-Side Highlighted PDFs**, and **Hardware X-Ray**.

Built for Subquadratic's [Contextmaxxing Competition](https://subq.ai/contextmax) (`#BuiltWithSavant`, `#contest`).

- **Demo Film (`1080p60`, 80s narrated):** [media/siliconproof-demo.mp4](media/siliconproof-demo.mp4) · [Subtitles (.srt)](media/siliconproof-subtitles.srt) · [Thumbnail](media/siliconproof-thumbnail.png)

![SiliconProof 7-Step Evidence Chain showing Side-by-Side highlighted official STMicroelectronics PDFs, competing method miss breakdown, and 6-level provenance](media/change-impact-preview.png)

---

## Flagship Verified Discovery (`U5M-03`, `4,183` Pages / `6` PDFs / `3.14M` Tokens)

**Scenario (`u5_multidoc_unstructured`):** A blind industrial Engineering Change Request supplies raw BOM CSV, pinmux table, linker script, C firmware (`main_telemetry.c`), and **all 6 official STM32U5 PDFs** (`RM0456` 3,651p + `DS13737` 346p + `ES0499` 51p + `AN5373` 47p + `AN5652` 28p + `AN2867` 60p = **`4,183` pages**), lowering core voltage scaling to Range 4 (`0.9 V`) on Silicon Rev U (`0x3007`) while leaving external `OCTOSPI1` NOR memory-mapped writes running at `40 MHz` SDR with `DQSE = 0`.

- **Why Retrieval & Truncated Windows Failed (`0 / 10` non-full baselines succeeded):**
  - `window_512k` (`558K` tok) filled on early `RM0456` chapters (`0 / 11` supported discoveries).
  - **Clarification for the demo film at 00:22** — None of the 10 baselines assembled the required evidence from both documents. [BM25 64K](results/change_impact/u5_multidoc_unstructured__bm25_64k.json) did cite the datasheet table on DS13737 p.286 but missed the erratum on ES0499 p.19. The other nine missed the required datasheet evidence. [See the run comparison](RESULTS.md).
- **What `SubQ Savant 1.4 Full Context` Discovered & How It Was Independently Verified:**
  - `full` (`3.14M`), `full_consolidated` (`3.14M`), and `full_audited` (2-pass KV-cached `3.14M`) all united **3 independent official ST PDFs** (`ES0499 p.19` + `RM0456 p.1068/1098` + `DS13737 p.286/287`) verbatim.
  - **Independent Upstream Corroboration:** Public [`zephyrproject-rtos/zephyr/drivers/flash/flash_stm32_ospi.c`](https://github.com/zephyrproject-rtos/zephyr/blob/main/drivers/flash/flash_stm32_ospi.c#L1049-L1102) lines `1049–1102` explicitly configure `HAL_OSPI_OPTYPE_WRITE_CFG` with `DQSMode = HAL_OSPI_DQS_DISABLE` (`DQSE = 0`) right before `HAL_OSPI_MemoryMapped()` under `CONFIG_SOC_SERIES_STM32U5X` (with line `1462` warning memory-mapped writes are not guaranteed).
  - **ARM CMSIS-SVD + Controlled C11 Probe (`u5m03_octospi_range4_dqse`):** `STM32U575.svd` verifies `OCTOSPI1->WCCR (0x420D1580, DQSE bit 29)` and `PWR->PWR_VOSR (0x4602080C, VOS[17:16])`, and our author-written C11 fixture reproduces the failing invariant (`exit_code = 1`) and patched sequence (`exit_code = 0`).

---

## Architecture & 6-Level Evidence Pipeline

```mermaid
flowchart LR
    A["15 Official ST PDFs (9,751p total across 3 families)<br/>RM0456 + DS13737 + ES0499 + ANs (4,183p U5 suite)<br/>RM0090 + DS8626 + ES0182 + ANs (2,142p F4 suite)<br/>RM0433 + ES0392 + ES0491 + CMSIS-SVD XMLs"] --> B["SubQ Savant 1.4<br/>Single-Pass & 2-Pass KV-Cached Full Context<br/>(max Change-Impact: 4,183p / 3.14M tok)<br/>Topic Consolidation + Mechanical Quote Gate"]
    B --> C1["L1 · PDF Verifier<br/>pypdfium2 verbatim quote +<br/>exact vs relocated page + amber highlight"]
    B --> C2["L2 · Source Ref Verifier<br/>Upstream Zephyr / ST HAL<br/>file + line verification"]
    B --> C3["L3 · Register Verifier<br/>ARM CMSIS-SVD XML<br/>address & 32-bit bitfield mask"]
    C1 & C2 & C3 --> D["L4 · Deterministic Scorer<br/>Zero LLM judge: Pre-frozen SHA-256 keys<br/>+ 5-class miss diagnosis"]
    D --> E["L5 · Controlled C11 Fixtures<br/>11 author-written MMIO probes<br/>compiled via ziglang cc (RED -> GREEN)"]
    E --> F["Interactive UI (Zero-Key Static / Live Local)<br/>7-Step Evidence Chain · Side-by-Side PDFs<br/>Hardware X-Ray · Method Failure Diagnosis<br/>L6 Physical Silicon = Explicitly Unconfirmed"]
```

---

## Complete Headline Benchmark Summary (All 28 V2 Runs + 82 Prior Runs in [RESULTS.md](RESULTS.md))

### 1. Blind Multi-Document Unstructured V2 (`u5_multidoc_unstructured` **`4,183p`** + `f4_multidoc_unstructured` **`2,142p`**)

| Method | Group | U5 (`4,183p · 3.14M`) Supported (R) | U5 Prec / F1 | U5 Exact Dec | U5 Valid Cites | F4 (`2,142p · 1.48M`) Supported (R) | F4 NC-FP |
|---|---|---:|---:|---:|---:|---:|---:|
| **`full_audited`** (2-Pass KV) | V2-B Full | **7/11 (63.6%)** | **63.6% / 0.6364** | 9/11 | **70/70 (100%)** | 5/10 (50.0%) | **0/5** |
| **`full_consolidated`** | V2-B Full | **6/11 (54.5%)** | 54.5% / 0.5455 | 9/11 | **63/63 (100%)** | 4/10 (40.0%) | **0/5** |
| **`full` (`low`)** | V2-A Full | **6/11 (54.5%)** | 50.0% / 0.5217 | 10/11 | **31/31 (100%)** | 6/10 (60.0%) | **0/5** |
| **`full_medium`** | V2-A Full | **6/11 (54.5%)** | 25.0% / 0.3429 | **11/11** | 75/77 (97.4%) | 5/10 (50.0%) | **0/5** |
| `section_aware_v2` | V2-B Retr | 4/11 (36.4%) | 44.4% / 0.4000 | 9/11 | 29/29 (100%) | 3/10 (30.0%) | 1/5 |
| `bm25_128k_expanded` | V2-A Retr | 5/11 (45.5%) | 21.7% / 0.2941 | 10/11 | 66/69 (95.7%) | 4/10 (40.0%) | 1/5 |
| `bm25_128k_v2` | V2-B Retr | 3/11 (27.3%) | 37.5% / 0.3158 | 8/11 | 38/38 (100%) | 5/10 (50.0%) | 1/5 |
| `iterative_agentic` (2-Pass) | V2-A Retr | 3/11 (27.3%) | 17.6% / 0.2143 | **11/11** | 45/47 (95.7%) | **7/10 (70.0%)** | **0/5** |
| `iterative_agentic_v2` | V2-B Retr | 3/11 (27.3%) | 25.0% / 0.2609 | 8/11 | 46/46 (100%) | 5/10 (50.0%) | 1/5 |
| `domain_aware_errata_rag` | V2-A Retr | 4/11 (36.4%) | 19.1% / 0.2500 | 10/11 | 59/60 (98.3%) | 3/10 (30.0%) | **0/5** |
| `hybrid_128k` (RRF) | V2-A Retr | 4/11 (36.4%) | 15.4% / 0.2162 | 10/11 | 61/63 (96.8%) | 4/10 (40.0%) | 1/5 |
| `window_512k` (Truncated) | Trunc | **0/11 (0.0%)** | 0.0% / 0.0000 | 7/11 | 21/22 (95.5%) | **0/10 (0.0%)** | **0/5** |

- **Scale Crossover Proved Fairly:** On the smaller `2,142p` STM32F4 V2 suite, 2-pass `iterative_agentic` reached `7/10` vs `full` `6/10`. Once the blind multi-doc packet doubled to **`4,183` pages** (`STM32U5` V2), **`full_audited` reached `7/11` (`0.6364` F1, `70/70` citations, `0/4` NC-FP)** while every retrieval method saturated below `45.5%` recall (`<= 0.4000` F1) and `window_512k` collapsed to `0/11` (`0.0%`).

### 2. Full Project Corpus & Token Ledger (`110` Saved Runs, `98.74M` Input Tokens, `$0.00`)
- **Zero-Hint Whole-Stack Discovery (`7` sweeps) + ST HAL Corroboration:** Full `3.73M` surfaced **5 confirmed deep `RM0456` findings** (`U5-08`/`U5-09` DMA `SUSPF`, `U5-10` VREFBUF `ASV` corroborated in `stm32u5xx-hal-driver` & Zephyr) missed by `0/4` retrieval/truncated baselines.
- **Controlled C11 MMIO Fixtures (`11 / 11` RED → GREEN):** Author-written C11 register probes compiled cleanly via `ziglang cc` (clearly distinguished from physical silicon).
- **100% Zero-API-Cost Audit (`110` saved runs / `135` calls):** `98,741,052` input tokens (`22,848,512` cached tokens via `prompt_cache_key`), `$0.00` verified competition tier.

---

## Quick Start (Zero API Key Required)

See [JUDGES.md](JUDGES.md) for the complete 2-minute offline walkthrough.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m siliconproof.server
```

Open `http://127.0.0.1:8851` (or serve `web/dist` statically — detects zero-backend static hosting automatically, replays all recorded traces, never fakes live compilation or makes failing API calls).

---

## Official Source Attribution & Redistribution

- **STMicroelectronics PDFs** (`15` PDFs totaling `9,751` pages) are copyright STMicroelectronics and are **not redistributed** in this repository (ignored via `.gitignore`). Fetch them from `st.com` via `python -m siliconproof.corpus_fetch stm32u5 stm32h7 stm32f4 shared`.
- **ARM CMSIS-SVD XML schemas** (`STM32U575.svd`, `STM32H743x.svd`, `STM32F407.svd`) originate from `cmsis-svd/cmsis-svd-data` with original license headers preserved.
- **Firmware references** cite upstream `zephyrproject-rtos/zephyr` (Apache-2.0) and `STMicroelectronics/stm32u5xx-hal-driver` (BSD-3-Clause).
