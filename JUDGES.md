# SiliconProof — 2-Minute Offline Judge Walkthrough

Every benchmark result, highlighted STMicroelectronics PDF crop, ARM CMSIS-SVD register schema, and controlled C11 MMIO simulation trace in this repository can be audited **offline with zero API keys**.

## 1. Run Deterministic Verifiers, Blind Scorer Tests & 10 C11 Fixtures (20 seconds)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

What this verifies locally (zero API key required):
1. Normalizes and verifies verbatim quotes against PDF page text (`siliconproof/pdf_store.py`).
2. Resolves official ARM CMSIS-SVD schemas (`STM32U575.svd`, `STM32H743x.svd`, `STM32F407.svd`), including `derivedFrom` peripherals, bracket bit-slices, and indexed register templates (`siliconproof/svd_verifier.py`).
3. Enforces the 6-level evidence taxonomy (`citations_verified` separated from `historical_ref_matched`, `simulated_behavior_reproduced`, and `physical_hardware_confirmed = False`).
4. Verifies the Blind Change-Impact deterministic scorer and 5-class miss taxonomy (`evidence_not_retrieved`, `retrieved_but_misunderstood`, `applicability_missed`, `cross_doc_missed`, `improperly_cited`).
5. Compiles **10 author-written C11 MMIO simulation fixtures** natively via `ziglang cc` (`clang 22.1.8`) and verifies each pre-fix vs. patched register sequence (`RED -> GREEN`). *Note: these are controlled C11 register simulations, not execution of production Zephyr binaries or physical silicon tests.*

## 2. Launch the Interactive UI (Zero API Key)

```powershell
.\.venv\Scripts\python.exe -m siliconproof.server
```

Open `http://127.0.0.1:8851` (or serve the static bundle `web/dist` with any static HTTP server — zero backend needed):

1. **Change Impact (Default Landing Screen — 10-second entry):**
   - Switch between **S1 (`STM32F407` Rev-B, `1,788p`)** and **S2 (`STM32U575` Rev U, `3,702p`)**.
   - Click **Inspect Blind ECR & Baseline** to see the exact blind model input (zero checklist, zero finding counts, zero errata hints).
   - Click any finding (e.g., **`F4-CI-06`** for the `VDD = 2.0 V` vs `3.3 V I2C` `ES0182 p.24` cross-document conflict, or **`F4-CI-01`** to switch between multiple highlighted PDF pages).
   - Follow the **7-Step Visual Evidence Chain** on the left alongside the **amber-highlighted official STMicroelectronics PDF** (click **Zoom Full Page** for lightbox view).
   - Click any card under **What Every Evaluated Method Found, Missed, or Misdiagnosed** (e.g., **`Truncated 512K Window`**) to inspect that method's exact reasoning or failure class (`Governing evidence never retrieved`) inside the 7-step chain.
   - Inspect the full comparison table and click **Download Benchmark JSON** to download the raw + scored scenario artifact.
2. **Hardware X-Ray:** Follow 4 guided historical 2026 Zephyr fixes through highlighted PDF → before/after source diff → interactive 32-bit CMSIS-SVD register bitmap (click any bit cell) → controlled C11 simulation (**Compile & Run Live C11 Fixture** on local server; **Replay Recorded Simulation** on static hosting) → 6-level provenance checklist.
3. **Benchmarks:** Inspect all 4 supplementary evaluations with exact denominators, retrieval wins, negative-control false alarms, and the **Pooled Source Adjudication of the 6 Deep `RM0456` Findings** (click **View PDF** on any finding).
4. **C11 Simulations & Verification Protocol:** Inspect all 10 author-written C11 fixtures and the full automated scorer limitation audit.

## 3. Reproduce Live Savant 1.4 Evaluations (Optional, Requires `SUBQ_API_KEY`)

```powershell
# Download official STMicroelectronics PDFs & upstream repos locally
.\.venv\Scripts\python.exe -m siliconproof.corpus_fetch stm32u5 stm32h7 stm32f4

# Verify & freeze blind Change-Impact answer keys (zero API calls)
.\.venv\Scripts\python.exe -m siliconproof.change_impact --freeze-only

# Run Flagship Blind Engineering Change-Impact benchmark (all 9 methods)
.\.venv\Scripts\python.exe -m siliconproof.change_impact --scenarios f4_vdd20_blind u5_rev_u_lowpower_blind --effort low

# Rescore all saved blind runs uniformly (zero API calls)
.\.venv\Scripts\python.exe -m siliconproof.change_impact --rescore-only

# Run Supplementary Evaluations (16-item Doc Consistency, Zero-Hint Whole-Stack, Focused 2026, Clean Controls)
.\.venv\Scripts\python.exe -m siliconproof.doc_consistency --verify-key-only
.\.venv\Scripts\python.exe -m siliconproof.doc_consistency --arms bm25_32k bm25_128k hybrid_128k window_512k doc_by_doc full
.\.venv\Scripts\python.exe -m siliconproof.whole_stack --arms full window_1m window_512k hybrid_128k bm25_128k --snap
.\.venv\Scripts\python.exe -m siliconproof.benchmark --snap
.\.venv\Scripts\python.exe -m siliconproof.benchmark --controls --arms bm25_128k

# Repackage static web bundle
.\.venv\Scripts\python.exe -m siliconproof.server --export
```
