# SiliconProof — 2-Minute Offline Judge Walkthrough

Every benchmark result, highlighted STMicroelectronics PDF crop, ARM CMSIS-SVD register schema, and controlled C11 MMIO simulation trace in this repository can be audited **offline with zero API keys**.

## 1. Run Deterministic Verifiers, Multi-Doc Blind Scorer Tests & 10 C11 Fixtures (20 seconds)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

What this verifies locally (zero API key required):
1. Normalizes and verifies verbatim quotes against PDF page text (`siliconproof/pdf_store.py`).
2. Resolves official ARM CMSIS-SVD schemas (`STM32U575.svd`, `STM32H743x.svd`, `STM32F407.svd`), including `derivedFrom` peripherals, bracket bit-slices, and indexed register templates (`siliconproof/svd_verifier.py`).
3. Enforces the 6-level evidence taxonomy (`citations_verified` separated from `historical_ref_matched`, `simulated_behavior_reproduced`, and `physical_hardware_confirmed = False`).
4. Verifies the Blind Change-Impact V1 + V2 Multi-Doc deterministic scorer (`required_evidence_groups` joint-PDF requirement, `adjusted_discovery_precision`, AND-of-ORs negative-control traps, 5-class miss diagnosis).
5. Compiles **10 author-written C11 MMIO simulation fixtures** natively via `ziglang cc` (`clang 22.1.8`) and verifies each pre-fix vs. patched register sequence (`RED -> GREEN`). *Note: these are controlled C11 register simulations, not execution of production Zephyr binaries or physical silicon tests.*

## 2. Launch the Interactive UI (Zero API Key)

```powershell
.\.venv\Scripts\python.exe -m siliconproof.server
```

Open `http://127.0.0.1:8851` (or serve the static bundle `web/dist` with any static HTTP server — zero backend needed):

1. **Change Impact (Default Landing Screen — 10-second entry):**
   - Lands directly on **`u5_multidoc_unstructured` (`4,183` pages across `6` official ST PDFs, `3.14M` input tokens)** with flagship item **`U5M-03`** (`OCTOSPI1` at `40 MHz` in Range 4 with `DQSE=0`) preselected.
   - Click **Inspect Blind ECR & Baseline** to view the exact unstructured BOM CSV, pinmux table, C code, and raw ECO sent to every method (zero checklists, zero subsystem headings, zero answer hints).
   - View **Side-by-Side Highlighted Official PDFs (`DS13737 p.286` + `ES0499 p.19`)** next to the **7-Step Visual Evidence Chain** and click **What Every Evaluated Method Found, Missed, or Misdiagnosed** to see why **`0/7` non-full baselines** recovered **`DS13737 p.286`** while **`full` (`3.14M` tokens)** unified all 3 PDFs cleanly (`ES0499 p.19 + RM0456 p.1098 + DS13737 p.286`).
   - Switch between **`u5_multidoc_unstructured` (V2)**, **`f4_multidoc_unstructured` (V2)**, **`f4_vdd20_blind` (V1)**, and **`u5_rev_u_lowpower_blind` (V1)**, inspect `full_medium` (`21/21 = 100%` exact decisions), or click **Download Benchmark JSON**.
2. **Hardware X-Ray:** Follow 4 guided historical 2026 Zephyr fixes through highlighted PDF → before/after source diff → interactive 32-bit CMSIS-SVD register bitmap (click any bit cell) → controlled C11 simulation (**Compile & Run Live C11 Fixture** on local server; **Replay Recorded Simulation** on static hosting) → 6-level provenance checklist.
3. **Benchmarks:** Inspect V1/V2 results, `Evaluation 1–4`, the **Public Competition Landscape Comparison** (`Faultline`, `ClauseWake`, `Resident`, `RecallRadar`, `SiliconProof`), and **Pooled Source Adjudication of Deep `RM0456` Findings** (including `STMicroelectronics/stm32u5xx-hal-driver` & Zephyr upstream corroboration on `U5-08`, `U5-09`, `U5-10`).
4. **C11 Simulations & Verification Protocol:** Inspect all 10 author-written C11 fixtures and the full automated scorer limitation audit.

## 3. Reproduce Live Savant 1.4 Evaluations (Optional, Requires `SUBQ_API_KEY`)

```powershell
# Download all 15 official STMicroelectronics PDFs (9,751p total) & upstream repos locally
.\.venv\Scripts\python.exe -m siliconproof.corpus_fetch stm32u5 stm32h7 stm32f4 shared

# Verify & freeze blind Change-Impact answer keys (zero API calls)
.\.venv\Scripts\python.exe -m siliconproof.change_impact --freeze-only

# Run V2 Multi-Doc Unstructured Blind Change-Impact benchmark
.\.venv\Scripts\python.exe -m siliconproof.change_impact --scenarios u5_multidoc_unstructured f4_multidoc_unstructured --effort low
.\.venv\Scripts\python.exe -m siliconproof.change_impact --scenarios u5_multidoc_unstructured f4_multidoc_unstructured --methods full_medium --effort medium

# Rescore all 35 saved V1+V2 blind runs uniformly & rebuild web bundle (zero API calls)
.\.venv\Scripts\python.exe -m siliconproof.change_impact --rescore-only
.\.venv\Scripts\python.exe -m siliconproof.server --export
```
