export interface SvdField {
  name: string
  lsb: number
  msb: number
  width: number
  mask_hex: string
  access: string
  description: string
}

export interface RegisterSchema {
  name: string
  offset_hex: string
  size: number
  reset_value_hex: string
  access: string
  fields: SvdField[]
}

export interface SvdCheck {
  found: boolean
  reason?: string
  peripheral?: string
  base_address_hex?: string
  register?: string
  absolute_address_hex?: string
  offset_hex?: string
  reset_value_hex?: string
  access?: string
  bitfield_found?: boolean
  bitfield?: SvdField
  register_schema?: RegisterSchema
}

export interface EvidenceLevels {
  pdf_quote_verified: boolean
  pdf_quote_status: string
  firmware_ref_verified: boolean
  register_schema_verified: boolean
  citations_verified: boolean
  historical_ref_matched: boolean | null
  simulated_behavior_reproduced: boolean
  physical_hardware_confirmed: boolean
  physical_hardware_note?: string
}

export interface Finding {
  id: string
  severity: 'critical' | 'high' | 'medium' | string
  title: string
  doc_code: string
  doc_section: string
  doc_page: number
  doc_quote: string
  fw_file: string
  fw_line: number
  fw_quote: string
  peripheral: string
  register: string
  bitfield: string
  cross_file_deps: string[]
  root_cause: string
  fix_patch: string
  confidence: string
}

export interface VerificationResult {
  pdf_check: {
    status: string
    cited_page?: number
    matched_page?: number
    resolved_doc_code?: string
    exact_on_cited?: boolean
  }
  fw_check: {
    status: string
    verified: boolean
    matched_path?: string
    claimed_line?: number
    matched_line?: number
  }
  svd_check: SvdCheck
  snap_check?: {
    noul?: number
    elapsed_s?: number
    error?: string
  } | null
  fully_grounded: boolean
  partially_grounded: boolean
}

export interface VerifiedFindingRow {
  finding: Finding
  verification: VerificationResult
  evidence_levels?: EvidenceLevels
  ground_truth?: {
    mechanism_hit: boolean
    strict_hit: boolean
    section_hit: boolean
    file_hit: boolean
    components_total?: number
    components_hit?: number
  }
  matched_cases?: string[]
  crop_path?: string
}

export interface CaseMeta {
  id: string
  family: string
  fix_sha: string
  parent_sha: string
  date: string
  errata_doc: string
  errata_sections: string[]
  rm_doc: string
  peripheral: string
  registers: string[]
  title: string
  changed_paths: string[]
  patch?: string
}

export interface RunSummary {
  total_findings: number
  pdf_verified_quotes: number
  pdf_located_quotes?: number
  fw_verified: number
  svd_verified: number
  mechanism_hit: boolean
  grounded_hit: boolean
  strict_hit: boolean
  components_total: number
  components_hit: number
}

export interface RunRecord {
  case_id: string
  family: string
  arm: string
  order_seed: number
  prompt_tokens: number
  cached_tokens: number
  completion_tokens: number
  elapsed_s: number
  request_sha256?: string
  response_sha256?: string
  summary: RunSummary
  findings: VerifiedFindingRow[]
  control_type?: string
  false_positive_on_fixed_bug?: boolean
}

export interface UnfocusedRun {
  family?: string
  arm: string
  prompt_tokens: number
  cached_tokens: number
  completion_tokens: number
  elapsed_s: number
  total_findings: number
  cases_total: number
  cases_recovered: string[]
  cases_strict: string[]
  recall_count: number
  strict_count: number
  pdf_verified: number
  fw_verified: number
  findings: VerifiedFindingRow[]
}

export interface LiveRun {
  family: string
  manifest: {
    total_manual_pages_included: number
    total_errata_pages: number
    total_fw_files: number
    total_hal_files: number
    estimated_tokens: number
  }
  prompt_tokens: number
  cached_tokens: number
  elapsed_s: number
  findings: VerifiedFindingRow[]
}

