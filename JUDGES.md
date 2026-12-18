# SiliconProof — 2-Minute Judge Walkthrough

Every benchmark result, highlighted STMicroelectronics PDF page crop, CMSIS-SVD register schema, and controlled C11 MMIO simulation trace in this repository can be audited **offline with zero API keys**.

## 1. Run Deterministic Verifiers, Answer-Key Check & 10 C11 Simulation Fixtures (20 seconds)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

What this verifies locally (zero API key required):
1. Normalizes and verifies verbatim quotes against PDF page text (`siliconproof/pdf_store.py`).
2. Resolves official ARM CMSIS-SVD hardware schemas (`STM32U575.svd`, `STM32H743x.svd`, `STM32F407.svd`) including `derivedFrom` peripherals, bracket bit-slices, and indexed register templates (`siliconproof/svd_verifier.py`).
3. Checks the 6-level evidence taxonomy (`citations_verified` separated from `historical_ref_matched`, `simulated_behavior_reproduced`, and `physical_hardware_confirmed = False`).
4. Verifies all **16/16** reference quotes in the Document Intelligence Consistency answer key against `RM0090` + `ES0182` (when local PDFs are present).
5. Compiles **10 author-written C11 MMIO simulation fixtures** natively via `clang 22.1.8` (`ziglang cc`) and executes each pre-fix vs. patched register sequence (`RED -> GREEN`). *Note: these are controlled C11 register simulations, not execution of production Zephyr binaries or physical silicon tests.*

## 2. Launch the Interactive Hardware X-Ray UI (Zero API key)

```powershell
.\.venv\Scripts\python.exe -m siliconproof.server
```

Open `http://127.0.0.1:8851` (or open the static build `web/dist` via any static web server):
- **Hardware X-Ray (First Screen):** Follow any of 4 guided historical examples through a connected 5-step evidence chain:
  1. Official STMicroelectronics PDF page with the exact governing passage visually highlighted in amber.
  2. Historical before/after source diff & upstream commit reference.
  3. Interactive 32-bit ARM CMSIS-SVD register bitmap (click any bit to inspect mask, access, and definition).
  4. Controlled C11 simulation trace (**Live `ziglang cc` compilation** on local server; **Replay Recorded Simulation** on static hosting — never fakes compilation!).
  5. 6-level Evidence & Provenance checklist clearly stating what is verified and what is not tested on physical silicon.
- **Benchmarks:** Inspect exact denominators, token counts, Citation Accuracy vs. Engineering Verdict Accuracy, negative-control false alarms, and retrieval wins across:
  - **Evaluation 1:** Document Intelligence Cross-Manual & Spec-Change Consistency (`RM0090 1,743p + ES0182 45p`, 16 requirements, 8 negative controls).
  - **Evaluation 2:** Focused 2026 Historical Firmware Benchmark (10 cases, 43 runs — including where 128K retrieval outperformed 4M low-effort full context).
  - **Evaluation 3:** Zero-Hint Whole-Stack Discovery (no filename query).
  - **Evaluation 4:** Paired Clean Post-Fix Controls (explicitly reporting 2/5 false alarms).
- **C11 Simulations:** Inspect and execute (local server) or replay (static mode) all 10 author-written C11 fixtures.
- **Verification Protocol:** Review the 6-level evidence taxonomy and automated scorer limitations.

## 3. Reproduce Live Savant 1.4 Evaluations (Optional, Requires `SUBQ_API_KEY`)

```powershell
.\.venv\Scripts\python.exe -m siliconproof.corpus_fetch stm32u5 stm32h7 stm32f4
.\.venv\Scripts\python.exe -m siliconproof.doc_consistency --verify-key-only
.\.venv\Scripts\python.exe -m siliconproof.doc_consistency --arms bm25_32k bm25_128k hybrid_128k window_512k doc_by_doc full
.\.venv\Scripts\python.exe -m siliconproof.whole_stack --arms full window_1m window_512k hybrid_128k bm25_128k --snap
.\.venv\Scripts\python.exe -m siliconproof.benchmark --snap
.\.venv\Scripts\python.exe -m siliconproof.benchmark --controls --arms bm25_128k
.\.venv\Scripts\python.exe -m siliconproof.server --export
```
