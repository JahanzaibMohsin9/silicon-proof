# SiliconProof — Contextmaxxing Competition Submission Kit

> **Note:** Do not auto-submit or auto-post. Replace `<REPO_URL>` and `<DEMO_URL>` with your published GitHub repository and GitHub Pages URLs after pushing and enabling GitHub Pages.

---

## 1. Entry Form Copy (`subq.ai/contextmax`)

**Project Name:** SiliconProof

**One-Line Tagline:**
One engineering change, thousands of pages of silicon documentation: blind cross-manual change-impact auditing with passage-highlighted PDFs, 7-step visual evidence chains, 32-bit CMSIS-SVD register maps, and controlled C11 simulations.

**Target Tracks:**
- Best Document Intelligence
- Grand Prize
- Best Coding Application

**How We Used SubQ Savant (`subq-savant-1.4`):**
SiliconProof sends complete STMicroelectronics Reference Manuals and Errata Sheets—up to **3,702 pages / 3.73M input tokens** in a single `subq-savant-1.4` request (spanning an `8,919`-page 3-family corpus) with strict JSON-schema structured outputs (`minItems: 1` on `citations`) and `prompt_cache_key` KV reuse (`11.08M` cached prompt tokens recorded across 82 saved runs)—to perform **Blind Engineering Change-Impact Audits** and zero-hint whole-stack reviews without chunking, checklists, or expected finding counts. Every claim is verified deterministically offline across 6 separate evidence layers: (L1) `pypdfium2` verbatim PDF quote + exact vs. relocated page check with amber passage highlighting, (L2) exact source file/line verification, (L3) official ARM CMSIS-SVD 32-bit register/bitfield XML lookup, (L4) zero-LLM-judge deterministic scoring against pre-frozen SHA-256 keys or 2026 upstream Zephyr commits with 5-class miss diagnosis, (L5) 10 author-written C11 MMIO hardware register simulation fixtures compiled via `ziglang cc` (`clang 22.1.8`), and (L6) explicit non-confirmation disclosure for physical silicon. We benchmark `subq-savant-1.4` head-to-head against 8 strong baselines (`bm25_64k`, `bm25_128k_expanded`, `hybrid_128k`, `section_aware_128k`, `domain_aware_errata_rag`, `iterative_agentic`, `window_512k`, and `doc_by_doc`) across two independent held-out blind scenarios plus four supplementary evaluations, publishing every result transparently—including where multi-query retrieval matches or outperforms full context.

---

## 2. X (Twitter) Launch Post Draft

> Attach `media/change-impact-preview.png` (or the final demo video once produced) and replace `<REPO_URL>` and `<DEMO_URL>` before posting.

**Primary Post Draft:**

```text
One engineering change. Thousands of pages of silicon manuals. What else needs to change?

Built SiliconProof with @subquadratic Savant 1.4:
- Feeds complete STMicroelectronics manuals in 1 blind pass (1,788p STM32F4 RM0090+ES0182 at 1.25M tok; 3,702p STM32U5 RM0456+ES0499 at 2.81M-3.73M tok; 8,919p across 3 families) — zero checklists, zero finding counts
- Links every finding to a 7-step visual Evidence Chain: amber-highlighted official PDFs, competing-method miss diagnosis, 32-bit CMSIS-SVD register bitmaps & 10 author-written C11 register simulation fixtures (10/10 RED -> GREEN)
- Benchmarked honestly across 82 saved runs vs 8 strong baselines (BM25, Hybrid RRF, Section-Aware, Errata+RAG, Iterative Agentic, 512K caps, Doc-by-Doc) — reporting both full-context wins (+33 to +50 pp over 512K truncation; 2x F1 over Doc-by-Doc; 5 confirmed deep RM0456 findings missed by 0/4 baselines on zero-hint whole-stack sweeps) and retrieval wins

Zero-key interactive demo: <DEMO_URL>
Repo & full results: <REPO_URL>

#BuiltWithSavant #contest
```

**Optional Thread Reply (Scientific Rigor & Transparency):**

