import React, { useEffect, useMemo, useRef, useState } from 'react'
import { ChangeImpactView } from './components/ChangeImpactView'
import { RegisterBitmap } from './components/RegisterBitmap'
import {
  DocConsistencyArm,
  FeaturedWalkthrough,
  MmioExecTrace,
  MmioProbeResult,
  RunRecord,
  VerifiedFindingRow,
  WebBundle,
} from './types'

type TabKey = 'change_impact' | 'xray' | 'benchmark' | 'mmio' | 'protocol'
type RuntimeMode = 'detecting' | 'local_server' | 'static_replay'

const ARM_LABELS: Record<string, string> = {
  full: 'Savant 4M Full',
  full_medium: 'Savant 4M (Med Effort)',
  two_pass_agentic: '2-Pass Agentic (192K)',
  hybrid_128k: 'Hybrid RRF (128K)',
  bm25_128k: 'BM25 (128K)',
  bm25_32k: 'BM25 (32K RAG)',
  window_1m: '1M Window Cap',
  window_512k: '512K Window Cap',
  doc_by_doc: 'Doc-by-Doc Map-Reduce',
  firmware_only: 'Firmware Only (No Docs)',
}

const DOC_ARM_ORDER = ['full', 'window_512k', 'doc_by_doc', 'hybrid_128k', 'bm25_128k', 'bm25_32k']

function fmtTok(n?: number): string {
  if (!n) return '0'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return String(n)
}

function fmtPct(num: number, den: number): string {
  if (!den) return '0.0%'
  return `${((num / den) * 100).toFixed(1)}%`
}

function splitTraceLines(trace?: MmioExecTrace | null): string[] {
  if (!trace) return []
  const out: string[] = []
  if (trace.events && trace.events.length > 0) {
    trace.events.forEach((ev, idx) => {
      const tag = ev.violation ? 'VIOLATION' : 'OK'
      out.push(
        `[${String(idx + 1).padStart(2, '0')}] ${ev.op} ${ev.periph}->${ev.reg} @ ${ev.addr}  ${ev.old} -> ${ev.new}  [${tag}] ${ev.note}`
      )
    })
  }
  if (trace.stdout) out.push(...trace.stdout.trim().split(/\r?\n/))
  if (trace.stderr) out.push(...trace.stderr.trim().split(/\r?\n/).map((l) => `[stderr] ${l}`))
  return out
}