export interface MmioBusEvent {
  periph: string
  reg: string
  addr: string
  old: string
  new: string
  op: string
  note: string
  violation: boolean
}

export interface MmioExecTrace {
  compiled: boolean
  exit_code: number
  stdout?: string
  stderr?: string
  violations?: number
  events?: MmioBusEvent[]
  compiler?: string
  provenance?: string
  executed_at_utc?: string
}

export interface MmioProbeResult {
  case_id: string
  title: string
  svd: string
  peripheral: string
  pre_fix: MmioExecTrace
  post_fix: MmioExecTrace
  red_to_green: boolean
  provenance?: string
  recorded_at_utc?: string
  author_written_fixture?: boolean
  production_firmware_executed?: boolean
  physical_silicon_tested?: boolean
}

export interface FeaturedWalkthrough {
  id: string
  badge: string
  headline: string
  plain_summary: string
  family: string
  doc_code: string
  doc_section: string
  doc_page: number
  doc_quote: string
  fw_file: string
  fw_ref: string
  before_snippet: string
  after_snippet: string
  peripheral: string
  register: string
  bitfield: string
  probe_id: string
  what_sim_proves: string
  what_sim_does_not_prove: string
  historical_commit: string
  crop_path?: string | null
  patch?: string
  svd_key: string
}

export interface DocConsistencyItem {
  req_id: string
  category: string
  subsystem: string
  statement: string
  expected_status: string
  is_action_required: boolean
  governing_docs: string[]
  governing_pages: number[]
  reference_quote: string
  rationale: string
  crop_path?: string | null
}

export interface DocConsistencyPerItemResult {
  req_id: string
  category: string
  expected_status: string
  predicted_status: string
  verdict_exact: boolean
  expected_action: boolean
  predicted_action: boolean
  governing_evidence_in_context: boolean
  quote_verified: boolean
  exact_page_verified: boolean
  governing_page_hit: boolean
  strict_joint_hit: boolean
  citations: {
    doc_code: string
    cited_page: number
    matched_page?: number | null
    status: string
    governing_hit: boolean
  }[]
  predicted?: {
    req_id: string
    status: string
    doc_code: string
    doc_page: number
    doc_quote: string
    reasoning: string
  } | null
}

export interface DocConsistencyArm {
  benchmark_id: string
  arm: string
  reasoning_effort: string
  selection: {
    strategy: string
    pages_included: number
    pages_total: number
    num_chunks?: number
    budget_tokens?: number
  }
  prompt_tokens: number
  max_single_call_tokens?: number
  cached_tokens: number
  completion_tokens: number
  elapsed_s: number
  metrics: {
    items_total: number
    evidence_available_in_context: number
    verdict_exact_count: number
    verdict_exact_rate: number
    macro_f1: number
    action_tp: number
    action_fp: number
    action_fn: number
    action_tn: number
    action_precision: number
    action_recall: number
    negative_control_false_alarms: number
    negative_control_total: number
    negative_control_false_alarm_rate: number
    citation_quote_verified_count: number
    citation_exact_page_count: number
    governing_page_hit_count: number
    strict_joint_count: number
    strict_joint_rate: number
    per_item: DocConsistencyPerItemResult[]
  }
}

export interface WebBundle {
  bundle_generated_at_utc?: string
  featured_walkthroughs?: FeaturedWalkthrough[]
  doc_consistency?: {
    spec: {
      benchmark_id: string
      title: string
      target_device: string
      target_silicon_revision: string
      ecn_header: string
      items: DocConsistencyItem[]
    } | null
    arms: DocConsistencyArm[]
  }
  cases: CaseMeta[]
  runs: RunRecord[]
  controls?: RunRecord[]
  unfocused_runs?: UnfocusedRun[]
  live_runs: LiveRun[]
  mmio_probes: MmioProbeResult[]
  svd_schemas: Record<string, SvdCheck>
}