```text
What makes SiliconProof honest & reproducible:
1. Verified quotes != correct engineering conclusions. On our 3,702-page STM32U5 blind audit, a 512K truncated window hit 96.2% valid PDF quotes (25/26) while recovering only 3/12 supported discoveries (0/6 cross-doc) vs 9/12 (6/6 cross-doc, 11/12 exact decisions, 27/27 valid quotes) on Full 2.81M Savant.
2. When a structured board dossier names every subsystem, tuned 128K retrieval (section-aware / expanded BM25) matched or beat Full Savant on F1 (0.741 vs 0.643 on U5). When no dossier or filename exists (101 drivers + 3,651 manual pages), 128K retrieval dropped to 0/6 while Full 3.73M surfaced 5 confirmed deep RM0456 findings missed by every baseline.
3. Every artifact, SHA-256 key, highlighted PDF crop, and recorded trace runs offline with zero API key.
```

---

## 3. Future Demo Video Outline (45–60 Seconds — Ready for Production, Not Yet Generated)

**Target Arc:** Plain-English problem in 10s → Real cross-document failure caught in 15s → Side-by-side method failure diagnosis in 15s → Hardware X-Ray + C11 proof + honest benchmark recap in 15s.

1. **0:00–0:10 — The Hook (Landing Hero on `Change Impact` tab):**
   - Visual: Full-width view of `"One engineering change. Thousands of pages of documentation. What else needs to change?"` + Scenario 1 (`STM32F407 Rev-B: VDD 3.3 V -> 2.0 V`, `RM0090 + ES0182`, `1,788 pages / 1.25M tok`).
   - Narration: *"Lower one voltage rail on a board, and hidden dependencies break across 1,788 pages of silicon manuals and errata."*
2. **0:10–0:25 — Signature Moment #1: The 7-Step Visual Evidence Chain (`F4-CI-06`):**
   - Visual: Click `F4-CI-06`, zoom into the amber-highlighted `ES0182 §2.10.6 p.24` formula (`VDD_I2C <= (VDD + 0.3) / 0.7 = 3.286 V < 3.3 V`) next to Step 6 (`ACTION_REQUIRED · Supported ✓`).
   - Narration: *"Reading the GPIO manual says 5V-tolerant pins are fine. Buried on page 24 of a separate errata sheet, VDD=2.0 V lowers the I2C bus ceiling to 3.286 V—breaking a 3.3 V sensor bus."*
3. **0:25–0:38 — Signature Moment #2: Live Method Comparison & 5-Class Miss Diagnosis:**
   - Visual: Click the **`Truncated 512K Window`** method card right below the PDF — Step 6 flips live to `MISSED (Governing evidence never retrieved)`. Scroll smoothly down to the 9-method comparison table (`Full F1 = 0.571` vs. `512K F1 = 0.387, 0/3 cross-doc` vs. `Doc-by-Doc F1 = 0.290, 50 noisy findings`), then switch to **S2 (`STM32U575`, `3,702 pages / 2.81M tok`)** showing `Full 9/12 (6/6 cross-doc, 27/27 quotes)` vs. `512K 3/12 (0/6 cross-doc)`.
4. **0:38–0:52 — Signature Moment #3: Hardware X-Ray + Interactive 32-Bit SVD + Controlled C11 Execution:**
   - Visual: Click `Hardware X-Ray` tab → click bit cell `SHSION` in the 32-bit CMSIS-SVD register bitmap → click `Compile & Run Live C11 Fixture` (`Pre-Fix FAIL / RED` → switch to `Patched PASS / GREEN`) → highlight the 6-level provenance panel (`Physical Silicon = Not Tested`).
5. **0:52–1:00 — Honest Benchmark Close & Zero-Key CTA:**
   - Visual: Quick pan over `Benchmarks` tab (showing Section 8 deep `RM0456` adjudication `5 confirmed / 0 by baselines`, AND transparently noting where 128K retrieval wins on structured dossiers). End card: *"SiliconProof — Zero API key required to inspect every PDF, register map, and benchmark."*
