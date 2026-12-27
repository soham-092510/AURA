export type VerificationStatus =
  | "SUPPORTED"
  | "CONTRADICTED"
  | "INSUFFICIENT_EVIDENCE"
  | "CONTEXT_CONFLICT"
  | "UNVERIFIABLE"
  | "NOT_APPLICABLE";

export type ClaimType =
  | "FACTUAL"
  | "NUMERICAL"
  | "HISTORICAL"
  | "TEMPORAL"
  | "MATHEMATICAL"
  | "LOGICAL"
  | "CAUSAL"
  | "CONTEXT_DEPENDENT"
  | "DOCUMENT_DERIVED"
  | "PROGRAMMING"
  | "API_RELATED"
  | "OPINION"
  | "PREDICTION"
  | "UNVERIFIABLE";

export interface EvidenceItem {
  evidence_id: string;
  source_id: string;
  source_type: string;
  source_name: string;
  passage: string;
  location: string;
  relevance_score: number;
  reliability_note: string;
  retrieved_at: string;
}

export interface AtomicClaim {
  claim_id: string;
  text: string;
  claim_type: ClaimType;
  source_span?: string | null;
  extraction_method: string;
}

export interface ClaimVerification {
  claim: AtomicClaim;
  status: VerificationStatus;
  confidence: number;
  method: string;
  rationale: string;
  evidence: EvidenceItem[];
  suggested_correction?: string | null;
}

export interface VerificationReport {
  report_id: string;
  created_at: string;
  question?: string | null;
  original_answer: string;
  revised_answer: string;
  revision_notes: string[];
  claims: ClaimVerification[];
  counts: Record<VerificationStatus, number>;
  overall_status: string;
  extraction_method: string;
  model_used?: string | null;
  provider?: string | null;
  is_local: boolean;
  sources_consulted: string[];
  latency_ms: number;
  warnings: string[];
  limitations: string[];
}

export interface ReportSummary {
  report_id: string;
  created_at: string;
  question?: string | null;
  answer_preview: string;
  total_claims: number;
  supported_count: number;
  contradicted_count: number;
  context_conflict_count: number;
  insufficient_evidence_count: number;
  unverifiable_count: number;
  not_applicable_count: number;
  overall_status: string;
  model_used?: string | null;
  latency_ms: number;
}

export interface DocumentRecord {
  doc_id: string;
  filename: string;
  content_type: string;
  size_bytes: number;
  page_count: number;
  chunk_count: number;
  sha256: string;
  uploaded_at: string;
}

export interface ChatMessage {
  role: "user" | "assistant" | "system";
  content: string;
}

export interface ChatResponse {
  reply: string;
  model_used: string;
  provider: string;
  is_local: boolean;
  latency_ms: number;
  routing_reason: string;
  warning?: string | null;
}

export interface ModelInfo {
  name: string;
  provider: string;
  is_local: boolean;
  available: boolean;
  size_bytes?: number | null;
  modified_at?: string | null;
  notes?: string | null;
}

export interface ModelsResponse {
  default_local_model: string;
  ollama_reachable: boolean;
  cloud_configured: boolean;
  cloud_allowed: boolean;
  models: ModelInfo[];
}

export interface HealthResponse {
  status: string;
  version: string;
  environment: string;
  ollama_reachable: boolean;
  ollama_models_count: number;
  default_local_model: string;
  cloud_configured: boolean;
  cloud_allowed: boolean;
  database_ok: boolean;
  documents_count: number;
  reports_count: number;
  capabilities: Record<string, boolean>;
}

export interface PrivacySettings {
  local_only: boolean;
  allow_cloud_models: boolean;
  cloud_configured: boolean;
  require_cloud_consent: boolean;
  default_local_model: string;
  cloud_model?: string | null;
  ollama_base_url: string;
  note: string;
}

export interface AuditEntry {
  audit_id: string;
  timestamp: string;
  permission_level: string;
  action: string;
  purpose: string;
  affected_system: string;
  decision: string;
  outcome: string;
  details: Record<string, unknown>;
}

export interface DomainDefinition {
  domain_id: string;
  name: string;
  engine: string;
  priority: string;
  capability_level: number;
  status_label: string;
  summary: string;
  example_problems: string[];
  keywords: string[];
}

export interface TaxonomyResponse {
  domains_count: number;
  domains: DomainDefinition[];
  root_causes: { category: string; description: string }[];
}

export interface ProblemClassificationResult {
  complaint: string;
  primary_domain: DomainDefinition;
  secondary_domains: DomainDefinition[];
  recommended_workflow?: string | null;
  matched_keywords: string[];
  is_supported_now: boolean;
}

export interface ConsequenceAssessment {
  action_id: string;
  action_type: string;
  title: string;
  risk_level: "LOW_RISK" | "MODERATE_RISK" | "HIGH_RISK" | "UNKNOWN";
  permission_level: string;
  affected_components: string[];
  dependencies_checked: string[];
  possible_side_effects: string[];
  reversible: boolean;
  rollback_strategy: string;
  dry_run_supported: boolean;
  user_explanation: string;
  outcome_summary: string;
  disclaimer: string;
}

export interface ActionPlanItem {
  action_id: string;
  action_type: string;
  title: string;
  description: string;
  approval_status: string;
  approved_at?: string | null;
  executed_at?: string | null;
  execution_result?: Record<string, unknown> | null;
  consequence: ConsequenceAssessment;
}

export interface RootCauseHypothesis {
  hypothesis_id: string;
  title: string;
  category: string;
  confidence: number;
  status: string;
  supporting_evidence: string[];
  next_check: string;
}

export interface TimelineEvent {
  timestamp: string;
  stage: string;
  summary: string;
  details: Record<string, unknown>;
}

export interface DiagnosticSession {
  session_id: string;
  created_at: string;
  updated_at: string;
  domain: string;
  workflow_type: string;
  complaint: string;
  status: string;
  evidence: Record<string, unknown>;
  hypotheses: RootCauseHypothesis[];
  action_plans: ActionPlanItem[];
  timeline: TimelineEvent[];
  verification_notes: string[];
  latency_ms: number;
  honesty_note: string;
}

export interface InjectionScanResult {
  risk_level: "LOW" | "MODERATE" | "HIGH";
  flagged: boolean;
  findings: {
    rule_id: string;
    severity: string;
    category: string;
    matched_excerpt: string;
  }[];
  disclaimer: string;
}

export interface BenchmarkResult {
  dataset_name: string;
  dataset_progress: string;
  total_cases: number;
  exact_matches: number;
  exact_match_accuracy: number;
  conflict_detection: {
    tp: number;
    fp: number;
    tn: number;
    fn: number;
    precision: number;
    recall: number;
    f1: number;
    false_positive_rate: number;
    false_negative_rate: number;
  };
  expected_distribution: Record<string, number>;
  per_category: Record<string, { total: number; correct: number }>;
  latency_ms: number;
  failures: {
    id: string;
    category: string;
    expected: string;
    predicted: string;
    method: string;
  }[];
  disclaimer: string;
}
