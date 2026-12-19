# SiliconProof — Contextmaxxing Competition Submission Kit

[Public repository](https://github.com/JahanzaibMohsin9/silicon-proof) · [Interactive demo](https://jahanzaibmohsin9.github.io/silicon-proof/)

---

## 1. Entry Form Copy (`subq.ai/contextmax`)

**Project Name:** SiliconProof

**One-Line Tagline:**
One engineering change, thousands of pages of silicon documentation: blind multi-document hardware change-impact auditing with side-by-side highlighted PDFs, 7-step evidence chains, ARM CMSIS-SVD bitmaps, and controlled C11 simulations.

**Target Tracks:**
- Best Document Intelligence
- Grand Prize
- Best Coding Application

**How We Used SubQ Savant (`subq-savant-1.4`):**
SiliconProof packs complete STMicroelectronics Reference Manuals, Datasheets, Silicon Errata Sheets, and Application Notes—up to **6 PDFs / `4,183` pages (`3.14M` input tokens)** in Blind Change-Impact V2 and **`3,702` pages + `101` drivers (`3.73M` tokens)** in Whole-Stack Discovery across a **`9,751`-page, 15-PDF corpus**—into `subq-savant-1.4` using strict JSON-schema structured outputs and `prompt_cache_key` KV reuse (`22.85M` cached tokens across `110` saved runs, `$0.00` competition tier). Unlike structured dossiers where search matches headers, our V2 benchmark provides only unstructured BOM CSV, pinmux, linker scripts, C firmware, and raw ECOs requiring **2–3 distinct ST PDFs** per discovery (`20/21` cross-doc items). With topic consolidation, a mechanical `pypdfium2` quote gate, and 2-pass KV-cached auditing (`full_audited`), Savant achieved **`63.6%` supported recall, `63.6%` precision, `0.6364 F1`, `70/70 (100%)` exact-page citations, and `0/4` negative-control false alarms** on the `4,183`-page STM32U5 suite—beating 10 retrieval & truncated baselines (`0.207–0.400` F1; `0/11` at 512K) and uniquely solving **`U5M-03`** (`ES0499 + RM0456 + DS13737`, complete evidence in `0/10` baselines, independently corroborated in upstream Zephyr OSPI firmware + `STM32U575.svd` + C11 probe). All pre-frozen keys, retrieval wins on smaller suites, `11/11` C11 fixtures, and `L1–L6` provenance boundaries are published transparently.

---

## 2. X (Twitter) Launch Post Draft

> Attach the [evidence screenshot](media/change-impact-preview.png) to the public post. See the [README](README.md) for the clarification to the film at 00:22.

**Primary Post Draft**

```text
One hardware change, 4,183 pages. Which constraints still apply?

SiliconProof used @subquadratic Savant to connect evidence across 6 PDFs. Our two-pass U5 audit supported 7/11 findings with 70/70 exact-page citations.

https://github.com/JahanzaibMohsin9/silicon-proof
#BuiltWithSavant #contest
```

**Optional Thread Reply (Scientific Rigor & Transparency):**

```text
Why full context matters at real scale (all baselines & unfavorable results published):
1. Scale crossover: On a 2,142p 6-PDF F4 suite, 2-pass agentic retrieval kept up (7/10 vs 6/10 Full). When the suite doubled to 4,183p (U5), retrieval capped at 27-45% recall (0.21-0.40 F1) while KV-cached Full Context hit 7/11 (0.636 F1, 70/70 quotes).
2. Quotes != engineering correctness: Truncated 512K hit 96.4% valid quotes (53/55) on V2 with 0/21 supported discoveries.
3. Whole-stack DMA/VREFBUF & OCTOSPI findings independently match public ST HAL & Zephyr commits.
```
