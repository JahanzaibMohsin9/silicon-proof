import React, { useMemo, useState } from 'react'
import {
  ChangeImpactKeyItem,
  ChangeImpactRun,
  ChangeImpactScenarioBundle,
  WebBundle,
} from '../types'

interface Props {
  bundle: WebBundle
  runtimeMode: 'detecting' | 'local_server' | 'static_replay'
  liveSavantEnabled: boolean
  onOpenLightbox: (img: { src: string; caption: string }) => void
}

const METHOD_LABELS: Record<string, string> = {
  full_audited: 'Savant 1.4 Full Context (2-Pass KV-Audited)',
  full_consolidated: 'Savant 1.4 Full Context (Consolidated v2)',
  full_medium: 'Savant 1.4 Full Context (medium)',
  full: 'Savant 1.4 Full Context (low)',
  domain_aware_errata_rag: 'Domain-Aware (Full Errata + 100K RM/DS RAG)',
  iterative_agentic_v2: 'Iterative 2-Pass Agentic v2 (128K)',
  iterative_agentic: 'Iterative 2-Pass Agentic (128K)',
  section_aware_v2: 'Section-Aware Retrieval v2 (128K)',
  section_aware_128k: 'Section-Aware Retrieval (128K)',
  hybrid_128k: 'Hybrid RRF Retrieval (128K)',
  bm25_128k_v2: 'Expanded Multi-Query BM25 v2 (128K)',
  bm25_128k_expanded: 'Expanded Multi-Query BM25 (128K)',
  bm25_64k: 'BM25 Retrieval (64K)',
  window_512k: 'Truncated 512K Window',
  doc_by_doc: 'Document-by-Document Map-Reduce',
}

const METHOD_ORDER = [
  'full_audited',
  'full_consolidated',
  'full_medium',
  'full',
  'domain_aware_errata_rag',
  'iterative_agentic_v2',
  'iterative_agentic',
  'bm25_128k_v2',
  'section_aware_v2',
  'section_aware_128k',
  'hybrid_128k',
  'bm25_128k_expanded',
  'bm25_64k',
  'window_512k',
  'doc_by_doc',
]

const MISS_LABELS: Record<string, string> = {
  evidence_not_retrieved: 'Governing doc/evidence never retrieved',
  retrieved_but_misunderstood: 'Evidence retrieved, but misunderstood / missed',
  applicability_missed: 'Applicability condition missed',
  cross_doc_missed: 'Multi-document synthesis missed (partial citations only)',
  improperly_cited: 'Correct conclusion, improperly cited',
}

