# SiliconProof — Contextmaxxing Competition Submission Kit

> **Note:** Do not auto-submit or auto-post. Replace `<REPO_URL>` and `<DEMO_URL>` with your published GitHub repository and GitHub Pages URLs after pushing and enabling GitHub Pages.

---

## 1. Entry Form Copy (`subq.ai/contextmax`)

**Project Name:** SiliconProof

**One-Line Tagline:**
One engineering change, thousands of pages of silicon documentation: blind multi-document hardware change-impact auditing with side-by-side highlighted PDFs, 7-step evidence chains, 32-bit CMSIS-SVD register maps, and controlled C11 simulations.

**Target Tracks:**
- Best Document Intelligence
- Grand Prize
- Best Coding Application

**How We Used SubQ Savant (`subq-savant-1.4`):**
SiliconProof packs complete STMicroelectronics Reference Manuals, Datasheets, Silicon Errata Sheets, and Application Notes—up to **6 PDFs / 4,183 pages (`3.14M` input tokens)** in Blind Change-Impact V2 and **3,702 pages + 101 drivers (`3.73M` input tokens)** in Whole-Stack Discovery across a **9,751-page, 15-PDF corpus**—into a single `subq-savant-1.4` request with strict JSON-schema structured outputs (`minItems: 1` on `citations`) and `prompt_cache_key` KV reuse (`16.27M` cached tokens across `100` saved runs, `$0.00` competition tier). Unlike structured dossiers where retrieval can search each heading, our V2 benchmark gives only unstructured BOM CSV, pinmux, linker script, C code, and raw ECOs requiring **2–3 distinct ST PDFs** per finding (`20/21` cross-doc items). Every finding passes a 6-level offline verifier separating verbatim PDF quotes (`pypdfium2` + amber highlights), source refs, and ARM CMSIS-SVD 32-bit register masks from deterministic zero-LLM-judge scoring, 10 author-written C11 MMIO fixtures (`ziglang cc`), and explicit physical-silicon non-confirmation. We benchmark against 8 baselines (`bm25_64k`, `bm25_128k_expanded`, `hybrid_128k`, `section_aware_128k`, `domain_aware_errata_rag`, `iterative_agentic`, `window_512k`, `doc_by_doc`) plus both `low` and `medium` reasoning effort, reporting every retrieval win and pre/post-audit delta honestly.

---

## 2. X (Twitter) Launch Post Draft

> Attach `media/change-impact-preview.png` (or the final demo video once produced) and replace `<REPO_URL>` and `<DEMO_URL>` before posting.

**Primary Post Draft:**

```text
One engineering change. Thousands of pages of silicon manuals. What else needs to change?

Built SiliconProof with @subquadratic Savant 1.4:
- Reads 6 official ST PDFs + raw BOM/netlist/C firmware in 1 blind pass (up to 4,183p / 3.14M tok — zero checklists, zero subsystem hints)
- On STM32U5 6-PDF blind audits (4,183p), Savant Full Context hit 54.5% supported recall, 50% precision, 0.522 F1, 0/4 false alarms, and 31/31 verbatim citations — beating every retrieval & 512K baseline (including U5M-03 OCTOSPI across ES0499+RM0456+DS13737 where 0/7 baselines succeeded)
- Every finding links to a 7-step Visual Evidence Chain, Side-by-Side highlighted PDFs, 32-bit CMSIS-SVD bitmaps, and 10 C11 hardware register fixtures

Zero-key demo: <DEMO_URL>
Repo & honest benchmarks (100 runs, retrieval wins included): <REPO_URL>

#BuiltWithSavant #contest
```

**Optional Thread Reply (Scientific Rigor & Transparency):**

```text
What makes SiliconProof scientifically honest:
1. Scale crossover tested cleanly: On a smaller 2,142p 6-PDF F4 suite, 2-pass iterative agentic retrieval reached 7/10 vs 6/10 Full. When the blind multi-doc suite doubled to 4,183p (U5), iterative agentic collapsed to 3/11 while Full 3.14M held 6/11 (0.522 vs 0.214 F1).
2. Verified quotes != correct engineering: 512K truncated windows scored 96.4% valid PDF quotes (53/55) on V2 while recovering 0/21 supported discoveries.
3. Whole-stack DMA/VREFBUF findings (U5-08/09/10) match public ST stm32u5xx-hal-driver & Zephyr commits; everything runs offline with 0 API key.
```
