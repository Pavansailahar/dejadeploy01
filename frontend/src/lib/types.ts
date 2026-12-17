export type MemoryType = "world" | "experience" | "observation" | "mental_model";
export type RiskLevel = "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";

export interface Evidence {
  memory_text: string;
  memory_type: MemoryType;
  source_id: string | null;
  relevance: string;
}

export interface Warning {
  id: string;
  title: string;
  detail: string;
  severity: "low" | "medium" | "high" | "critical";
  evidence: Evidence[];
  suggested_fix: string | null;
  suppressed?: boolean;
  suppression_reason?: string | null;
}

export interface RecalledMemoryItem {
  text: string;
  memory_type: MemoryType;
  source_id: string | null;
  query: string;
  bank_id: string;
  chunk_text?: string | null;
  context?: string | null;
}

export interface RiskReport {
  analysis_id: number | null;
  pr_number: number;
  service: string;
  risk_score: number;
  risk_level: RiskLevel;
  summary: string;
  warnings: Warning[];
  similar_incidents: string[];
  suggested_reviewers: string[];
  deploy_window_advice: string;
  memory_used: boolean;
  memories_consulted: number;
  recalled_memories: RecalledMemoryItem[];
  reflect_summary?: string | null;
  band_room_url?: string | null;
  status: "ok" | "degraded";
  degraded_reason?: string | null;
  score_breakdown?: {
    method: string;
    weights: { llm: number; deterministic: number };
    llm_score: number;
    deterministic_score: number;
    final_score: number;
    memory_enabled: boolean;
    feedback_suppressed: boolean;
    artificial_caps_or_floors: boolean;
    per_service?: { service: string; score_breakdown: Record<string, unknown> | null }[];
  } | null;
}

export interface PullRequest {
  pr_number: number;
  title: string;
  author: string;
  service: string;
  base_branch: string;
  head_branch?: string;
  created_at: string;
  unified_diff: string;
}

export interface PRDetailResponse {
  pr: PullRequest;
  parsed_diff: {
    files_changed: string[];
    config_keys_changed: string[];
  };
  latest_analysis_on: RiskReport | null;
  latest_analysis_off: RiskReport | null;
}

export interface MemoryStatsResponse {
  status: string;
  error?: string;
  banks: string[];
  banks_count: number;
  totals: {
    world: number;
    experience: number;
    observation: number;
    total: number;
  };
  per_bank: Record<string, { world: number; experience: number; observation: number; total: number }>;
}

export interface IncidentItem {
  incident_id: string;
  title: string;
  severity: string;
  service: string;
  started_at: string;
  duration_min: number;
  customer_impact: string;
  root_cause_commit_sha: string;
  root_cause_summary: string;
  config_keys: string[];
  resolution: string;
  resolved_by: string;
  error_logs: string[];
  tags: string[];
  postmortem_md?: string;
}

export interface MentalModelItem {
  id: string;
  name: string;
  source_query: string;
  content: string;
  last_refreshed_at: string;
  is_stale: boolean;
}

export interface ServiceInfo {
  id: string;
  description: string;
  stack: string[];
  key_configs: string[];
  primary_owner: string;
}

export interface HealthResponse {
  status: string;
  org: string;
  hindsight_configured: boolean;
  hindsight_reachable?: boolean;
  llm_configured: boolean;
  llm_provider: string;
  band_enabled: boolean;
}