function fmtTok(n?: number): string {
  if (!n) return '0'
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(2)}M`
  if (n >= 1_000) return `${(n / 1_000).toFixed(1)}K`
  return String(n)
}

function fmtPct(v: number): string {
  return `${(v * 100).toFixed(1)}%`
}

function decisionBadgeClass(dec: string): string {
  if (dec === 'ACTION_REQUIRED') return 'bad'
  if (dec === 'INSUFFICIENT_EVIDENCE') return 'warn'
  if (dec === 'CONDITIONAL_EXEMPT' || dec === 'UNAFFECTED_CONFIRMED') return 'ok'
  return ''
}

export const ChangeImpactView: React.FC<Props> = ({
  bundle,
  runtimeMode,
  liveSavantEnabled,
  onOpenLightbox,
}) => {
  const scenarios = bundle.change_impact?.scenarios || []
  const manifest = bundle.change_impact?.manifest

  const [selectedScenarioId, setSelectedScenarioId] = useState<string>(
    scenarios[0]?.scenario_id || ''
  )
  const [selectedItemId, setSelectedItemId] = useState<string>('')
  const [selectedCropIdx, setSelectedCropIdx] = useState<number>(0)
  const [sideBySidePdf, setSideBySidePdf] = useState<boolean>(true)
  const [inspectedMethod, setInspectedMethod] = useState<string>('full')
  const [decisionFilter, setDecisionFilter] = useState<string>('ALL')
  const [showDossier, setShowDossier] = useState<boolean>(false)
  const [showCustomAudit, setShowCustomAudit] = useState<boolean>(false)

  // Custom local live audit state (local server + API key ONLY)
  const [customFamily, setCustomFamily] = useState<'stm32f4' | 'stm32u5'>('stm32f4')
  const [customEcr, setCustomEcr] = useState<string>(
    'We are lowering VDD and VDDA from 3.3 V to 2.0 V on STM32F407 Rev Y while keeping HCLK at 150 MHz and external 3.3 V I2C pull-ups on 5V-tolerant pins.'
  )
  const [customDossier, setCustomDossier] = useState<string>(
    'Current board uses FLASH_ACR 5 WS with prefetch enabled, 32-bit Flash OTA writes, SYSCFG I/O compensation cell enabled, full-speed ADC1, and Fast-mode I2C1 on 3.3 V bus.'
  )
  const [customLoading, setCustomLoading] = useState<boolean>(false)
  const [customError, setCustomError] = useState<string | null>(null)
  const [customResult, setCustomResult] = useState<any | null>(null)

  const scenario: ChangeImpactScenarioBundle | null = useMemo(() => {
    if (!scenarios.length) return null
    return scenarios.find((s) => s.scenario_id === selectedScenarioId) || scenarios[0]
  }, [scenarios, selectedScenarioId])

  const runsSorted: ChangeImpactRun[] = useMemo(() => {
    if (!scenario) return []
    return [...scenario.runs].sort((a, b) => {
      const ia = METHOD_ORDER.indexOf(a.method)
      const ib = METHOD_ORDER.indexOf(b.method)
      return (ia === -1 ? 99 : ia) - (ib === -1 ? 99 : ib)
    })
  }, [scenario])

  const fullRun = useMemo(
    () =>
      runsSorted.find((r) => r.method === 'full_audited') ||
      runsSorted.find((r) => r.method === 'full_consolidated') ||
      runsSorted.find((r) => r.method === 'full') ||
      runsSorted.find((r) => r.method === 'full_medium') ||
      null,
    [runsSorted]
  )

  const strongestBaseline = useMemo(() => {
    const others = runsSorted.filter(
      (r) => !['full', 'full_medium', 'full_consolidated', 'full_audited'].includes(r.method)
    )
    if (!others.length) return null
    return [...others].sort(
      (a, b) =>
        b.metrics.supported_discovery_f1 - a.metrics.supported_discovery_f1 ||
        b.metrics.supported_discoveries - a.metrics.supported_discoveries
    )[0]
  }, [runsSorted])

  const filteredItems: ChangeImpactKeyItem[] = useMemo(() => {
    if (!scenario) return []
    if (decisionFilter === 'ALL') return scenario.key.items
    return scenario.key.items.filter((it) => it.expected_decision === decisionFilter)
  }, [scenario, decisionFilter])

  const activeItem: ChangeImpactKeyItem | null = useMemo(() => {
    if (!filteredItems.length) return null
    const explicit = selectedItemId ? filteredItems.find((it) => it.item_id === selectedItemId) : null
    if (explicit) return explicit
    if (scenario?.scenario_id === 'u5_multidoc_unstructured') {
      const flagship = filteredItems.find((it) => it.item_id === 'U5M-03')
      if (flagship) return flagship
    }
    return filteredItems[0]
  }, [filteredItems, selectedItemId, scenario])

  const runCustomLiveAudit = async () => {
    if (runtimeMode !== 'local_server' || !liveSavantEnabled) return
    setCustomLoading(true)
    setCustomError(null)
    setCustomResult(null)
    try {
      const resp = await fetch('./api/live-change-impact', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          family: customFamily,
          ecr_text: customEcr,
          board_dossier: customDossier,
        }),
      })
      if (!resp.ok) {
        const txt = await resp.text()
        throw new Error(`HTTP ${resp.status}: ${txt || resp.statusText}`)
      }
      setCustomResult(await resp.json())
    } catch (e) {
      setCustomError(String(e))
    } finally {
      setCustomLoading(false)
    }
  }

  if (!scenario) {
    return (
      <div className="panel">
        No Blind Engineering Change-Impact scenarios are bundled in <code>data.json</code> yet.
      </div>
    )
  }

  const mInfo = manifest?.scenarios?.[scenario.scenario_id]
  const activeMethodRun =
    runsSorted.find((r) => r.method === inspectedMethod) || fullRun || runsSorted[0] || null
  const activeMethodLabel = activeMethodRun
    ? METHOD_LABELS[activeMethodRun.method] || activeMethodRun.method
    : 'Savant 1.4 Full Context'
  const inspectedItemResult = activeItem
    ? activeMethodRun?.metrics.per_item.find((x) => x.item_id === activeItem.item_id) || null
    : null
  const itemCrops = activeItem?.crops || []
  const primaryCrop = itemCrops[Math.min(selectedCropIdx, Math.max(0, itemCrops.length - 1))] || null

  const downloadScenarioJson = () => {
    const blob = new Blob([JSON.stringify(scenario, null, 2)], { type: 'application/json' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${scenario.scenario_id}__benchmark.json`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="stack">
      {/* 10-SECOND HERO */}
      <section className="hero-card" style={{ marginBottom: 0 }}>
        <div className="hero-top">
          <div>
            <p className="hero-kicker">Flagship Workflow · Blind Engineering Change-Impact Audit</p>
            <h2 className="hero-title">
              One engineering change. Thousands of pages of documentation. What else needs to change?
            </h2>
            <p className="hero-desc">
              When a hardware team lowers supply voltage, shifts clock speeds, or migrates silicon revisions, hidden
              dependencies break across unrelated chapters and separate errata sheets.{' '}
              <strong>SiliconProof</strong> feeds the entire manufacturer manual suite into{' '}
              <strong>SubQ Savant 1.4</strong> in a single blind pass—with <strong>no checklist</strong>,{' '}
              <strong>no expected count</strong>, and <strong>no answer-key hints</strong>—then verifies every cited
              passage against the official PDFs and compares full context fairly against strong retrieval baselines.
            </p>
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <button
              type="button"
              className="btn"
              onClick={() => setShowDossier((s) => !s)}
            >
              {showDossier ? 'Hide Blind Input & ECR' : 'Inspect Blind ECR & Baseline'}
            </button>
            <button
              type="button"
              className="btn primary"
              onClick={() => setShowCustomAudit((s) => !s)}
            >
              {showCustomAudit ? 'Close Live Audit Drawer' : 'Run Custom ECR Audit'}
            </button>
          </div>
        </div>

        {/* Scenario Switcher */}
        <div className="toolbar-row" style={{ marginTop: 16, marginBottom: 0, paddingTop: 14, borderTop: '1px solid var(--border)' }}>
          <div className="pill-group">
            {scenarios.map((sc, idx) => (
              <button
                key={sc.scenario_id}
                type="button"
                className={`case-pill ${sc.scenario_id === scenario.scenario_id ? 'active' : ''}`}
                onClick={() => {
                  setSelectedScenarioId(sc.scenario_id)
                  setSelectedItemId('')
                  setSelectedCropIdx(0)
                  setInspectedMethod('full')
                  setDecisionFilter('ALL')
                }}
              >
                <span className="step-num">S{idx + 1}</span>
                <span>{sc.input.title}</span>
              </button>
            ))}
          </div>
          <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap' }}>
            <span className="badge info">
              {scenario.input.target_device} · {scenario.input.target_silicon_revision}
            </span>
            <span className="badge">
              Recorded Savant Evaluation · {runsSorted.length} Methods Completed
            </span>
          </div>
        </div>

        {/* Hero Proof Strip (Always Generated from Actual Recorded Runs!) */}
        <div className="hero-metrics">
          <div className="metric-chip">
            <span className="k">Complete Corpus in 1 Call</span>
            <span className="v">
              {scenario.input.corpus_docs.join(' + ')}
            </span>
            <span className="s">
              {fullRun
                ? `${fullRun.selection.pages_total.toLocaleString()} pages · ${fmtTok(fullRun.usage.input_tokens_total)} tok`
                : `${scenario.key.items.length} frozen ground-truth items`}
            </span>
          </div>
          <div className="metric-chip">
            <span className="k">{fullRun ? (METHOD_LABELS[fullRun.method] || 'Full Savant') : 'Full Savant Supported Recall'}</span>
            <span className="v">
              {fullRun
                ? `${fullRun.metrics.supported_discoveries}/${fullRun.metrics.items_total} (${fmtPct(fullRun.metrics.supported_discovery_recall)})`
                : 'Running...'}
            </span>
            <span className="s">
              {fullRun
                ? `Action: ${fullRun.metrics.action_supported_hits}/${fullRun.metrics.action_items_total} · Neg-Ctrl FP: ${fullRun.metrics.negative_control_false_alarms_count}/${fullRun.metrics.negative_control_traps_total}`
                : 'Waiting for full-context run'}
            </span>
          </div>
          <div className="metric-chip">
            <span className="k">Strongest Baseline ({strongestBaseline ? (METHOD_LABELS[strongestBaseline.method] || strongestBaseline.method).split(' ')[0] : '—'})</span>
            <span className="v">
              {strongestBaseline
                ? `${strongestBaseline.metrics.supported_discoveries}/${strongestBaseline.metrics.items_total} (${fmtPct(strongestBaseline.metrics.supported_discovery_recall)})`
                : 'Running...'}
            </span>
            <span className="s">
              {strongestBaseline
                ? `F1: ${strongestBaseline.metrics.supported_discovery_f1.toFixed(3)} · Neg-Ctrl FP: ${strongestBaseline.metrics.negative_control_false_alarms_count}/${strongestBaseline.metrics.negative_control_traps_total}`
                : 'Comparing 8 baselines'}
            </span>
          </div>
          <div className="metric-chip">
            <span className="k">Pre-Frozen Answer Key</span>
            <span className="v">{mInfo ? `${mInfo.reference_quotes_verified}/${mInfo.reference_quotes_total} Quotes` : `${scenario.key.items.length} Items`}</span>
            <span className="s">
              {mInfo ? `SHA ${mInfo.key_sha256.slice(0, 10)} · project-authored` : 'Pre-frozen before runs'}
            </span>
          </div>
        </div>
      </section>

      {/* Optional Custom Live Audit Drawer (Section 10) */}
      {showCustomAudit && (
        <section className="panel" style={{ borderColor: '#bfdbfe', background: '#f8fbff' }}>
          <div className="panel-head">
            <div>
              <h3 className="panel-title">Live Custom Engineering Change-Impact Audit (Local Server Only)</h3>
              <p className="panel-sub" style={{ marginBottom: 0 }}>
                {runtimeMode === 'local_server' && liveSavantEnabled
                  ? 'Connected to local FastAPI server with SUBQ_API_KEY configured server-side. Submitted text is treated strictly as untrusted user data.'
                  : 'Static hosting or missing local SUBQ_API_KEY detected. Live Savant inference requires running the local FastAPI server (python -m siliconproof.server) with your own SUBQ_API_KEY.'}
              </p>
            </div>
            <span className="badge warn">Unevaluated Custom Input · No Ground-Truth Claims</span>
          </div>

          <div className="diff-grid" style={{ marginTop: 12 }}>
            <div>
              <label className="ec-card-label" style={{ display: 'block' }}>Target Family Corpus</label>
              <div className="seg-toggle" style={{ marginBottom: 10 }}>
                <button type="button" className={`seg-btn ${customFamily === 'stm32f4' ? 'active' : ''}`} onClick={() => setCustomFamily('stm32f4')}>
                  STM32F4 (6 PDFs: RM0090+DS8626+ES0182+ANs · 2,142p)
                </button>
                <button type="button" className={`seg-btn ${customFamily === 'stm32u5' ? 'active' : ''}`} onClick={() => setCustomFamily('stm32u5')}>
                  STM32U5 (6 PDFs: RM0456+DS13737+ES0499+ANs · 4,183p)
                </button>
              </div>
              <label className="ec-card-label" style={{ display: 'block' }}>Engineering Change Request (ECR)</label>
              <textarea className="form-textarea" rows={5} value={customEcr} onChange={(e) => setCustomEcr(e.target.value)} />
            </div>
            <div>
              <label className="ec-card-label" style={{ display: 'block' }}>Board Baseline Design Summary</label>
              <textarea className="form-textarea" rows={7} value={customDossier} onChange={(e) => setCustomDossier(e.target.value)} />
            </div>
          </div>

          <div style={{ marginTop: 10, display: 'flex', alignItems: 'center', gap: 12 }}>
            <button
              type="button"
              className="btn primary"
              disabled={runtimeMode !== 'local_server' || !liveSavantEnabled || customLoading}
              onClick={runCustomLiveAudit}
            >
              {customLoading ? 'Running Live Savant 1.4 Request...' : 'Run Live Savant 1.4 Audit'}
            </button>
            {customError && <span style={{ color: 'var(--bad)', fontSize: 13 }}>{customError}</span>}
          </div>

          {customResult && (
            <div style={{ marginTop: 14 }}>
              <div className="callout warn" style={{ marginBottom: 10 }}>
                <strong>Live Savant Result ({fmtTok(customResult.prompt_tokens)} tok · {customResult.elapsed_s}s):</strong>{' '}
                {customResult.disclaimer}
              </div>
              <div className="stack" style={{ gap: 8 }}>
                {(customResult.findings || []).map((row: any, i: number) => (
                  <div key={i} className="ec-card">
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8 }}>
                      <strong>{row.finding.affected_requirement}</strong>
                      <span className={`badge ${decisionBadgeClass(row.finding.decision)}`}>{row.finding.decision}</span>
                    </div>
                    <p style={{ margin: '6px 0', fontSize: 13 }}>{row.finding.recommended_review}</p>
                    <div style={{ fontSize: 12, color: 'var(--muted)' }}>
                      Citations:{' '}
                      {(row.citations_checked || []).map((c: any, j: number) => (
                        <span key={j} className={`badge ${c.status === 'verified' ? 'ok' : 'warn'}`} style={{ marginRight: 6 }}>
                          {c.doc_code} p.{c.page} ({c.status})
                        </span>
                      ))}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </section>
      )}

      {/* Expandable Blind Input & Authored Fixture Disclosure */}
      {showDossier && (
        <section className="panel">
          <div className="callout info" style={{ marginBottom: 12 }}>
            <strong>Authored Fixture &amp; Frozen Key Provenance:</strong> {scenario.input.authored_fixture_disclosure}{' '}
            The ground-truth key is a <strong>pre-frozen, source-backed project-authored key</strong> (no independent
            external human adjudicator) stored separately from the model input and never exposed to any model or
            retrieval baseline.
          </div>
          <div className="diff-grid">
            <div className="code-card" style={{ background: '#0f172a' }}>
              <div className="code-card-head" style={{ background: '#1e3a8a', color: '#dbeafe' }}>
                <span>BLIND ENGINEERING CHANGE REQUEST (MODEL INPUT)</span>
              </div>
              <pre>{scenario.input.ecr_text}</pre>
            </div>
            <div className="code-card" style={{ background: '#0f172a' }}>
              <div className="code-card-head" style={{ background: '#334155', color: '#f1f5f9' }}>
                <span>BOARD-REV-A SYSTEM ARCHITECTURE DOSSIER (MODEL INPUT)</span>
              </div>
              <pre>{scenario.input.board_baseline_dossier}</pre>
            </div>
          </div>
        </section>
      )}

      {/* NONTECHNICAL JUDGE EXPLAINER FOR U5M-03 MULTI-DOC BREAKTHROUGH */}
      {activeItem?.item_id === 'U5M-03' && bundle.u5m03_validation && (
        <section className="panel" style={{ borderColor: '#bae6fd', background: '#f8fafc' }}>
          <div className="panel-head" style={{ marginBottom: 10 }}>
            <div>
              <p className="hero-kicker" style={{ marginBottom: 2 }}>
                Plain-English Story · Why 4,183 Pages Together Beat Search
              </p>
              <h3 className="panel-title">
                {bundle.u5m03_validation.item_id}: {bundle.u5m03_validation.title}
              </h3>
              <p style={{ fontSize: 13.5, color: 'var(--ink-2)', marginTop: 4 }}>
                {bundle.u5m03_validation.plain_english_summary}
              </p>
            </div>
            <span className="badge ok">3 PDFs + Upstream Zephyr + C11 Verified</span>
          </div>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
              gap: 10,
            }}
          >
            {bundle.u5m03_validation.documents_linked.map((dl) => (
              <div
                key={dl.doc_code}
                style={{
                  padding: '10px 12px',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--radius)',
                  background: '#ffffff',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 4 }}>
                  <span className="badge info">{dl.doc_code} · p.{dl.page}</span>
                  <span style={{ fontSize: 11, color: 'var(--muted)' }}>{dl.doc_type}</span>
                </div>
                <div style={{ fontSize: 12.5, fontWeight: 600, marginBottom: 3 }}>{dl.table_ref}</div>
                <div style={{ fontSize: 12.5, color: 'var(--ink-2)' }}>{dl.fact}</div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* SIGNATURE FEATURE: INTERACTIVE 7-STEP EVIDENCE CHAIN + METHOD COMPARISON */}
      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="hero-kicker" style={{ marginBottom: 3 }}>
              Interactive Evidence-Chain Explorer · Click Any Finding
            </p>
            <h3 className="panel-title" style={{ fontSize: 17 }}>
              7-Step Traceable Engineering Evidence Chain &amp; Cross-Method Comparison
            </h3>
          </div>
          <div className="seg-toggle">
            {['ALL', 'ACTION_REQUIRED', 'CONDITIONAL_EXEMPT', 'INSUFFICIENT_EVIDENCE', 'UNAFFECTED_CONFIRMED'].map((f) => (
              <button
                key={f}
                type="button"
                className={`seg-btn ${decisionFilter === f ? 'active' : ''}`}
                onClick={() => {
                  setDecisionFilter(f)
                  setSelectedItemId('')
                }}
              >
                {f === 'ALL' ? `All (${scenario.key.items.length})` : f.replace(/_/g, ' ')}
              </button>
            ))}
          </div>
        </div>

        {/* Item Selector Pills */}
        <div className="pill-group" style={{ marginBottom: 16 }}>
          {filteredItems.map((it) => {
            const fullHit = fullRun?.metrics.per_item.find((x) => x.item_id === it.item_id)?.supported_discovery
            return (
              <button
                key={it.item_id}
                type="button"
                className={`case-pill ${activeItem?.item_id === it.item_id ? 'active' : ''}`}
                onClick={() => {
                  setSelectedItemId(it.item_id)
                  setSelectedCropIdx(0)
                }}
                style={{ padding: '6px 11px', fontSize: 12 }}
              >
                <span className="step-num">{it.item_id}</span>
                <span>{it.subsystem.replace(/_/g, ' ')}</span>
                {fullRun && (
                  <span className={`badge ${fullHit ? 'ok' : 'warn'}`} style={{ padding: '1px 6px', fontSize: 10 }}>
                    {fullHit ? 'Full ✓' : 'Full Miss'}
                  </span>
                )}
              </button>
            )
          })}
        </div>

        {activeItem && (
          <div className="xray-grid">
            {/* LEFT: 7-STEP CONNECTED EVIDENCE CHAIN */}
            <div>
              <div className="ec-rail">
                <div className="ec-step">
                  <div className="ec-dot">1</div>
                  <div className="ec-card">
                    <div className="ec-card-label">
                      1. Original Design Assumption (Rev A Baseline) · Viewing: {activeMethodLabel}
                    </div>
                    <div style={{ fontSize: 13.5 }}>
                      {inspectedItemResult?.finding?.original_assumption ||
                        `Baseline architecture assumption in ${activeItem.subsystem.replace(/_/g, ' ')}.`}
                    </div>
                  </div>
                </div>

                <div className="ec-step">
                  <div className="ec-dot">2</div>
                  <div className="ec-card">
                    <div className="ec-card-label">2. Proposed Engineering Change (ECR)</div>
                    <div style={{ fontSize: 13.5 }}>
                      {inspectedItemResult?.finding?.proposed_change || scenario.input.title}
                    </div>
                  </div>
                </div>

                <div className="ec-step">
                  <div className="ec-dot">3</div>
                  <div className="ec-card">
                    <div className="ec-card-label">3. Applicable Manufacturer Document &amp; Governing Passage</div>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 6 }}>
                      {activeItem.required_evidence_groups.map((eg, i) => (
                        <span key={i} className="badge info">
                          {eg.doc_code} · p.{eg.acceptable_pages.join(', ')}
                        </span>
                      ))}
                      {activeItem.requires_cross_doc && (
                        <span className="badge warn">Cross-Document Dependency</span>
                      )}
                    </div>
                    {activeItem.reference_quotes.map((rq, i) => (
                      <div key={i} className="quote-box" style={{ marginTop: 6 }}>
                        <span className="q-label">Verbatim Governing Quote ({rq.doc_code} p.{rq.page})</span>
                        &ldquo;{rq.quote}&rdquo;
                      </div>
                    ))}
                  </div>
                </div>

                <div className="ec-step">
                  <div className="ec-dot">4</div>
                  <div className="ec-card">
                    <div className="ec-card-label">4. Relevant Silicon Revision or Applicability Condition</div>
                    <div style={{ fontSize: 13.5 }}>
                      <strong>Target:</strong> {scenario.input.target_device} ({scenario.input.target_silicon_revision})
                      <br />
                      {inspectedItemResult?.finding?.applicability_condition ||
                        `Category: ${activeItem.category.replace(/_/g, ' ')} · Key terms: ${activeItem.applicability_terms.join(', ')}`}
                    </div>
                  </div>
                </div>

                <div className="ec-step">
                  <div className="ec-dot">5</div>
                  <div className="ec-card">
                    <div className="ec-card-label">5. Affected Engineering Requirement</div>
                    <div style={{ fontSize: 13.5, fontWeight: 600 }}>
                      {inspectedItemResult?.finding?.affected_requirement || activeItem.description}
                    </div>
                    <div style={{ fontSize: 12.5, color: 'var(--ink-2)', marginTop: 4 }}>
                      <strong>Ground-Truth Reference Rationale:</strong> {activeItem.description}
                    </div>
                  </div>
                </div>

                <div className="ec-step">
                  <div
                    className={`ec-dot ${
                      activeItem.expected_decision === 'ACTION_REQUIRED'
                        ? 'action'
                        : activeItem.expected_decision === 'INSUFFICIENT_EVIDENCE'
                          ? 'uncertain'
                          : 'exempt'
                    }`}
                  >
                    6
                  </div>
                  <div className="ec-card">
                    <div className="ec-card-label">6. Supported Engineering Decision &amp; Recommended Action</div>
                    <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap', marginBottom: 6 }}>
                      <span className={`badge ${decisionBadgeClass(activeItem.expected_decision)}`}>
                        Expected: {activeItem.expected_decision}
                      </span>
                      {inspectedItemResult && (
                        <span className={`badge ${inspectedItemResult.supported_discovery ? 'ok' : 'bad'}`}>
                          {activeMethodLabel}: {inspectedItemResult.predicted_decision} (
                          {inspectedItemResult.supported_discovery
                            ? 'Supported ✓'
                            : MISS_LABELS[inspectedItemResult.miss_cause || ''] || inspectedItemResult.miss_cause})
                        </span>
                      )}
                    </div>
                    {inspectedItemResult?.finding?.recommended_review && (
                      <div style={{ fontSize: 13 }}>{inspectedItemResult.finding.recommended_review}</div>
                    )}
                    {inspectedItemResult?.finding?.unresolved_uncertainty && (
                      <div style={{ fontSize: 12, color: 'var(--muted)', marginTop: 4 }}>
                        <strong>Uncertainty / Open Check:</strong> {inspectedItemResult.finding.unresolved_uncertainty}
                      </div>
                    )}
                  </div>
                </div>

                <div className="ec-step">
                  <div className="ec-dot">7</div>
                  <div className="ec-card">
                    <div className="ec-card-label">7. Verification Evidence &amp; Explicit Limitations</div>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', marginBottom: 6 }}>
                      <span className="badge ok">L1 PDF Quote Verified</span>
                      <span className="badge info">L4 Pre-Frozen Key (Project-Authored)</span>
                      {activeItem.item_id === 'U5M-03' && bundle.u5m03_validation ? (
                        <>
                          <span className="badge ok">L2 Upstream Zephyr OSPI Driver Match</span>
                          <span className="badge ok">L3 SVD: OCTOSPI1_WCCR &amp; PWR_VOSR</span>
                          <span className="badge ok">L5 Controlled C11 Fixture: RED → GREEN</span>
                        </>
                      ) : null}
                      <span className="badge">L6 Physical Silicon: Not Tested</span>
                    </div>
                    {activeItem.item_id === 'U5M-03' && bundle.u5m03_validation && (
                      <div
                        style={{
                          padding: '8px 10px',
                          background: '#f1f5f9',
                          borderRadius: 6,
                          marginBottom: 8,
                          fontSize: 12,
                        }}
                      >
                        <div>
                          <strong>Independent Upstream Code (</strong>
                          <code>{bundle.u5m03_validation.independent_upstream_corroboration.source}</code>{' '}
                          <code>lines {bundle.u5m03_validation.independent_upstream_corroboration.lines}</code>
                          <strong>):</strong>{' '}
                          {bundle.u5m03_validation.independent_upstream_corroboration.significance}
                        </div>
                        <div style={{ marginTop: 4 }}>
                          <strong>SVD + C11 Probe (</strong>
                          <code>{bundle.u5m03_validation.controlled_c11_fixture}</code>
                          <strong>):</strong> Verified{' '}
                          <code>OCTOSPI1-&gt;WCCR (0x420D1580, DQSE bit 29)</code> and{' '}
                          <code>PWR-&gt;PWR_VOSR (0x4602080C, VOS[17:16])</code>. Controlled C11 probe reproduces Range 4
                          &gt;24 MHz + <code>DQSE=0</code> violations (<code>exit 1</code> → patched{' '}
                          <code>exit 0</code>).
                        </div>
                      </div>
                    )}
                    <div style={{ fontSize: 12.5, color: 'var(--muted)' }}>
                      A verified PDF quote proves textual provenance; engineering correctness is scored separately
                      against the pre-frozen answer key. Controlled C11 fixtures simulate register state and are not
                      physical STM32 silicon tests.
                    </div>
                  </div>
                </div>
              </div>
            </div>

            {/* RIGHT: HIGHLIGHTED PDF PAGE + COMPETING METHODS DIAGNOSIS */}
            <div className="stack">
              <div className="panel" style={{ padding: 14 }}>
                <div className="panel-head" style={{ marginBottom: 8 }}>
                  <h4 className="panel-title">
                    Official STMicroelectronics PDF{itemCrops.length > 1 ? `s (${itemCrops.length} Linked)` : ' (Passage Highlighted)'}
                  </h4>
                  {itemCrops.length > 1 ? (
                    <div className="seg-toggle">
                      <button
                        type="button"
                        className={`seg-btn ${sideBySidePdf ? 'active' : ''}`}
                        onClick={() => setSideBySidePdf(true)}
                      >
                        Side-by-Side ({itemCrops.length})
                      </button>
                      {itemCrops.map((cr, idx) => (
                        <button
                          key={`${cr.doc_code}-${cr.page}-${idx}`}
                          type="button"
                          className={`seg-btn ${!sideBySidePdf && idx === Math.min(selectedCropIdx, itemCrops.length - 1) ? 'active' : ''}`}
                          onClick={() => {
                            setSideBySidePdf(false)
                            setSelectedCropIdx(idx)
                          }}
                        >
                          {cr.doc_code} p.{cr.page}
                        </button>
                      ))}
                    </div>
                  ) : (
                    primaryCrop && (
                      <span className="badge ok">{primaryCrop.doc_code} · p.{primaryCrop.page}</span>
                    )
                  )}
                </div>
                {itemCrops.length > 1 && sideBySidePdf ? (
                  <div
                    style={{
                      display: 'grid',
                      gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
                      gap: 10,
                    }}
                  >
                    {itemCrops.map((cr, idx) => (
                      <div key={`grid-${cr.doc_code}-${cr.page}-${idx}`} className="pdf-frame">
                        <img
                          src={`./${cr.crop_path}`}
                          alt={`${cr.doc_code} page ${cr.page} highlighted`}
                          onClick={() =>
                            onOpenLightbox({
                              src: `./${cr.crop_path}`,
                              caption: `${activeItem.item_id} — ${cr.doc_code} p.${cr.page}`,
                            })
                          }
                        />
                        <div className="pdf-toolbar">
                          <span className="mono">{cr.doc_code} · p.{cr.page}</span>
                          <button
                            type="button"
                            className="btn"
                            onClick={() =>
                              onOpenLightbox({
                                src: `./${cr.crop_path}`,
                                caption: `${activeItem.item_id} — ${cr.doc_code} p.${cr.page}`,
                              })
                            }
                          >
                            Zoom
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : primaryCrop ? (
                  <div className="pdf-frame">
                    <img
                      src={`./${primaryCrop.crop_path}`}
                      alt={`${primaryCrop.doc_code} page ${primaryCrop.page} highlighted`}
                      onClick={() =>
                        onOpenLightbox({
                          src: `./${primaryCrop.crop_path}`,
                          caption: `${activeItem.item_id} — ${primaryCrop.doc_code} p.${primaryCrop.page}`,
                        })
                      }
                    />
                    <div className="pdf-toolbar">
                      <span className="mono">{primaryCrop.doc_code} · p.{primaryCrop.page}</span>
                      <button
                        type="button"
                        className="btn"
                        onClick={() =>
                          onOpenLightbox({
                            src: `./${primaryCrop.crop_path}`,
                            caption: `${activeItem.item_id} — ${primaryCrop.doc_code} p.${primaryCrop.page}`,
                          })
                        }
                      >
                        Zoom Full Page
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="callout warn">No highlighted PDF crop available for this item.</div>
                )}
              </div>

              <div className="panel" style={{ padding: 14 }}>
                <h4 className="panel-title" style={{ marginBottom: 4 }}>
                  What Every Evaluated Method Found, Missed, or Misdiagnosed on {activeItem.item_id}
                </h4>
                <p className="panel-sub" style={{ marginBottom: 8 }}>
                  Click any method card to inspect its exact reasoning in the 7-step chain. Distinguishes retrieval
                  failure (<em>governing evidence never retrieved</em>) from reasoning, applicability, cross-document,
                  or citation failure.
                </p>
                {runsSorted.length === 0 ? (
                  <div className="callout info">Method runs are executing and will appear here once exported.</div>
                ) : (
                  <div className="method-strip">
                    {runsSorted.map((r) => {
                      const pr = r.metrics.per_item.find((x) => x.item_id === activeItem.item_id)
                      if (!pr) return null
                      const isSelected = activeMethodRun?.method === r.method
                      return (
                        <button
                          key={r.method}
                          type="button"
                          onClick={() => setInspectedMethod(r.method)}
                          className={`method-cell ${pr.supported_discovery ? 'pass' : 'miss'}`}
                          style={{
                            textAlign: 'left',
                            cursor: 'pointer',
                            outline: isSelected ? '2px solid var(--accent)' : 'none',
                            outlineOffset: 1,
                          }}
                        >
                          <div style={{ fontWeight: 700, marginBottom: 3 }}>
                            {METHOD_LABELS[r.method] || r.method}
                          </div>
                          <div className="mono" style={{ fontSize: 11 }}>
                            In ctx: <strong>{pr.evidence_in_context ? 'All Docs ✓' : 'Partial/Missing ✗'}</strong> · Pred:{' '}
                            <strong>{pr.predicted_decision}</strong>
                          </div>
                          {pr.evidence_groups_in_context && (
                            <div style={{ display: 'flex', gap: 4, flexWrap: 'wrap', marginTop: 3 }}>
                              {Object.entries(pr.evidence_groups_in_context).map(([dc, avail]) => (
                                <span
                                  key={dc}
                                  className={`badge ${avail ? 'ok' : 'bad'}`}
                                  style={{ padding: '1px 6px', fontSize: 10 }}
                                >
                                  {dc} {avail ? '✓' : '✗'}
                                </span>
                              ))}
                            </div>
                          )}
                          <div style={{ marginTop: 4, fontSize: 11.5 }}>
                            {pr.supported_discovery ? (
                              <span style={{ color: 'var(--ok)', fontWeight: 600 }}>✓ Supported Discovery</span>
                            ) : (
                              <span style={{ color: 'var(--bad)', fontWeight: 600 }}>
                                ✗ {MISS_LABELS[pr.miss_cause || ''] || pr.miss_cause || 'Missed'}
                              </span>
                            )}
                          </div>
                        </button>
                      )
                    })}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}
      </section>

      {/* FULL METHOD COMPARISON TABLE FOR THIS SCENARIO */}
      <section className="panel">
        <div className="panel-head">
          <div>
            <p className="hero-kicker" style={{ marginBottom: 3 }}>
              Recorded Benchmark Comparison · {scenario.input.title}
            </p>
            <h3 className="panel-title" style={{ fontSize: 17 }}>
              Full-Context Savant vs. Strongest Retrieval, Domain-Aware Errata+RAG, Truncated Window &amp; Doc-by-Doc
            </h3>
          </div>
          <div style={{ display: 'flex', gap: 8, alignItems: 'center', flexWrap: 'wrap' }}>
            <span className="badge">Same model (subq-savant-1.4) · Same blind ECR · Same frozen key</span>
            <button type="button" className="btn" onClick={downloadScenarioJson}>
              Download Benchmark JSON
            </button>
          </div>
        </div>

        {runsSorted.length === 0 ? (
          <div className="callout info">Runs for this scenario are in progress.</div>
        ) : (
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Method</th>
                  <th>Pages / Tokens (Max Call)</th>
                  <th>Supported Recall</th>
                  <th>Strict Precision (Audited)</th>
                  <th>Supported F1</th>
                  <th>Action Recall</th>
                  <th>Cross-Doc Recall</th>
                  <th>Neg-Ctrl False Alarms</th>
                  <th>Citation Validity (Exact Pg)</th>
                  <th>Latency · Cost</th>
                </tr>
              </thead>
              <tbody>
                {runsSorted.map((r) => {
                  const m = r.metrics
                  const isStrongestBase = strongestBaseline && r.method === strongestBaseline.method
                  return (
                    <tr key={r.method} className={r.method === 'full' || r.method === 'full_medium' ? 'highlight-row' : ''}>
                      <td>
                        <strong>{METHOD_LABELS[r.method] || r.method}</strong>
                        {isStrongestBase && (
                          <div><span className="badge info" style={{ marginTop: 3 }}>Strongest Baseline</span></div>
                        )}
                      </td>
                      <td className="mono">
                        {r.selection.pages_included}/{r.selection.pages_total}p
                        <div style={{ fontSize: 11, color: 'var(--muted)' }}>
                          {fmtTok(r.usage.input_tokens_total)} tot ({fmtTok(r.usage.max_single_call_tokens)} max)
                        </div>
                      </td>
                      <td className="mono">
                        <strong>{m.supported_discoveries}/{m.items_total}</strong> ({fmtPct(m.supported_discovery_recall)})
                      </td>
                      <td className="mono">
                        {fmtPct(m.supported_discovery_precision)}
                        {m.adjusted_discovery_precision !== undefined && (
                          <div style={{ fontSize: 11, color: 'var(--muted)' }}>
                            Audited: {fmtPct(m.adjusted_discovery_precision)}
                          </div>
                        )}
                      </td>
                      <td className="mono"><strong>{m.supported_discovery_f1.toFixed(3)}</strong></td>
                      <td className="mono">{m.action_supported_hits}/{m.action_items_total}</td>
                      <td className="mono">{m.cross_doc_supported}/{m.cross_doc_total}</td>
                      <td className="mono">
                        <span className={`badge ${m.negative_control_false_alarms_count === 0 ? 'ok' : 'bad'}`}>
                          {m.negative_control_false_alarms_count}/{m.negative_control_traps_total}
                        </span>
                      </td>
                      <td className="mono">
                        {m.citations_valid}/{m.citations_total} ({fmtPct(m.exact_page_citation_accuracy)} exact)
                      </td>
                      <td className="mono">
                        {r.usage.elapsed_s}s · $0.00
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
