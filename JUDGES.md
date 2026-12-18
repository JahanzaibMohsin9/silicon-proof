# SiliconProof — 2-Minute Offline Judge Walkthrough

Every benchmark result, highlighted STMicroelectronics PDF crop, ARM CMSIS-SVD register schema, and controlled C11 MMIO simulation trace in this repository can be audited **offline with zero API keys**.

## 1. Run Deterministic Verifiers, Blind Scorer Tests & 11 C11 Fixtures (35 seconds)

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pytest -q
```

What this verifies locally (zero API key required):
1. Normalizes and verifies verbatim quotes against PDF page text (`siliconproof/pdf_store.py`).
2. Resolves official ARM CMSIS-SVD schemas (`STM32U575.svd`, `STM32H743x.svd`, `STM32F407.svd`), including `derivedFrom` peripherals, bracket bit-slices, and indexed register templates (`siliconproof/svd_verifier.py`).
3. Enforces the 6-level evidence taxonomy (`citations_verified` separated from `historical_ref_matched`, `simulated_behavior_reproduced`, and `physical_hardware_confirmed = False`).
4. Verifies the Blind Change-Impact V1 + V2-A + V2-B deterministic scorer (`required_evidence_groups` joint-PDF requirement, `adjusted_discovery_precision`, mechanical quote gate, AND-of-ORs negative-control traps, 5-class miss diagnosis).
5. Compiles **11 author-written C11 MMIO simulation fixtures** (including **`u5m03_octospi_range4_dqse`**) natively via `ziglang cc` (`clang 22.1.8`) and verifies each pre-fix vs. patched register sequence (`RED -> GREEN`). *Note: these are controlled C11 register simulations, not execution of production Zephyr binaries or physical silicon tests.*

## 2. Launch the Interactive UI (Zero API Key)

```powershell
.\.venv\Scripts\python.exe -m siliconproof.server
```

Open `http://127.0.0.1:8851` (or serve the static bundle `web/dist` with any static HTTP server — zero backend needed):

1. **Change Impact (Default Landing Screen — 10-second entry):**
   - Lands directly on **`u5_multidoc_unstructured` (`4,183` pages across `6` official ST PDFs, `3.14M` input tokens)** with flagship item **`U5M-03`** (`OCTOSPI1` at `40 MHz` in Range 4 with `DQSE=0`) and its plain-English **3-Document Puzzle Explainer** preloaded.
   - Click **Inspect Blind ECR & Baseline** to see the exact unstructured BOM CSV, pinmux table, linker script, C code, and raw ECO sent to all 14 methods (zero checklists, zero subsystem headings, zero answer hints).
   - View **Side-by-Side Highlighted Official PDFs (`DS13737 p.286` + `ES0499 p.19`)** next to the **7-Step Visual Evidence Chain** (including Step 7's upstream `zephyr/drivers/flash/flash_stm32_ospi.c:1049-1102` corroboration and `u5m03_octospi_range4_dqse` C11 proof) and compare `Savant 1.4 Full Context (2-Pass KV-Audited: 7/11, 0.636 F1, 70/70 citations)` against all baselines (`0/10` baselines solved `U5M-03`).
   - Switch between **`u5_multidoc_unstructured` (V2)**, **`f4_multidoc_unstructured` (V2)**, **`f4_vdd20_blind` (V1)**, and **`u5_rev_u_lowpower_blind` (V1)**, or click **Download Benchmark JSON**.
2. **Hardware X-Ray:** Follow 4 guided historical 2026 Zephyr fixes through highlighted PDF → before/after source diff → interactive 32-bit CMSIS-SVD register bitmap (click any bit cell) → controlled C11 simulation (**Compile & Run Live C11 Fixture** on local server; **Replay Recorded Simulation** on static hosting) → 6-level provenance checklist.
3. **Benchmarks:** Inspect V1/V2 results, `Evaluation 1–4`, the **Public Competition Landscape Comparison** (`Faultline`, `ClauseWake`, `Resident`, `Spall`, `RecallRadar`, `DriftRead`, `SiliconProof`), and **Pooled Source Adjudication of Deep `RM0456` Findings**.
4. **C11 Simulations (11) & Verification Protocol:** Inspect all 11 author-written C11 fixtures and the full automated scorer limitation audit.

## 3. Reproduce Live Savant 1.4 Evaluations (Optional, Requires `SUBQ_API_KEY`)

```powershell
# Download all 15 official STMicroelectronics PDFs (9,751p total) & upstream repos locally
.\.venv\Scripts\python.exe -m siliconproof.corpus_fetch stm32u5 stm32h7 stm32f4 shared

# Verify & freeze blind Change-Impact answer keys (zero API calls)
.\.venv\Scripts\python.exe -m siliconproof.change_impact --freeze-only

# Run V2-A and V2-B Blind Multi-Doc benchmarks
.\.venv\Scripts\python.exe -m siliconproof.change_impact --scenarios u5_multidoc_unstructured f4_multidoc_unstructured --methods bm25_64k bm25_128k_expanded hybrid_128k section_aware_128k domain_aware_errata_rag iterative_agentic window_512k full --effort low
.\.venv\Scripts\python.exe -m siliconproof.change_impact --scenarios u5_multidoc_unstructured f4_multidoc_unstructured --methods bm25_128k_v2 iterative_agentic_v2 section_aware_v2 full_consolidated full_audited

# Rescore all 45 saved V1+V2 blind runs uniformly & rebuild web bundle (zero API calls)
.\.venv\Scripts\python.exe -m siliconproof.change_impact --rescore-only
.\.venv\Scripts\python.exe -m siliconproof.server --export
```