export function App() {
  const [bundle, setBundle] = useState<WebBundle | null>(null)
  const [err, setErr] = useState<string | null>(null)
  const [tab, setTab] = useState<TabKey>('change_impact')
  const [runtimeMode, setRuntimeMode] = useState<RuntimeMode>('detecting')
  const [serverCompiler, setServerCompiler] = useState<string>('ziglang cc (clang)')
  const [liveSavantEnabled, setLiveSavantEnabled] = useState<boolean>(false)

  // Hardware X-Ray state
  const [xrayMode, setXrayMode] = useState<'guided' | 'explorer'>('guided')
  const [selectedWalkthroughId, setSelectedWalkthroughId] = useState<string>('')
  const [explorerSource, setExplorerSource] = useState<'historical' | 'unfocused' | 'live'>('historical')
  const [explorerIdx, setExplorerIdx] = useState<number>(0)
  const [lightboxImg, setLightboxImg] = useState<{ src: string; caption: string } | null>(null)

  // Simulation / replay state (strictly separates static recorded replay vs live server execution)
  const [activeProbeId, setActiveProbeId] = useState<string>('')
  const [simVariant, setSimVariant] = useState<'pre_fix' | 'post_fix'>('pre_fix')
  const [replayVisibleCount, setReplayVisibleCount] = useState<number>(999)
  const [isReplaying, setIsReplaying] = useState<boolean>(false)
  const replayTimerRef = useRef<number | null>(null)

  const [liveExecLoading, setLiveExecLoading] = useState<boolean>(false)
  const [liveExecError, setLiveExecError] = useState<string | null>(null)
  const [liveExecResult, setLiveExecResult] = useState<Record<string, MmioExecTrace>>({})

  // Doc consistency requirement inspector
  const [selectedReqId, setSelectedReqId] = useState<string>('REQ-01')

  useEffect(() => {
    // 1. Explicitly detect local FastAPI server vs static hosting (GitHub Pages / Vite dist)
    if (window.location.hostname.endsWith('.github.io')) {
      setRuntimeMode('static_replay')
    } else {
      const ctrl = new AbortController()
      const timer = window.setTimeout(() => ctrl.abort(), 1600)
      fetch('./api/health', { signal: ctrl.signal })
        .then((r) => (r.ok ? r.json() : Promise.reject(new Error(`HTTP ${r.status}`))))
        .then((h) => {
          if (h && h.ok && h.mode === 'local_server') {
            setRuntimeMode('local_server')
            if (h.compiler) setServerCompiler(h.compiler)
            setLiveSavantEnabled(Boolean(h.live_savant_enabled))
          } else {
            setRuntimeMode('static_replay')
          }
        })
        .catch(() => setRuntimeMode('static_replay'))
        .finally(() => window.clearTimeout(timer))
    }

    // 2. Load bundled evidence data (works 100% offline with zero API key)
    fetch('./data.json')
      .then((r) => {
        if (!r.ok) throw new Error(`Failed to load data.json (${r.status})`)
        return r.json()
      })
      .then((d: WebBundle) => {
        setBundle(d)
        if (d.featured_walkthroughs && d.featured_walkthroughs.length > 0) {
          setSelectedWalkthroughId(d.featured_walkthroughs[0].id)
        }
        if (d.mmio_probes && d.mmio_probes.length > 0) {
          setActiveProbeId(d.mmio_probes[0].case_id)
        }
      })
      .catch((e) => setErr(String(e)))

    return () => {
      if (replayTimerRef.current) window.clearInterval(replayTimerRef.current)
    }
  }, [])

  const walkthroughs = bundle?.featured_walkthroughs || []
  const activeWalkthrough: FeaturedWalkthrough | null = useMemo(() => {
    if (!walkthroughs.length) return null
    return walkthroughs.find((w) => w.id === selectedWalkthroughId) || walkthroughs[0]
  }, [walkthroughs, selectedWalkthroughId])

  const probesById = useMemo(() => {
    const m = new Map<string, MmioProbeResult>()
    for (const p of bundle?.mmio_probes || []) {
      m.set(p.case_id, p)
    }
    return m
  }, [bundle])

  // Build corpus explorer list
  const explorerRows = useMemo(() => {
    if (!bundle) return [] as Array<{ key: string; label: string; family: string; row: VerifiedFindingRow; meta: string }>
    const out: Array<{ key: string; label: string; family: string; row: VerifiedFindingRow; meta: string }> = []
    if (explorerSource === 'historical') {
      for (const run of bundle.runs) {
        for (let i = 0; i < (run.findings || []).length; i++) {
          const row = run.findings[i]
          if (row.ground_truth?.mechanism_hit || run.arm === 'full') {
            out.push({
              key: `${run.case_id}::${run.arm}::${i}`,
              label: `${run.case_id} (${ARM_LABELS[run.arm] || run.arm})`,
              family: run.family,
              row,
              meta: `${fmtTok(run.prompt_tokens)} tok · ${run.elapsed_s}s`,
            })
          }
        }
      }
    } else if (explorerSource === 'unfocused') {
      for (const urun of bundle.unfocused_runs || []) {
        const fam = urun.family || 'stm32u5'
        for (let i = 0; i < (urun.findings || []).length; i++) {
          out.push({
            key: `unf::${fam}::${urun.arm}::${i}`,
            label: `${fam.toUpperCase()} Zero-Hint (${ARM_LABELS[urun.arm] || urun.arm})`,
            family: fam,
            row: urun.findings[i],
            meta: `${fmtTok(urun.prompt_tokens)} tok · ${urun.elapsed_s}s`,
          })
        }
      }
    } else {
      for (const lrun of bundle.live_runs || []) {
        for (let i = 0; i < (lrun.findings || []).length; i++) {
          out.push({
            key: `live::${lrun.family}::${i}`,
            label: `${lrun.family.toUpperCase()} HEAD Audit`,
            family: lrun.family,
            row: lrun.findings[i],
            meta: `${fmtTok(lrun.prompt_tokens)} tok · ${lrun.elapsed_s}s`,
          })
        }
      }
    }
    return out
  }, [bundle, explorerSource])

  // Aggregate focused historical benchmark stats directly from bundle.runs
  const focusedArmStats = useMemo(() => {
    if (!bundle) return []
    const order = ['full', 'full_medium', 'two_pass_agentic', 'hybrid_128k', 'bm25_128k', 'firmware_only']
    const grouped = new Map<string, RunRecord[]>()
    for (const r of bundle.runs) {
      const arr = grouped.get(r.arm) || []
      arr.push(r)
      grouped.set(r.arm, arr)
    }
    return order
      .filter((a) => grouped.has(a))
      .map((arm) => {
        const rows = grouped.get(arm)!
        const n = rows.length
        const mech = rows.filter((r) => r.summary?.mechanism_hit).length
        const strict = rows.filter((r) => r.summary?.strict_hit).length
        const totalF = rows.reduce((s, r) => s + (r.summary?.total_findings || 0), 0)
        const pdfOk = rows.reduce((s, r) => s + (r.summary?.pdf_verified_quotes || 0), 0)
        const fwOk = rows.reduce((s, r) => s + (r.summary?.fw_verified || 0), 0)
        const svdOk = rows.reduce((s, r) => s + (r.summary?.svd_verified || 0), 0)
        const avgTok = Math.round(rows.reduce((s, r) => s + (r.prompt_tokens || 0), 0) / Math.max(1, n))
        const avgSec = (rows.reduce((s, r) => s + (r.elapsed_s || 0), 0) / Math.max(1, n)).toFixed(1)
        return { arm, n, mech, strict, totalF, pdfOk, fwOk, svdOk, avgTok, avgSec }
      })
  }, [bundle])

  const docArmsSorted: DocConsistencyArm[] = useMemo(() => {
    const arms = bundle?.doc_consistency?.arms || []
    return [...arms].sort((a, b) => {
      const ia = DOC_ARM_ORDER.indexOf(a.arm)
      const ib = DOC_ARM_ORDER.indexOf(b.arm)
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib)
    })
  }, [bundle])

  // Deterministic Replay of Recorded Simulation Trace (Static Mode — NEVER fakes compilation!)
  const triggerRecordedReplay = (linesCount: number) => {
    if (replayTimerRef.current) window.clearInterval(replayTimerRef.current)
    setIsReplaying(true)
    setReplayVisibleCount(1)
    let step = 1
    replayTimerRef.current = window.setInterval(() => {
      step += 1
      setReplayVisibleCount(step)
      if (step >= Math.max(1, linesCount)) {
        if (replayTimerRef.current) window.clearInterval(replayTimerRef.current)
        setIsReplaying(false)
      }
    }, 180)
  }

  // Genuine Live C11 Execution (Local Server Mode ONLY — NEVER silently falls back!)
  const runLiveMmioFixture = async (caseId: string, variant: 'pre_fix' | 'post_fix') => {
    if (runtimeMode !== 'local_server') return
    setLiveExecLoading(true)
    setLiveExecError(null)
    try {
      const resp = await fetch('./api/mmio-run', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ case_id: caseId, variant }),
      })
      if (!resp.ok) {
        const body = await resp.text()
        throw new Error(`Live server returned HTTP ${resp.status}: ${body || resp.statusText}`)
      }
      const data: MmioExecTrace = await resp.json()
      setLiveExecResult((prev) => ({ ...prev, [`${caseId}::${variant}`]: data }))
      setReplayVisibleCount(999)
    } catch (e) {
      setLiveExecError(
        `Live C11 compilation/execution request failed (${String(e)}). No fallback trace was substituted.`
      )
    } finally {
      setLiveExecLoading(false)
    }
  }

  const getActiveTrace = (probe: MmioProbeResult, variant: 'pre_fix' | 'post_fix') => {
    const fresh = liveExecResult[`${probe.case_id}::${variant}`]
    if (fresh) {
      return { trace: fresh, isFresh: true }
    }
    return { trace: variant === 'pre_fix' ? probe.pre_fix : probe.post_fix, isFresh: false }
  }

  if (err) {
    return (
      <div className="main">
        <div className="callout bad">
          <strong>Unable to load SiliconProof data bundle:</strong> {err}
        </div>
      </div>
    )
  }

  if (!bundle) {
    return (
      <div className="main">
        <div className="panel">Loading SiliconProof evidence bundle...</div>
      </div>
    )
  }

  const dcSpec = bundle.doc_consistency?.spec
  const selectedDcItem = dcSpec?.items.find((i) => i.req_id === selectedReqId) || dcSpec?.items[0] || null
  const activeProbe = probesById.get(activeProbeId) || bundle.mmio_probes[0] || null

  return (
    <div>
      {/* Top Navigation */}
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <div className="brand-mark">SP</div>
            <div>
              <h1 className="brand-title">SiliconProof</h1>
              <p className="brand-sub">Hardware Documentation Verification &amp; Evidence X-Ray</p>
            </div>
          </div>

          <nav className="nav-tabs" aria-label="Primary sections">
            <button
              type="button"
              className={`nav-tab ${tab === 'change_impact' ? 'active' : ''}`}
              onClick={() => setTab('change_impact')}
            >
              Change Impact
            </button>
            <button
              type="button"
              className={`nav-tab ${tab === 'xray' ? 'active' : ''}`}
              onClick={() => setTab('xray')}
            >
              Hardware X-Ray
            </button>
            <button
              type="button"
              className={`nav-tab ${tab === 'benchmark' ? 'active' : ''}`}
              onClick={() => setTab('benchmark')}
            >
              Benchmarks
            </button>
            <button
              type="button"
              className={`nav-tab ${tab === 'mmio' ? 'active' : ''}`}
              onClick={() => setTab('mmio')}
            >
              C11 Simulations ({bundle.mmio_probes.length})
            </button>
            <button
              type="button"
              className={`nav-tab ${tab === 'protocol' ? 'active' : ''}`}
              onClick={() => setTab('protocol')}
            >
              Verification Protocol
            </button>
          </nav>

          <div
            className={`mode-pill ${runtimeMode === 'local_server' ? 'live' : 'static'}`}
            title={
              runtimeMode === 'local_server'
                ? `Connected to local FastAPI server with ${serverCompiler}`
                : 'Static hosting detected — simulation traces are pre-recorded from local C11 fixture runs'
            }
          >
            <span className="dot" />
            {runtimeMode === 'local_server'
              ? 'Local Server · Live C11 Ready'
              : runtimeMode === 'detecting'
                ? 'Checking Runtime...'
                : 'Static Demo · Recorded Traces'}
          </div>
        </div>
      </header>

      <main className="main">
        {/* ======================== TAB 0: FLAGSHIP CHANGE IMPACT ======================== */}
        {tab === 'change_impact' && (
          <ChangeImpactView
            bundle={bundle}
            runtimeMode={runtimeMode}
            liveSavantEnabled={liveSavantEnabled}
            onOpenLightbox={(img) => setLightboxImg(img)}
          />
        )}

        {/* ======================== TAB 1: HARDWARE X-RAY ======================== */}
        {tab === 'xray' && (
          <div>
            <section className="hero-card">
              <div className="hero-top">
                <div>
                  <p className="hero-kicker">20-Second Overview · SubQ Savant 1.4</p>
                  <h2 className="hero-title">
                    Make 3,600-page silicon manuals traceable, verifiable, and testable.
                  </h2>
                  <p className="hero-desc">
                    Microcontroller manuals span thousands of pages plus separate silicon errata sheets.
                    One missed register rule or erratum silently hangs hardware in the field.
                    <strong> SiliconProof</strong> cross-checks complete STMicroelectronics manuals against firmware
                    and register specs—then links every claim to a <strong>highlighted PDF page</strong>,
                    an <strong>interactive 32-bit CMSIS-SVD register map</strong>, and a{' '}
                    <strong>controlled C11 register simulation</strong>.
                  </p>
                </div>
                <div className="seg-toggle" role="tablist">
                  <button
                    type="button"
                    className={`seg-btn ${xrayMode === 'guided' ? 'active' : ''}`}
                    onClick={() => setXrayMode('guided')}
                  >
                    Guided Historical Walkthrough
                  </button>
                  <button
                    type="button"
                    className={`seg-btn ${xrayMode === 'explorer' ? 'active' : ''}`}
                    onClick={() => {
                      setXrayMode('explorer')
                      setExplorerIdx(0)
                    }}
                  >
                    All Corpus Findings
                  </button>
                </div>
              </div>

              <div className="hero-metrics">
                <div className="metric-chip">
                  <span className="k">Project Manual Corpus</span>
                  <span className="v">8,919 pages</span>
                  <span className="s">Across 3 families (max 1 call: 3,702p / 3.73M tok)</span>
                </div>
                <div className="metric-chip">
                  <span className="k">Doc-Consistency Audit</span>
                  <span className="v">
                    {docArmsSorted.find((a) => a.arm === 'full')
                      ? `${docArmsSorted.find((a) => a.arm === 'full')!.metrics.verdict_exact_count}/${docArmsSorted.find((a) => a.arm === 'full')!.metrics.items_total} exact`
                      : `${docArmsSorted.length} arms saved`}
                  </span>
                  <span className="s">
                    RM0090 + ES0182 (
                    {docArmsSorted.find((a) => a.arm === 'full')
                      ? `${fmtTok(docArmsSorted.find((a) => a.arm === 'full')!.prompt_tokens)} tok`
                      : '1,788p'}
                    )
                  </span>
                </div>
                <div className="metric-chip">
                  <span className="k">Historical Benchmark</span>
                  <span className="v">{bundle.runs.length} runs</span>
                  <span className="s">10 real 2026 fixes + 5 clean controls</span>
                </div>
                <div className="metric-chip">
                  <span className="k">Register Schemas</span>
                  <span className="v">{Object.keys(bundle.svd_schemas).length} SVDs</span>
                  <span className="s">ARM CMSIS-SVD bitfield verified</span>
                </div>
                <div className="metric-chip">
                  <span className="k">Controlled C11 Fixtures</span>
                  <span className="v">
                    {bundle.mmio_probes.filter((p) => p.red_to_green).length}/{bundle.mmio_probes.length} RED→GREEN
                  </span>
                  <span className="s">Author-written simulations</span>
                </div>
              </div>
            </section>

            {xrayMode === 'guided' && activeWalkthrough && (
              <div>
                {/* Historical Example Picker */}
                <div className="toolbar-row">
                  <div className="pill-group">
                    {walkthroughs.map((w, idx) => (
                      <button
                        key={w.id}
                        type="button"
                        className={`case-pill ${w.id === activeWalkthrough.id ? 'active' : ''}`}
                        onClick={() => {
                          setSelectedWalkthroughId(w.id)
                          setSimVariant('pre_fix')
                          setReplayVisibleCount(999)
                          setLiveExecError(null)
                        }}
                      >
                        <span className="step-num">0{idx + 1}</span>
                        <span>{w.headline.split(' ').slice(0, 5).join(' ')}</span>
                      </button>
                    ))}
                  </div>
                </div>

                {/* Plain-English Case Brief */}
                <div className="chain-summary">
                  <div className="chain-summary-head">
                    <h2>{activeWalkthrough.headline}</h2>
                    <span className="badge info">{activeWalkthrough.badge}</span>
                  </div>
                  <p>{activeWalkthrough.plain_summary}</p>
                </div>

                {/* Connected 5-Step Flow Strip */}
                <div className="chain-flow-bar">
                  <div className="flow-step"><span className="flow-num">1</span> Manufacturer PDF Rule</div>
                  <div className="flow-step"><span className="flow-num">2</span> Historical Source &amp; Fix</div>
                  <div className="flow-step"><span className="flow-num">3</span> 32-Bit Register Schema</div>
                  <div className="flow-step"><span className="flow-num">4</span> Controlled C11 Simulation</div>
                  <div className="flow-step"><span className="flow-num">5</span> 6-Level Evidence Status</div>
                </div>

                <div className="xray-grid">
                  {/* LEFT COLUMN: Step 1 (Highlighted PDF) + Step 3 (32-bit Register) */}
                  <div className="stack">
                    <section className="panel">
                      <div className="panel-head">
                        <div className="panel-title-wrap">
                          <span className="flow-num">1</span>
                          <h3 className="panel-title">Official Manufacturer PDF (Passage Highlighted)</h3>
                        </div>
                        <span className="badge ok">Original PDF Quote Verified</span>
                      </div>
                      <p className="panel-sub">
                        Source: <strong>{activeWalkthrough.doc_code}</strong> · Section{' '}
                        <strong>{activeWalkthrough.doc_section}</strong> · Page{' '}
                        <strong>{activeWalkthrough.doc_page}</strong>. The governing requirement is highlighted directly
                        on the rendered STMicroelectronics page.
                      </p>

                      {activeWalkthrough.crop_path ? (
                        <div className="pdf-frame">
                          <img
                            src={`./${activeWalkthrough.crop_path}`}
                            alt={`${activeWalkthrough.doc_code} page ${activeWalkthrough.doc_page} with highlighted requirement`}
                            onClick={() =>
                              setLightboxImg({
                                src: `./${activeWalkthrough.crop_path}`,
                                caption: `${activeWalkthrough.doc_code} §${activeWalkthrough.doc_section} (Page ${activeWalkthrough.doc_page})`,
                              })
                            }
                          />
                          <div className="pdf-toolbar">
                            <span className="mono">
                              {activeWalkthrough.doc_code} · p.{activeWalkthrough.doc_page}
                            </span>
                            <button
                              type="button"
                              className="btn"
                              onClick={() =>
                                setLightboxImg({
                                  src: `./${activeWalkthrough.crop_path}`,
                                  caption: `${activeWalkthrough.doc_code} §${activeWalkthrough.doc_section} (Page ${activeWalkthrough.doc_page})`,
                                })
                              }
                            >
                              Zoom Full Page
                            </button>
                          </div>
                        </div>
                      ) : (
                        <div className="callout warn">PDF page image not bundled for this page.</div>
                      )}

                      <div className="quote-box">
                        <span className="q-label">Verbatim Passage Checked Against PDF Text</span>
                        &ldquo;{activeWalkthrough.doc_quote}&rdquo;
                      </div>
                    </section>

                    <section className="panel">
                      <div className="panel-head">
                        <div className="panel-title-wrap">
                          <span className="flow-num">3</span>
                          <h3 className="panel-title">Interactive 32-Bit Register Map (CMSIS-SVD)</h3>
                        </div>
                        <span className="badge ok">Register Schema Verified</span>
                      </div>
                      <p className="panel-sub">
                        Target bitfield <code className="mono"><strong>{activeWalkthrough.bitfield}</strong></code> is
                        highlighted in amber. Click any bit cell to read its official ARM CMSIS-SVD definition.
                      </p>
                      <RegisterBitmap
                        svdEntry={bundle.svd_schemas[activeWalkthrough.svd_key]}
                        highlightField={activeWalkthrough.bitfield}
                      />
                    </section>
                  </div>

                  {/* RIGHT COLUMN: Step 2 (Source Before/After) + Step 4 (C11 Simulation) + Step 5 (Evidence Ladder) */}
                  <div className="stack">
                    <section className="panel">
                      <div className="panel-head">
                        <div className="panel-title-wrap">
                          <span className="flow-num">2</span>
                          <h3 className="panel-title">Historical Source Code: Before vs. After</h3>
                        </div>
                        <span className="badge ok">Firmware Reference Verified</span>
                      </div>
                      <p className="panel-sub">
                        <code className="mono">{activeWalkthrough.fw_file}</code> · {activeWalkthrough.fw_ref}
                      </p>
                      <div className="diff-grid">
                        <div className="code-card before">
                          <div className="code-card-head">
                            <span>BEFORE (PRE-FIX)</span>
                            <span>Violates Rule</span>
                          </div>
                          <pre>{activeWalkthrough.before_snippet}</pre>
                        </div>
                        <div className="code-card after">
                          <div className="code-card-head">
                            <span>AFTER (PATCHED)</span>
                            <span>{activeWalkthrough.historical_commit}</span>
                          </div>
                          <pre>{activeWalkthrough.after_snippet}</pre>
                        </div>
                      </div>
                    </section>

                    {(() => {
                      const probe = probesById.get(activeWalkthrough.probe_id)
                      if (!probe) return null
                      const { trace, isFresh } = getActiveTrace(probe, simVariant)
                      const allLines = splitTraceLines(trace)
                      const shownLines = allLines.slice(0, replayVisibleCount)
                      const passed = trace.exit_code === 0
                      return (
                        <section className="panel">
                          <div className="panel-head">
                            <div className="panel-title-wrap">
                              <span className="flow-num">4</span>
                              <h3 className="panel-title">Controlled C11 Register Simulation</h3>
                            </div>
                            <span className={`badge ${isFresh ? 'ok' : 'warn'}`}>
                              {isFresh ? 'Fresh Live C11 Execution' : 'Recorded Simulation Trace'}
                            </span>
                          </div>
                          <p className="panel-sub">
                            Author-written C11 fixture (<code className="mono">{probe.case_id}</code>) modeling the exact
                            memory-mapped register sequence from {probe.svd}.
                          </p>

                          <div className="sim-controls">
                            <div className="seg-toggle">
                              <button
                                type="button"
                                className={`seg-btn ${simVariant === 'pre_fix' ? 'active' : ''}`}
                                onClick={() => {
                                  setSimVariant('pre_fix')
                                  setReplayVisibleCount(999)
                                }}
                              >
                                Pre-Fix (FAIL / RED)
                              </button>
                              <button
                                type="button"
                                className={`seg-btn ${simVariant === 'post_fix' ? 'active' : ''}`}
                                onClick={() => {
                                  setSimVariant('post_fix')
                                  setReplayVisibleCount(999)
                                }}
                              >
                                Patched (PASS / GREEN)
                              </button>
                            </div>

                            {runtimeMode === 'local_server' ? (
                              <button
                                type="button"
                                className="btn primary"
                                disabled={liveExecLoading}
                                onClick={() => runLiveMmioFixture(probe.case_id, simVariant)}
                              >
                                {liveExecLoading ? 'Compiling & Running via ziglang cc...' : 'Compile & Run Live C11 Fixture'}
                              </button>
                            ) : (
                              <button
                                type="button"
                                className="btn primary"
                                disabled={isReplaying}
                                onClick={() => triggerRecordedReplay(allLines.length)}
                              >
                                {isReplaying ? 'Replaying Recorded Trace...' : 'Replay Recorded Simulation'}
                              </button>
                            )}
                          </div>

                          {liveExecError && (
                            <div className="callout bad" style={{ marginBottom: 10 }}>
                              {liveExecError}
                            </div>
                          )}

                          <div className="trace-terminal">
                            <div className="trace-line dim">
                              # Provenance: {isFresh ? `Fresh local execution (${trace.executed_at_utc || 'just now'})` : `Pre-recorded trace (${probe.recorded_at_utc || bundle.bundle_generated_at_utc || 'bundled'})`} · compiler={trace.compiler || serverCompiler} · exit_code={trace.exit_code}
                            </div>
                            {shownLines.map((ln, idx) => {
                              const cls = ln.includes('FAIL') || ln.includes('VIOLATION') || ln.includes('BUG')
                                ? 'trace-line fail'
                                : ln.includes('PASS') || ln.includes('OK')
                                  ? 'trace-line pass'
                                  : 'trace-line'
                              return (
                                <div key={idx} className={cls}>
                                  {ln}
                                </div>
                              )
                            })}
                            <div className={`trace-line ${passed ? 'pass' : 'fail'}`} style={{ marginTop: 6, fontWeight: 600 }}>
                              &gt; Assertion Verdict: {passed ? 'PASS (Exit 0 — Register invariant satisfied)' : `FAIL (Exit ${trace.exit_code} — Documented rule violated)`}
                            </div>
                          </div>

                          <div className="proves-grid">
                            <div className="proves-box yes">
                              <h4>What this simulation proves</h4>
                              <div>{activeWalkthrough.what_sim_proves}</div>
                            </div>
                            <div className="proves-box no">
                              <h4>What this does NOT prove</h4>
                              <div>{activeWalkthrough.what_sim_does_not_prove}</div>
                            </div>
                          </div>
                        </section>
                      )
                    })()}

                    <section className="panel">
                      <div className="panel-head">
                        <div className="panel-title-wrap">
                          <span className="flow-num">5</span>
                          <h3 className="panel-title">6-Level Evidence &amp; Provenance Breakdown</h3>
                        </div>
                      </div>
                      <p className="panel-sub">
                        Verified citations confirm textual and schema alignment; they do not by themselves prove an
                        engineering conclusion without historical or hardware confirmation.
                      </p>
                      <div className="evidence-list">
                        <div className="ev-row">
                          <span className="ev-icon ok">✓</span>
                          <div>
                            <strong>1. Original PDF Quote Verified</strong>
                            <div style={{ color: 'var(--muted)' }}>Verbatim match on {activeWalkthrough.doc_code} p.{activeWalkthrough.doc_page}</div>
                          </div>
                        </div>
                        <div className="ev-row">
                          <span className="ev-icon ok">✓</span>
                          <div>
                            <strong>2. Firmware Reference Verified</strong>
                            <div style={{ color: 'var(--muted)' }}>{activeWalkthrough.fw_file}</div>
                          </div>
                        </div>
                        <div className="ev-row">
                          <span className="ev-icon ok">✓</span>
                          <div>
                            <strong>3. Register Schema Verified</strong>
                            <div style={{ color: 'var(--muted)' }}>ARM CMSIS-SVD {activeWalkthrough.peripheral}.{activeWalkthrough.register}</div>
                          </div>
                        </div>
                        <div className="ev-row">
                          <span className="ev-icon ok">✓</span>
                          <div>
                            <strong>4. Historical Reference Matched</strong>
                            <div style={{ color: 'var(--muted)' }}>Ref: {activeWalkthrough.historical_commit}</div>
                          </div>
                        </div>
                        <div className="ev-row">
                          <span className="ev-icon ok">✓</span>
                          <div>
                            <strong>5. Simulated Behavior Reproduced</strong>
                            <div style={{ color: 'var(--muted)' }}>Author-written C11 fixture (RED → GREEN)</div>
                          </div>
                        </div>
                        <div className="ev-row">
                          <span className="ev-icon na">—</span>
                          <div>
                            <strong>6. Physical Silicon Confirmation</strong>
                            <div style={{ color: 'var(--muted)' }}>Not independently tested on physical hardware</div>
                          </div>
                        </div>
                      </div>
                    </section>
                  </div>
                </div>
              </div>
            )}

            {/* ALL CORPUS FINDINGS EXPLORER */}
            {xrayMode === 'explorer' && (
              <div>
                <div className="toolbar-row">
                  <div className="seg-toggle">
                    <button
                      type="button"
                      className={`seg-btn ${explorerSource === 'historical' ? 'active' : ''}`}
                      onClick={() => { setExplorerSource('historical'); setExplorerIdx(0) }}
                    >
                      Historical 2026 Runs
                    </button>
                    <button
                      type="button"
                      className={`seg-btn ${explorerSource === 'unfocused' ? 'active' : ''}`}
                      onClick={() => { setExplorerSource('unfocused'); setExplorerIdx(0) }}
                    >
                      Zero-Hint Whole-Stack
                    </button>
                    <button
                      type="button"
                      className={`seg-btn ${explorerSource === 'live' ? 'active' : ''}`}
                      onClick={() => { setExplorerSource('live'); setExplorerIdx(0) }}
                    >
                      Historical HEAD Audit Archive
                    </button>
                  </div>
                  <span style={{ fontSize: 13, color: 'var(--muted)' }}>
                    Showing {explorerRows.length} archived model findings
                  </span>
                </div>

                {explorerRows.length === 0 ? (
                  <div className="panel">No findings in this archive slice.</div>
                ) : (
                  <div className="explorer-grid">
                    <div className="finding-list">
                      {explorerRows.map((item, idx) => {
                        const ev = item.row.evidence_levels
                        const citOk = ev ? ev.citations_verified : item.row.verification.fully_grounded
                        return (
                          <button
                            key={item.key}
                            type="button"
                            className={`finding-item ${idx === explorerIdx ? 'active' : ''}`}
                            onClick={() => setExplorerIdx(idx)}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', gap: 6, marginBottom: 4 }}>
                              <span className="mono" style={{ fontSize: 11, color: 'var(--muted)' }}>{item.label}</span>
                              <span className={`badge ${citOk ? 'ok' : 'warn'}`}>
                                {citOk ? 'Citations OK' : 'Partial'}
                              </span>
                            </div>
                            <div style={{ fontSize: 13, fontWeight: 600 }}>{item.row.finding.title}</div>
                            <div className="mono" style={{ fontSize: 11, color: 'var(--muted)', marginTop: 4 }}>
                              {item.row.finding.doc_code} p.{item.row.finding.doc_page} · {item.row.finding.fw_file}:{item.row.finding.fw_line}
                            </div>
                          </button>
                        )
                      })}
                    </div>

                    {(() => {
                      const sel = explorerRows[explorerIdx] || explorerRows[0]
                      const f = sel.row.finding
                      const v = sel.row.verification
                      const ev = sel.row.evidence_levels
                      const svdKey = `${sel.family}:${(f.peripheral || '').toUpperCase()}:${(f.register || '').toUpperCase()}`
                      return (
                        <div className="stack">
                          <section className="panel">
                            <div className="panel-head">
                              <h3 className="panel-title">{f.title}</h3>
                              <div className="pill-group">
                                <span className={`badge ${v.pdf_check.status === 'verified' ? 'ok' : 'warn'}`}>
                                  PDF: {v.pdf_check.status}
                                </span>
                                <span className={`badge ${v.fw_check.verified ? 'ok' : 'bad'}`}>
                                  Source: {v.fw_check.verified ? 'verified' : 'unmatched'}
                                </span>
                                <span className={`badge ${v.svd_check.found ? 'ok' : 'warn'}`}>
                                  SVD: {v.svd_check.found ? 'verified' : 'unmatched'}
                                </span>
                                {v.snap_check?.noul !== undefined && (
                                  <span
                                    className="badge info"
                                    title="Uncalibrated model signal from subq-snap-1.3 — not a calibrated probability"
                                  >
                                    Snap 1.3 Noul (uncalibrated): {v.snap_check.noul.toFixed(3)}
                                  </span>
                                )}
                              </div>
                            </div>
                            <div className="callout warn" style={{ marginBottom: 12 }}>
                              <strong>Evidence Scope:</strong> Verified PDF, source, and register schema citations
                              confirm that the quoted passages and hardware bitfields exist. They do <em>not</em>{' '}
                              independently prove the engineering conclusion is correct without historical or
                              manufacturer confirmation.
                            </div>
                            <p style={{ fontSize: 14, color: 'var(--ink-2)', marginTop: 0 }}>{f.root_cause}</p>

                            <div className="quote-box">
                              <span className="q-label">
                                {f.doc_code} §{f.doc_section} · Cited p.{f.doc_page} (Matched p.{v.pdf_check.matched_page ?? '—'})
                              </span>
                              &ldquo;{f.doc_quote}&rdquo;
                            </div>

                            {sel.row.crop_path && (
                              <div className="pdf-frame" style={{ marginTop: 12 }}>
                                <img
                                  src={`./${sel.row.crop_path}`}
                                  alt={`${f.doc_code} page ${f.doc_page}`}
                                  onClick={() =>
                                    setLightboxImg({
                                      src: `./${sel.row.crop_path}`,
                                      caption: `${f.doc_code} §${f.doc_section} p.${v.pdf_check.matched_page || f.doc_page}`,
                                    })
                                  }
                                />
                              </div>
                            )}

                            <div style={{ marginTop: 14 }}>
                              <RegisterBitmap
                                svdEntry={v.svd_check?.found ? v.svd_check : bundle.svd_schemas[svdKey]}
                                highlightField={f.bitfield}
                              />
                            </div>

                            {ev && (
                              <div style={{ marginTop: 12, fontSize: 12, color: 'var(--muted)' }}>
                                <strong>Physical hardware confirmed:</strong> No ({ev.physical_hardware_note})
                              </div>
                            )}
                          </section>
                        </div>
                      )
                    })()}
                  </div>
                )}
              </div>
            )}
          </div>
        )}

        {/* ======================== TAB 2: BENCHMARKS ======================== */}
        {tab === 'benchmark' && (
          <div className="stack">
            {/* PANEL 1: DOCUMENT INTELLIGENCE CONSISTENCY BENCHMARK */}
            <section className="panel">
              <div className="panel-head">
                <div>
                  <p className="hero-kicker" style={{ marginBottom: 4 }}>
                    Evaluation 1 · Document Intelligence &amp; Spec-Change Consistency
                  </p>
                  <h2 className="panel-title" style={{ fontSize: 18 }}>
                    {dcSpec?.title || 'STM32F407 Rev-B Cross-Manual Engineering Consistency Audit'}
                  </h2>
                </div>
                <span className="badge info">RM0090 (1,743p) + ES0182 (45p) · 16 Requirements</span>
              </div>

              <p className="panel-sub">
                Independently defined 16-item answer key (<strong>4</strong> spec-change updates, <strong>4</strong>{' '}
                cross-manual/errata conflicts, <strong>4</strong> resolved/conditional revision &amp; variant caveats,
                and <strong>4</strong> unchanged compliant negative controls — <strong>8 negative controls total</strong>,
                with no expected count disclosed to the model). Scored deterministically with zero LLM judge, separating{' '}
                <strong>Citation Accuracy</strong> from <strong>Engineering Verdict Accuracy</strong>.
              </p>

              {docArmsSorted.length === 0 ? (
                <div className="callout info">
                  Document Consistency Benchmark runs are currently executing and will populate automatically upon export.
                </div>
              ) : (
                <div>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>Method / Arm</th>
                          <th>Pages Included</th>
                          <th>Prompt Tokens</th>
                          <th>Governing Evidence Available</th>
                          <th>Citation Acc. (Verbatim PDF Quote)</th>
                          <th>Engineering Verdict Exact</th>
                          <th>Macro-F1</th>
                          <th>Neg. Control False Alarms</th>
                          <th>Strict Joint (Verdict + Gov. Quote)</th>
                          <th>Latency</th>
                        </tr>
                      </thead>
                      <tbody>
                        {docArmsSorted.map((arm) => {
                          const m = arm.metrics
                          return (
                            <tr key={arm.arm} className={arm.arm === 'full' ? 'highlight-row' : ''}>
                              <td>
                                <strong>{ARM_LABELS[arm.arm] || arm.arm}</strong>
                                <div style={{ fontSize: 11, color: 'var(--muted)' }}>{arm.selection.strategy}</div>
                              </td>
                              <td className="mono">{arm.selection.pages_included}/{arm.selection.pages_total}</td>
                              <td className="mono">
                                {fmtTok(arm.prompt_tokens)}
                                {arm.selection.num_chunks ? (
                                  <div style={{ fontSize: 11, color: 'var(--muted)' }}>
                                    {arm.selection.num_chunks} slices (max {fmtTok(arm.max_single_call_tokens)})
                                  </div>
                                ) : null}
                              </td>
                              <td className="mono">{m.evidence_available_in_context}/{m.items_total}</td>
                              <td className="mono">
                                {m.citation_quote_verified_count}/{m.items_total} ({fmtPct(m.citation_quote_verified_count, m.items_total)})
                              </td>
                              <td className="mono">
                                <strong>{m.verdict_exact_count}/{m.items_total}</strong> ({fmtPct(m.verdict_exact_count, m.items_total)})
                              </td>
                              <td className="mono">{m.macro_f1.toFixed(3)}</td>
                              <td className="mono">
                                <span className={`badge ${m.negative_control_false_alarms === 0 ? 'ok' : 'bad'}`}>
                                  {m.negative_control_false_alarms}/{m.negative_control_total}
                                </span>
                              </td>
                              <td className="mono">
                                <strong>{m.strict_joint_count}/{m.items_total}</strong> ({fmtPct(m.strict_joint_count, m.items_total)})
                              </td>
                              <td className="mono">{arm.elapsed_s}s</td>
                            </tr>
                          )
                        })}
                      </tbody>
                    </table>
                  </div>

                  {/* Interactive Per-Item Inspector */}
                  {dcSpec && (
                    <div style={{ marginTop: 18 }}>
                      <h3 className="panel-title" style={{ marginBottom: 10 }}>
                        Per-Requirement Answer Key &amp; Arm Verdicts (Click any REQ to inspect highlighted PDF)
                      </h3>
                      <div className="pill-group" style={{ marginBottom: 12 }}>
                        {dcSpec.items.map((it) => (
                          <button
                            key={it.req_id}
                            type="button"
                            className={`case-pill ${selectedReqId === it.req_id ? 'active' : ''}`}
                            onClick={() => setSelectedReqId(it.req_id)}
                            style={{ padding: '5px 10px', fontSize: 12 }}
                          >
                            {it.req_id} · {it.subsystem}
                          </button>
                        ))}
                      </div>

                      {selectedDcItem && (
                        <div className="xray-grid">
                          <div className="panel" style={{ background: 'var(--neutral-bg)' }}>
                            <div className="panel-head">
                              <strong>{selectedDcItem.req_id}: {selectedDcItem.subsystem}</strong>
                              <span className="badge info">Expected: {selectedDcItem.expected_status}</span>
                            </div>
                            <p style={{ fontSize: 13.5, marginTop: 0 }}>{selectedDcItem.statement}</p>
                            <div className="quote-box">
                              <span className="q-label">
                                Governing Answer Key ({selectedDcItem.governing_docs.join(', ')} p.{selectedDcItem.governing_pages.join(', ')})
                              </span>
                              &ldquo;{selectedDcItem.reference_quote}&rdquo;
                            </div>
                            <p style={{ fontSize: 13, color: 'var(--ink-2)', marginTop: 10 }}>
                              <strong>Rationale:</strong> {selectedDcItem.rationale}
                            </p>
                            <div className="table-wrap" style={{ marginTop: 10 }}>
                              <table>
                                <thead>
                                  <tr>
                                    <th>Arm</th>
                                    <th>In Context</th>
                                    <th>Predicted Status</th>
                                    <th>Quote OK</th>
                                    <th>Strict Joint</th>
                                  </tr>
                                </thead>
                                <tbody>
                                  {docArmsSorted.map((arm) => {
                                    const row = arm.metrics.per_item.find((x) => x.req_id === selectedDcItem.req_id)
                                    if (!row) return null
                                    return (
                                      <tr key={arm.arm}>
                                        <td>{ARM_LABELS[arm.arm] || arm.arm}</td>
                                        <td className="mono">{row.governing_evidence_in_context ? 'Yes' : 'No'}</td>
                                        <td className="mono">
                                          <span className={`badge ${row.verdict_exact ? 'ok' : 'bad'}`}>
                                            {row.predicted_status}
                                          </span>
                                        </td>
                                        <td className="mono">{row.quote_verified ? 'Yes' : 'No'}</td>
                                        <td className="mono">{row.strict_joint_hit ? 'PASS' : 'MISS'}</td>
                                      </tr>
                                    )
                                  })}
                                </tbody>
                              </table>
                            </div>
                          </div>

                          <div>
                            {selectedDcItem.crop_path && (
                              <div className="pdf-frame">
                                <img
                                  src={`./${selectedDcItem.crop_path}`}
                                  alt={`${selectedDcItem.req_id} governing PDF page`}
                                  onClick={() =>
                                    setLightboxImg({
                                      src: `./${selectedDcItem.crop_path}`,
                                      caption: `${selectedDcItem.req_id} — ${selectedDcItem.governing_docs.join('/')} p.${selectedDcItem.governing_pages.join(',')}`,
                                    })
                                  }
                                />
                              </div>
                            )}
                          </div>
                        </div>
                      )}
                    </div>
                  )}
                </div>
              )}
            </section>

            {/* PANEL 2: FOCUSED 2026 HISTORICAL BENCHMARK */}
            <section className="panel">
              <div className="panel-head">
                <div>
                  <p className="hero-kicker" style={{ marginBottom: 4 }}>
                    Evaluation 2 · Focused Single-File Historical Firmware Benchmark
                  </p>
                  <h2 className="panel-title" style={{ fontSize: 18 }}>
                    10 Post-Cutoff 2026 Upstream Zephyr Fixes ({bundle.runs.length} Completed Trials)
                  </h2>
                </div>
              </div>

              <div className="callout warn">
                <strong>Transparent Result (Retrieval Win on Focused Single-File Queries):</strong> When the target
                driver filename is supplied up front, 128K retrieval baselines (<strong>BM25 5/10 strict</strong>,{' '}
                <strong>Hybrid RRF 5/10</strong>, <strong>2-Pass Agentic 5/10</strong>) matched or beat single-pass
                4M full context at low reasoning effort (<strong>4/10 strict</strong>). We publish this finding
                prominently: a large context window does not automatically win when the user already knows which file
                to search.
              </div>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Arm</th>
                      <th>Completed Trials</th>
                      <th>Avg Prompt Tokens</th>
                      <th>PDF Quote Verified (Citation)</th>
                      <th>Firmware Ref Verified (Citation)</th>
                      <th>SVD Schema Verified (Citation)</th>
                      <th>Mechanism Match (Automated)</th>
                      <th>Strict Historical Match</th>
                      <th>Avg Latency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {focusedArmStats.map((s) => (
                      <tr key={s.arm} className={s.arm === 'full' ? 'highlight-row' : ''}>
                        <td><strong>{ARM_LABELS[s.arm] || s.arm}</strong></td>
                        <td className="mono">{s.n} / {s.arm === 'firmware_only' ? '3 (U5 subset)' : '10'}</td>
                        <td className="mono">{fmtTok(s.avgTok)}</td>
                        <td className="mono">{s.pdfOk}/{s.totalF}</td>
                        <td className="mono">{s.fwOk}/{s.totalF}</td>
                        <td className="mono">{s.svdOk}/{s.totalF}</td>
                        <td className="mono">{s.mech}/{s.n}</td>
                        <td className="mono"><strong>{s.strict}/{s.n}</strong></td>
                        <td className="mono">{s.avgSec}s</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>

            {/* PANEL 3: ZERO-HINT WHOLE-STACK DISCOVERY */}
            <section className="panel">
              <div className="panel-head">
                <div>
                  <p className="hero-kicker" style={{ marginBottom: 4 }}>
                    Evaluation 3 · Zero-Hint Whole-Stack Discovery (No Target File Query)
                  </p>
                  <h2 className="panel-title" style={{ fontSize: 18 }}>
                    Unfocused Multi-Driver Sweeps ({(bundle.unfocused_runs || []).length} Completed Runs)
                  </h2>
                </div>
              </div>
              <p className="panel-sub">
                Without naming which driver file is broken, 128K retrieval drops to <strong>0/6</strong> on STM32U5
                and <strong>0/3</strong> strict on STM32H7, while 512K and 1M context caps truncate the Reference
                Manual entirely (<strong>0</strong> deep RM findings vs. <strong>6</strong> on Full 3.73M). Note that
                even Full 3.73M at low effort only recovered <strong>1/6</strong> planted U5 bugs, showing real recall
                headroom remains at 3.7M scale.
              </p>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Family</th>
                      <th>Arm</th>
                      <th>Prompt Tokens</th>
                      <th>Total Findings</th>
                      <th>Deep RM Findings</th>
                      <th>PDF / FW Citations Verified</th>
                      <th>Historical Recall (Strict)</th>
                      <th>Latency</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(bundle.unfocused_runs || []).map((u, idx) => {
                      const fam = (u.family || (u.cases_total === 3 ? 'stm32h7' : 'stm32u5')).toUpperCase()
                      const rmCount = (u.findings || []).filter((r) =>
                        String(r.finding?.doc_code || '').toUpperCase().startsWith('RM')
                      ).length
                      return (
                        <tr key={idx} className={u.arm === 'full' ? 'highlight-row' : ''}>
                          <td className="mono"><strong>{fam}</strong></td>
                          <td><strong>{ARM_LABELS[u.arm] || u.arm}</strong></td>
                          <td className="mono">{fmtTok(u.prompt_tokens)}</td>
                          <td className="mono">{u.total_findings}</td>
                          <td className="mono"><strong>{rmCount}</strong></td>
                          <td className="mono">{u.pdf_verified}/{u.total_findings} PDF · {u.fw_verified}/{u.total_findings} FW</td>
                          <td className="mono">
                            {u.recall_count}/{u.cases_total} mech · <strong>{u.strict_count}/{u.cases_total}</strong> strict
                          </td>
                          <td className="mono">{u.elapsed_s}s</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>

              {bundle.u5_deep_manual_adjudication && (
                <div style={{ marginTop: 18 }}>
                  <h3 className="panel-title" style={{ marginBottom: 6 }}>
                    Pooled Source Adjudication of the 6 Deep RM0456 Findings (Full 3.73M vs. All Baselines)
                  </h3>
                  <p className="panel-sub">
                    Distinguishes findings corroborated by <strong>independent published vendor/upstream code</strong> (
                    <code>STMicroelectronics/stm32u5xx-hal-driver</code>{' '}
                    <code>HAL_DMA_Abort</code> &amp; <code>HAL_PWREx_EnableVddA</code>; Zephyr{' '}
                    <code>adc_stm32.c</code> &amp; <code>dma_stm32u5.c:988-1003</code>) from{' '}
                    <strong>project self-adjudication</strong> against official RM0456/DS13737 PDFs and local source
                    snapshots (no external human review panel). Result:{' '}
                    <strong>{bundle.u5_deep_manual_adjudication.summary.confirmed_substantive} confirmed substantive</strong>,{' '}
                    <strong>{bundle.u5_deep_manual_adjudication.summary.confirmed_conditional} confirmed conditional</strong>, and{' '}
                    <strong>{bundle.u5_deep_manual_adjudication.summary.unsupported_or_refuted} refuted/unsupported</strong>{' '}
                    — <strong>0/6</strong> were found by BM25, Hybrid RRF, 512K, or 1M caps.
                  </p>
                  <div className="table-wrap">
                    <table>
                      <thead>
                        <tr>
                          <th>ID</th>
                          <th>RM0456 Ref</th>
                          <th>Source Location</th>
                          <th>Adjudicated Verdict &amp; Validation Basis</th>
                          <th>Baselines Finding It</th>
                          <th>Published Vendor / Source Evidence Note</th>
                        </tr>
                      </thead>
                      <tbody>
                        {bundle.u5_deep_manual_adjudication.findings.map((af) => (
                          <tr key={af.id}>
                            <td className="mono"><strong>{af.id}</strong></td>
                            <td className="mono">
                              {af.rm_ref}
                              {af.crop_path && (
                                <div>
                                  <button
                                    type="button"
                                    className="btn"
                                    style={{ padding: '2px 7px', fontSize: 11, marginTop: 4 }}
                                    onClick={() =>
                                      setLightboxImg({
                                        src: `./${af.crop_path}`,
                                        caption: `${af.id} — ${af.rm_ref}`,
                                      })
                                    }
                                  >
                                    View PDF
                                  </button>
                                </div>
                              )}
                            </td>
                            <td className="mono" style={{ fontSize: 11.5 }}>{af.fw_ref}</td>
                            <td>
                              <span
                                className={`badge ${
                                  af.verdict === 'confirmed_substantive'
                                    ? 'ok'
                                    : af.verdict === 'confirmed_conditional'
                                      ? 'warn'
                                      : 'bad'
                                }`}
                              >
                                {af.verdict.replace(/_/g, ' ')}
                              </span>
                              {af.validation_basis && (
                                <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 4 }}>
                                  {af.validation_basis === 'project_self_adjudication_only'
                                    ? 'Self-adjudicated only'
                                    : 'Corroborated by ST HAL / Zephyr'}
                                </div>
                              )}
                            </td>
                            <td className="mono">0 / 4 baselines</td>
                            <td style={{ fontSize: 12.5, color: 'var(--ink-2)' }}>
                              {af.evidence_note}
                              {af.independent_published_evidence && (
                                <div style={{ fontSize: 11.5, color: 'var(--muted)', marginTop: 4 }}>
                                  <strong>Published Ref:</strong> {af.independent_published_evidence}
                                </div>
                              )}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              )}
            </section>

            {/* PANEL 4: PAIRED CLEAN POST-FIX CONTROLS */}
            <section className="panel">
              <div className="panel-head">
                <div>
                  <p className="hero-kicker" style={{ marginBottom: 4 }}>
                    Evaluation 4 · Paired Clean Post-Fix Controls (False-Positive Audit)
                  </p>
                  <h2 className="panel-title" style={{ fontSize: 18 }}>
                    Post-Fix Patched Drivers ({(bundle.controls || []).length} Completed BM25 Controls)
                  </h2>
                </div>
              </div>
              <p className="panel-sub">
                Running the exact same BM25 prompt against already-patched drivers (with errata comments stripped)
                produced <strong>2/5 false alarms</strong> under the automated scorer—illustrating why both citation
                checks and automated keyword/section matchers require manual inspection.
              </p>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Case ID</th>
                      <th>Arm</th>
                      <th>Prompt Tokens</th>
                      <th>Findings Emitted</th>
                      <th>PDF / FW Verified</th>
                      <th>False Alarm on Fixed Bug</th>
                      <th>Manual Inspection Note</th>
                    </tr>
                  </thead>
                  <tbody>
                    {(bundle.controls || []).map((c) => {
                      const fp = Boolean(c.false_positive_on_fixed_bug)
                      const note =
                        c.case_id === 'h7_spi_txp_tsize'
                          ? 'False positive: claimed ll_disable_spi clears EOTIE after SPE (verified false at spi_stm32.h:320-324).'
                          : c.case_id === 'u5_vrefbuf_ready'
                            ? 'Automated scorer triggered on separate unfixed VREFBUF issues in the same file (VRS/TRIM order, unbounded VRR poll).'
                            : 'Correctly avoided flagging the already-fixed bug.'
                      return (
                        <tr key={`${c.arm}::${c.case_id}`}>
                          <td className="mono">{c.case_id}</td>
                          <td>{ARM_LABELS[c.arm] || c.arm}</td>
                          <td className="mono">{fmtTok(c.prompt_tokens)}</td>
                          <td className="mono">{c.summary?.total_findings ?? 0}</td>
                          <td className="mono">
                            {c.summary?.pdf_verified_quotes ?? 0}/{c.summary?.total_findings ?? 0} PDF ·{' '}
                            {c.summary?.fw_verified ?? 0}/{c.summary?.total_findings ?? 0} FW
                          </td>
                          <td>
                            <span className={`badge ${fp ? 'bad' : 'ok'}`}>
                              {fp ? 'False Alarm' : 'Clean Pass'}
                            </span>
                          </td>
                          <td style={{ fontSize: 12.5, color: 'var(--ink-2)' }}>{note}</td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            </section>

            {/* PANEL 4B: COMPETITIVE CONTEXT (SELF-REPORTED COMPETITOR METRICS) */}
            <section className="panel">
              <div className="panel-head">
                <div>
                  <h3 className="panel-title">Public Competition Landscape Comparison</h3>
                  <p className="panel-sub">
                    Metrics below summarize publicly posted competitor READMEs (verified Dec 18, 2026) alongside
                    SiliconProof&apos;s design trade-offs. Competitors operate on different domains and benchmarks.
                  </p>
                </div>
              </div>
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Project</th>
                      <th>Domain &amp; Context Scale</th>
                      <th>Reported Long-Context vs Baseline</th>
                      <th>Ground-Truth Basis</th>
                      <th>Interactive / Verification Artifacts</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td><strong>Faultline</strong></td>
                      <td>Cloud incident traces &amp; telemetry (3.04M tok / trial)</td>
                      <td className="mono">24/25 faults, 0/30 RH vs 0–1/5 RAG (432/432 cites)</td>
                      <td>Author-seeded incident faults</td>
                      <td>RCA replay graph + citation resolver</td>
                    </tr>
                    <tr>
                      <td><strong>ClauseWake</strong></td>
                      <td>Procurement tender / contract review (856p PDF)</td>
                      <td className="mono">10/10 vs 7/10 BM25 &amp; Hybrid, 5/10 dense</td>
                      <td>Pre-seeded / public tender clauses</td>
                      <td>Public Railway deployment accepting custom PDFs</td>
                    </tr>
                    <tr>
                      <td><strong>Resident</strong></td>
                      <td>Codebase architectural review (1.30M–3.33M tok)</td>
                      <td className="mono">15/16 aiohttp vs 0–3/16 split; 10/12 prom vs 0/12 1M</td>
                      <td>SHA-256 sealed architectural answer keys</td>
                      <td>CLI + MCP server workflow</td>
                    </tr>
                    <tr>
                      <td><strong>RecallRadar</strong></td>
                      <td>Automotive NHTSA safety complaints (0.92M–3.66M tok)</td>
                      <td className="mono">3/5 historical recalls 6 mo pre-action (625/625 ODI IDs)</td>
                      <td>Real NHTSA recall dates + prospective blind watchlist</td>
                      <td>Complaint evidence dashboard</td>
                    </tr>
                    <tr>
                      <td><strong>Spall</strong></td>
                      <td>16 CA ADU municipal ordinances + HCD letters</td>
                      <td className="mono">44% (165/375) vs 46% (173/375) section-BM25 (p=0.475)</td>
                      <td>Real HCD state-review violation letters + quote filter</td>
                      <td>Side-by-side ordinance audit table</td>
                    </tr>
                    <tr>
                      <td><strong>DriftRead</strong></td>
                      <td>Spec + Source + Docs in 1 request (~3.6M tok)</td>
                      <td className="mono">Mechanical quote verification + multi-run merge</td>
                      <td>Unlabeled multi-run CLI merge workflow</td>
                      <td>CLI verifier (sweep/triage early stage)</td>
                    </tr>
                    <tr>
                      <td><strong>SiliconProof</strong></td>
                      <td>Official STMicroelectronics PDFs (2,142–4,183p; 1.48M–3.14M tok) + firmware + SVD</td>
                      <td className="mono">U5 V2: 7/11 (63.6%, 0.636 F1, 70/70 cites) vs 0.294–0.400 retrieval &amp; 0/11 512K (F4/V1 competitive)</td>
                      <td>Source-backed ST keys + ST HAL/Zephyr commits + 11/11 C11 probes</td>
                      <td>Hardware X-Ray, PDF highlighter, 32-bit SVD bitfields, 11 C11 probes, no-key replay</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </section>

            {/* PANEL 5: SCORER AUDIT & REPRODUCIBILITY */}
            <section className="panel">
              <h3 className="panel-title" style={{ marginBottom: 8 }}>
                Automated Scorer Audit, Limitations &amp; Reproducible Commands
              </h3>
              <ul style={{ margin: '0 0 14px', paddingLeft: 20, fontSize: 13.5, color: 'var(--ink-2)' }}>
                <li>
                  <strong>Where automated historical scoring can over-credit:</strong> <code>match_ground_truth</code>{' '}
                  checks file path + errata section number + word-boundary <code>mechanism_groups</code>. If a finding
                  cites the right file and discusses another bug sharing register keywords (as seen on the{' '}
                  <code>u5_vrefbuf_ready</code> clean control), automated scoring can mark a match even without causal
                  equivalence. The Document Consistency benchmark avoids this via exact 4-class status matching plus
                  governing-page PDF verification.
                </li>
                <li>
                  <strong>No unmatched comparisons:</strong> Focused historical runs (filename given), zero-hint
                  whole-stack sweeps (no filename), and the RM0090+ES0182 consistency audit are reported in strictly
                  separate tables with exact denominators.
                </li>
              </ul>
              <div className="code-card">
                <div className="code-card-head" style={{ background: '#1e293b', color: '#cbd5e1' }}>
                  <span>REPRODUCIBLE EVALUATION COMMANDS (WINDOWS POWERSHELL / UNIX)</span>
                </div>
                <pre>{`# 1. Run offline unit tests, SVD checks, and all 11 C11 MMIO simulation fixtures (zero API key)
python -m pytest -q

# 2. Verify Document Consistency 16/16 answer key verbatim against RM0090 + ES0182 PDFs (zero API key)
python -m siliconproof.doc_consistency --verify-key-only

# 3. Reproduce full 6-arm Document Intelligence Consistency Benchmark (requires SUBQ_API_KEY)
python -m siliconproof.doc_consistency --arms bm25_32k bm25_128k hybrid_128k window_512k doc_by_doc full

# 4. Reproduce 2026 Historical Benchmark & Paired Clean Controls
python -m siliconproof.benchmark --snap
python -m siliconproof.benchmark --controls --arms bm25_128k

# 5. Export updated web bundle & launch local server with genuine live C11 execution
python -m siliconproof.server --export
python -m siliconproof.server`}</pre>
              </div>
            </section>
          </div>
        )}

        {/* ======================== TAB 3: C11 SIMULATIONS ======================== */}
        {tab === 'mmio' && (
          <div className="stack">
            <section className="panel">
              <div className="panel-head">
                <div>
                  <p className="hero-kicker" style={{ marginBottom: 4 }}>
                    Controlled Hardware Register Simulations
                  </p>
                  <h2 className="panel-title" style={{ fontSize: 18 }}>
                    {bundle.mmio_probes.length} Author-Written C11 MMIO Fixtures (Pre-Fix FAIL → Patched PASS)
                  </h2>
                </div>
                <span className={`badge ${runtimeMode === 'local_server' ? 'ok' : 'warn'}`}>
                  {runtimeMode === 'local_server'
                    ? `Local Live Compiler Ready (${serverCompiler})`
                    : 'Static Hosting · Pre-Recorded Simulation Traces'}
                </span>
              </div>

              <div className="callout info" style={{ marginBottom: 14 }}>
                <strong>Scope &amp; Provenance:</strong> Every probe below is an{' '}
                <strong>author-written C11 register-state simulation fixture</strong> modeled from official ARM
                CMSIS-SVD addresses and STMicroelectronics manuals. It is <strong>not</strong> execution of original
                production Zephyr binaries and is <strong>not</strong> physical STM32 silicon validation.
                {runtimeMode === 'static_replay'
                  ? ' Because this page is served statically, clicking Replay Recorded Simulation replays the recorded execution trace without claiming to compile.'
                  : ' Connected to local FastAPI server: clicking Compile & Run Live C11 Fixture genuinely compiles and executes the C11 source via ziglang cc.'}
              </div>

              <div className="pill-group" style={{ marginBottom: 16 }}>
                {bundle.mmio_probes.map((p) => (
                  <button
                    key={p.case_id}
                    type="button"
                    className={`case-pill ${activeProbe?.case_id === p.case_id ? 'active' : ''}`}
                    onClick={() => {
                      setActiveProbeId(p.case_id)
                      setReplayVisibleCount(999)
                      setLiveExecError(null)
                    }}
                  >
                    <span className="step-num">{p.red_to_green ? 'R→G' : 'ERR'}</span>
                    <span>{p.case_id}</span>
                  </button>
                ))}
              </div>

              {activeProbe && (() => {
                const { trace, isFresh } = getActiveTrace(activeProbe, simVariant)
                const lines = splitTraceLines(trace)
                const shown = lines.slice(0, replayVisibleCount)
                const passed = trace.exit_code === 0
                return (
                  <div>
                    <div className="panel-head">
                      <div>
                        <h3 className="panel-title">{activeProbe.title}</h3>
                        <div className="mono" style={{ fontSize: 12, color: 'var(--muted)' }}>
                          SVD: {activeProbe.svd} · Peripheral: {activeProbe.peripheral}
                        </div>
                      </div>
                      <span className={`badge ${isFresh ? 'ok' : 'warn'}`}>
                        {isFresh ? 'Fresh Live C11 Execution' : 'Recorded Simulation Trace'}
                      </span>
                    </div>

                    <div className="sim-controls">
                      <div className="seg-toggle">
                        <button
                          type="button"
                          className={`seg-btn ${simVariant === 'pre_fix' ? 'active' : ''}`}
                          onClick={() => {
                            setSimVariant('pre_fix')
                            setReplayVisibleCount(999)
                            setLiveExecError(null)
                          }}
                        >
                          Pre-Fix Sequence (FAIL)
                        </button>
                        <button
                          type="button"
                          className={`seg-btn ${simVariant === 'post_fix' ? 'active' : ''}`}
                          onClick={() => {
                            setSimVariant('post_fix')
                            setReplayVisibleCount(999)
                            setLiveExecError(null)
                          }}
                        >
                          Patched Sequence (PASS)
                        </button>
                      </div>

                      {runtimeMode === 'local_server' ? (
                        <button
                          type="button"
                          className="btn primary"
                          disabled={liveExecLoading}
                          onClick={() => runLiveMmioFixture(activeProbe.case_id, simVariant)}
                        >
                          {liveExecLoading ? 'Compiling & Executing via ziglang cc...' : 'Compile & Run Live C11 Fixture'}
                        </button>
                      ) : (
                        <button
                          type="button"
                          className="btn primary"
                          disabled={isReplaying}
                          onClick={() => triggerRecordedReplay(lines.length)}
                        >
                          {isReplaying ? 'Replaying Recorded Simulation...' : 'Replay Recorded Simulation'}
                        </button>
                      )}
                    </div>

                    {liveExecError && (
                      <div className="callout bad" style={{ marginBottom: 10 }}>
                        {liveExecError}
                      </div>
                    )}

                    <div className="trace-terminal">
                      <div className="trace-line dim">
                        # Mode: {isFresh ? `LIVE EXECUTION (${trace.executed_at_utc || 'now'})` : `RECORDED TRACE (${activeProbe.recorded_at_utc || bundle.bundle_generated_at_utc || 'bundled'})`} · Fixture: author-written C11 · Exit Code: {trace.exit_code}
                      </div>
                      {shown.map((ln, i) => (
                        <div
                          key={i}
                          className={
                            ln.includes('FAIL') || ln.includes('VIOLATION') || ln.includes('BUG')
                              ? 'trace-line fail'
                              : ln.includes('PASS') || ln.includes('OK')
                                ? 'trace-line pass'
                                : 'trace-line'
                          }
                        >
                          {ln}
                        </div>
                      ))}
                      <div className={`trace-line ${passed ? 'pass' : 'fail'}`} style={{ marginTop: 6, fontWeight: 600 }}>
                        &gt; Result: {passed ? 'PASS (exit_code=0)' : `FAIL (exit_code=${trace.exit_code})`}
                      </div>
                    </div>
                  </div>
                )
              })()}
            </section>
          </div>
        )}

        {/* ======================== TAB 4: VERIFICATION PROTOCOL ======================== */}
        {tab === 'protocol' && (
          <div className="stack">
            <section className="panel">
              <p className="hero-kicker" style={{ marginBottom: 4 }}>
                Transparent Evidence Taxonomy
              </p>
              <h2 className="panel-title" style={{ fontSize: 18, marginBottom: 10 }}>
                6 Distinct Levels of Verification (What Each Check Proves — and What It Does Not)
              </h2>
              <p className="panel-sub">
                A verified PDF quote and CMSIS-SVD register reference prove that the model did not hallucinate text or
                register addresses. They do <strong>not</strong> establish that an engineering conclusion is correct.
                SiliconProof separates every evidence layer explicitly:
              </p>

              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Level</th>
                      <th>Verification Layer</th>
                      <th>Mechanism</th>
                      <th>What It Establishes</th>
                      <th>What It Does NOT Establish</th>
                    </tr>
                  </thead>
                  <tbody>
                    <tr>
                      <td className="mono"><strong>L1</strong></td>
                      <td><strong>Original PDF Quote Verified</strong></td>
                      <td><code>pypdfium2</code> text extraction + normalized verbatim match</td>
                      <td>The quoted requirement appears verbatim on the cited STMicroelectronics PDF page.</td>
                      <td>Does not prove the requirement applies to the target silicon revision or driver path.</td>
                    </tr>
                    <tr>
                      <td className="mono"><strong>L2</strong></td>
                      <td><strong>Firmware Reference Verified</strong></td>
                      <td>Exact file &amp; line lookup in local repository snapshot</td>
                      <td>The cited code statement exists verbatim at the reported file and line.</td>
                      <td>Does not prove surrounding guards or caller preconditions fail to protect it.</td>
                    </tr>
                    <tr>
                      <td className="mono"><strong>L3</strong></td>
                      <td><strong>Register Schema Verified</strong></td>
                      <td>Official ARM CMSIS-SVD XML parser (with <code>derivedFrom</code> resolution)</td>
                      <td>The peripheral base address, register offset, and bitfield mask exist in silicon specs.</td>
                      <td>Does not prove the firmware writes an invalid bit value at runtime.</td>
                    </tr>
                    <tr>
                      <td className="mono"><strong>L4</strong></td>
                      <td><strong>Historical / Answer-Key Matched</strong></td>
                      <td>Exact 4-class status key (Doc Consistency) or upstream 2026 commit match (Historical)</td>
                      <td>Matches an independently authored ground-truth answer key or merged upstream commit.</td>
                      <td>On historical firmware, automated keyword/section matching can over-credit without causal review.</td>
                    </tr>
                    <tr>
                      <td className="mono"><strong>L5</strong></td>
                      <td><strong>Simulated Behavior Reproduced</strong></td>
                      <td>Author-written C11 MMIO fixtures compiled via <code>ziglang cc</code></td>
                      <td>Pre-fix register sequence violates the documented invariant (FAIL); patched sequence satisfies it (PASS).</td>
                      <td>Not execution of original production Zephyr binaries; models the register contract in isolation.</td>
                    </tr>
                    <tr>
                      <td className="mono"><strong>L6</strong></td>
                      <td><strong>Physical Hardware Confirmation</strong></td>
                      <td>Bench oscilloscope / physical STM32 silicon board</td>
                      <td>Empirical failure and fix confirmation on real silicon.</td>
                      <td><strong>Not performed in SiliconProof.</strong> Marked explicitly as unconfirmed on physical hardware.</td>
                    </tr>
                  </tbody>
                </table>
              </div>

              <div className="callout warn" style={{ marginTop: 16, marginBottom: 0 }}>
                <strong>Model Confidence Signal Note:</strong> Where <code>subq-snap-1.3</code> <code>noul</code> scores
                appear in archived audit records, they are labeled strictly as{' '}
                <strong>Snap 1.3 Noul Score (uncalibrated model signal)</strong>—never as calibrated probabilities—as
                no independent probability calibration curve has been demonstrated.
              </div>
            </section>
          </div>
        )}
      </main>

      {/* Full-Page PDF Lightbox */}
      {lightboxImg && (
        <div className="modal-backdrop" onClick={() => setLightboxImg(null)}>
          <div className="modal-card" onClick={(e) => e.stopPropagation()}>
            <div className="modal-head">
              <strong>{lightboxImg.caption}</strong>
              <button type="button" className="btn" onClick={() => setLightboxImg(null)}>
                Close
              </button>
            </div>
            <div className="modal-body">
              <img src={lightboxImg.src} alt={lightboxImg.caption} />
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export default App
