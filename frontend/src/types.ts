export type PageKey =
  | "overview"
  | "incidents"
  | "investigation"
  | "approvals"
  | "history"
  | "reports";

export interface MetricPoint {
  timestamp: string;
  cpu_pct: number;
  memory_pct: number;
  latency_ms: number;
  db_connections_pct: number;
  error_rate_pct: number;
  availability_pct: number;
}

export interface IncidentSummary {
  id: number;
  incident_code: string;
  title: string;
  scenario_key: string;
  service_name: string;
  severity: string;
  status: string;
  failure_drill_mode: string | null;
  healthy: boolean;
  current_metrics: Partial<MetricPoint>;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  rca_confidence: number | null;
  root_cause: string | null;
}

export interface AgentStepItem {
  id: number;
  agent_name: string;
  step_order: number;
  status: string;
  summary: string;
  input_snapshot: Record<string, unknown>;
  output_payload: Record<string, unknown>;
  tool_calls: string[];
  retry_count: number;
  duration_ms: number;
  error_message: string | null;
  created_at: string;
}

export interface CompactedLogs {
  raw_line_count: number;
  compacted_line_count: number;
  raw_chars: number;
  compacted_chars: number;
  token_reduction_pct: number;
  info_lines_dropped: number;
  error_count: number;
  warn_count: number;
  top_error_signatures: { signature: string; count: number; severity: string }[];
  top_warning_signatures: { signature: string; count: number; severity: string }[];
  sample_critical_tail: string[];
}

export interface RCAReportData {
  root_cause: string;
  confidence: number;
  confidence_explanation: string;
  evidence: string[];
  conflicting_signals: string[];
  memory_matches: MemoryEntry[];
  model_used: string;
  created_at: string;
}

export interface ApprovalItem {
  id: number;
  incident_id: number;
  incident_code: string;
  incident_title: string;
  severity: string;
  root_cause: string | null;
  confidence: number | null;
  action_name: string;
  action_command: string;
  target_service: string;
  risk_level: string;
  blast_radius: string;
  expected_outcome: string;
  rollback_plan: string;
  status: string;
  operator_name: string | null;
  operator_note: string | null;
  decided_at: string | null;
  created_at: string;
}

export interface VerificationItem {
  id: number;
  remediation_executed: string;
  sandbox_script: string;
  sandbox_exit_code: number;
  sandbox_output: {
    passed?: boolean;
    checks?: { metric: string; value: number; rule: string; ok: boolean }[];
    error?: string;
  };
  passed: boolean;
  pre_metrics: Record<string, number>;
  post_metrics: Record<string, number>;
  summary: string;
  created_at: string;
}

export interface ReportItem {
  id: number;
  incident_code: string;
  title: string;
  service_name: string;
  severity: string;
  status: string;
  executive_summary: string;
  mttr_seconds: number;
  action_summary: string;
  verification_summary: string;
  report_markdown: string;
  created_at: string;
}

export interface IncidentDetail extends IncidentSummary {
  alert_payload: Record<string, unknown>;
  raw_logs: string[];
  compacted_logs: CompactedLogs;
  metrics_series: MetricPoint[];
  simulated_state: {
    healthy: boolean;
    remediation_applied: string | null;
    current_metrics: Record<string, number>;
    failure_drill_mode: string | null;
  };
  agent_steps: AgentStepItem[];
  rca_report: RCAReportData | null;
  approvals: ApprovalItem[];
  verifications: VerificationItem[];
  report: ReportItem | null;
}

export interface MemoryEntry {
  id?: number;
  incident_code: string;
  service_name: string;
  incident_type: string;
  severity?: string;
  error_signature?: string;
  root_cause: string;
  recommended_action: string;
  human_decision: string;
  verification_passed: boolean | null;
  lesson_summary: string;
  created_at?: string;
}

export interface OverviewResponse {
  kpis: {
    total_incidents: number;
    active_incidents: number;
    critical_open: number;
    resolved_incidents: number;
    escalated_incidents: number;
    pending_approvals: number;
    memory_entries: number;
  };
  infrastructure_health: {
    service: string;
    status: string;
    availability_pct: number;
    latency_ms: number;
    cpu_pct: number;
    latest_incident?: string;
  }[];
  recent_agent_activity: {
    id: number;
    incident_code: string;
    agent_name: string;
    status: string;
    summary: string;
    duration_ms: number;
    created_at: string;
  }[];
  scenarios: {
    key: string;
    title: string;
    service_name: string;
    severity: string;
  }[];
  failure_drills: {
    key: string;
    title: string;
    description: string;
  }[];
}

export interface TrueForgeManifest {
  project: string;
  team: string;
  track: string;
  model_routing: {
    primary_provider: string;
    model: string;
    configured: boolean;
    fallback: string;
    rationale: string;
  };
  capabilities_used: {
    id: string;
    name: string;
    where_used: string;
    why_needed: string;
  }[];
  mcp_tools: {
    name: string;
    server: string;
    description: string;
    requires_approval: boolean;
  }[];
  skills: {
    name: string;
    description: string;
    triggers: string[];
    mutating_tools: string[];
    path: string;
  }[];
  interface: string;
}
