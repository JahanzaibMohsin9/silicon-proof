# SiliconProof — Contextmaxxing Competition Submission Kit

> **Note:** Do not auto-submit or auto-post. Review and customize repository/demo URLs before posting on X or filling out the form at `https://subq.ai/contextmax`.

---

## 1. Entry Form Copy (`subq.ai/contextmax`)

**Project Name:** SiliconProof

**One-Line Tagline:**
Cross-verify multi-thousand-page microcontroller reference manuals and silicon errata against firmware and register schemas—with passage-highlighted PDFs, interactive 32-bit CMSIS-SVD register bitmaps, and controlled C11 simulations.

**Target Tracks:**
- Grand Prize
- Best Document Intelligence
- Best Coding Application

**How We Used SubQ Savant (`subq-savant-1.4`):**
SiliconProof sends complete STMicroelectronics Reference Manuals and Errata Sheets—up to **3.73M tokens** in a single `subq-savant-1.4` request with `prompt_cache_key` KV reuse (e.g., `3,451,776 / 3,451,880` cached tokens on STM32H7) and strict JSON-schema structured outputs—to audit cross-manual specification changes and historical driver compliance without chunking or RAG. Every model output is checked deterministically offline across 6 separate evidence layers: (1) `pypdfium2` verbatim PDF quote + exact page matching with automatic visual passage highlighting, (2) exact firmware file/line verification, (3) official ARM CMSIS-SVD 32-bit register/bitfield XML lookup, (4) independent answer-key / historical 2026 commit scoring (zero LLM judge), (5) 10 author-written C11 MMIO hardware register simulation fixtures compiled via `ziglang cc` (`clang 22.1.8`), and (6) explicit non-confirmation disclosure for physical silicon. We also benchmark `subq-savant-1.4` head-to-head against BM25, Hybrid RRF, 2-Pass Agentic retrieval, 512K/1M truncated windows, and Document-by-Document Map-Reduce, publishing every result transparently—including where retrieval matches or outperforms full context.

---

## 2. X (Twitter) Launch Post Draft

> Remember to attach a crisp clip or the Hardware X-Ray screenshot (`media/hardware-xray-preview.png`) and replace `<REPO_URL>` and `<DEMO_URL>` before posting.

**Primary Post Draft:**

```text
Microcontroller manuals span 3,600+ pages plus separate silicon errata sheets. One missed register rule silently hangs hardware in the field.

Built SiliconProof with @subquadratic Savant 1.4:
- Reads complete STMicroelectronics manuals (up to 3.73M tokens, 8,919 pages across RM0456, RM0433, RM0090 + 4 errata sheets) in one pass
- Links every finding to a highlighted official PDF page, interactive 32-bit CMSIS-SVD register map, and controlled C11 register simulation (10/10 RED -> GREEN)
- Benchmarked honestly against BM25, Hybrid RRF, 512K/1M caps & Doc-by-Doc Map-Reduce — publishing both full-context wins and retrieval wins

Try the offline Hardware X-Ray (zero API key): <DEMO_URL>
Repo & full results: <REPO_URL>

#BuiltWithSavant #contest
```

**Optional Thread Reply (Evidence & Honesty):**

```text
What makes SiliconProof trustworthy:
1. Verified quotes != proven engineering conclusions. Our UI separates 6 evidence layers (PDF quote, source ref, SVD schema, answer key, author-written C11 simulation, physical silicon = not tested).
2. Full 1.25M context hit 16/16 binary action accuracy (0/8 false alarms) and 16/16 exact-page quotes on our RM0090+ES0182 Rev-B spec-change audit vs 8/16 on a 512K window (which missed 4/8 real conflicts while still verifying 15/16 quotes).
3. On focused single-file historical queries, 128K retrieval (5/10) beat 4M low-effort full context (4/10) — published transparently in RESULTS.md.
```
