export type ExecutionMode = 'live' | 'offline_demo' | 'controlled_failure' | 'historical_replay';
export type DomainKind = 'revenue_v1' | 'structured_json_v1';

export type WorkstationId =
  | 'orchestrator'
  | 'planner'
  | 'executor'
  | 'verifier'
  | 'state_store'
  | 'recovery'
  | 'budget'
  | 'audit_log';

export interface HealthResponse {
  status: 'ok';
  service: string;
  version: string;
  active_runs: number;
  total_runs: number;
}

export interface ModelStatusResponse {
  ollama_reachable: boolean;
  configured_model: string;
  model_available: boolean;
  available_models: string[];
  error?: string | null;
}

export interface DomainInfo {
  kind: DomainKind;
  name: string;
  description: string;
  accepted_extensions: string[];
  default_input_file: string;
  default_output_file: string;
  parameters: Array<{ name: string; default: string; description: string }>;
}

export interface ScenarioInfo {
  id: string;
  name: string;
  domain: DomainKind;
  mode: ExecutionMode;
  description: string;
  demonstrates: string[];
}

export interface DomainsResponse {
  domains: DomainInfo[];
  scenarios: ScenarioInfo[];
}

export interface LogEntryEvent {
  schema_version?: string;
  run_id?: string | null;
  seq: number;
  timestamp: string;
  task_id: string;
  event_type: string;
  component?: string;
  subtask_id?: string | null;
  requirement_id?: string | null;
  attempt?: number | null;
  plan_version?: number | null;
  payload: Record<string, unknown>;
}

export interface ArtifactItem {
  artifact_id: string;
  path: string;
  produced_by_subtask: string;
  verified: boolean;
  is_contract_output: boolean;
  sha256_hash?: string | null;
  size_bytes?: number | null;
  content_type: string;
  preview?: string | null;
}

export interface RunSummary {
  run_id: string;
  task_id: string;
  domain: DomainKind | 'repository_maintenance_v1';
  execution_mode: ExecutionMode;
  scenario_id?: string | null;
  user_goal: string;
  run_status:
    | 'queued'
    | 'interrupted'
    | 'running'
    | 'completed'
    | 'blocked'
    | 'budget_exceeded'
    | 'failed'
    | 'paused'
    | 'cancelled'
    | 'approval_required'
    | 'clarification_required';
  overall_status?: string | null;
  model_name?: string | null;
  plan_version: number;
  total_rounds: number;
  total_tool_calls: number;
  replan_count: number;
  verified_requirements: number;
  total_requirements: number;
  created_at: string;
  completed_at?: string | null;
  elapsed_seconds?: number | null;
  error?: string | null;
}

export interface VerificationCheckResult {
  check_type: string;
  target_path: string;
  passed: boolean;
  observed_value?: unknown;
  details: string;
}

export interface VerificationEvidence {
  subtask_id: string;
  verified_at: string;
  passed: boolean;
  check_results: VerificationCheckResult[];
  summary: string;
}

export interface ToolCallRecord {
  tool_name: string;
  arguments: Record<string, unknown>;
  output: string;
  succeeded: boolean;
  executed_at: string;
}

export interface ExecutionReport {
  subtask_id: string;
  claimed_success: boolean;
  tool_calls: ToolCallRecord[];
  output_summary: string;
  blocker_reason?: string | null;
  produced_artifacts: string[];
  completed_at: string;
}

export interface RequirementView {
  subtask_id: string;
  requirement_id?: string | null;
  title: string;
  description?: string;
  status: 'pending' | 'untrusted' | 'completed' | 'blocked';
  depends_on: string[];
  attempts: number;
  acceptance_criteria: Array<{
    check_type: string;
    target_path: string;
    expected_value?: unknown;
    description?: string;
  }>;
  verification_evidence?: VerificationEvidence | null;
  verification_history: VerificationEvidence[];
  attempt_history: ExecutionReport[];
  blocker_reason?: string | null;
}

export interface VerificationReportResponse {
  run_id: string;
  overall_status?: string | null;
  plan_version: number;
  replan_count: number;
  acceptance_contract?: Record<string, unknown> | null;
  goal_verification?: {
    contract_sha256: string;
    source_sha256?: string | null;
    output_sha256?: string | null;
    verification: VerificationEvidence;
  } | null;
  requirements: RequirementView[];
  artifacts: ArtifactItem[];
}

export interface RunDetailResponse {
  meta: RunSummary;
  state: Record<string, unknown> | null;
  artifacts: ArtifactItem[];
  event_count: number;
  is_historical_replay: boolean;
}

export interface BenchmarkConfigStats {
  config_id: string;
  label: string;
  trials: number;
  claimed_completions: number;
  verified_completions: number;
  false_acceptances: number;
  failures_injected: number;
  failures_detected: number;
  recoveries_succeeded: number;
  repeated_completed_subtasks: number;
  avg_tool_calls: number;
  avg_runtime_ms: number;
  contract_preserved_rate: number;
}

export interface BenchmarkResponse {
  available: boolean;
  message?: string;
  generated_at?: string;
  mode?: string;
  model?: string;
  dataset_count?: number;
  summary?: BenchmarkConfigStats[];
  trials?: Array<Record<string, unknown>>;
}

export interface HierarchyResponse {
  run_id: string;
  plan_version: number;
  contract_version: number;
  milestones: Array<{
    milestone_id: string;
    title: string;
    status: string;
    required: boolean;
    depends_on: string[];
    subtask_ids: string[];
    refined: boolean;
  }>;
  requirements: Array<{
    subtask_id: string;
    requirement_id?: string | null;
    milestone_id?: string | null;
    title: string;
    status: string;
    required: boolean;
    depends_on: string[];
    artifact_dependencies: string[];
    attempts: number;
  }>;
  edges: Array<{ from: string; to: string; kind: string }>;
}

export interface MemorySnapshotResponse {
  run_id: string;
  count: number;
  records: Array<{
    memory_id: string;
    requirement_id?: string | null;
    artifact_hashes?: Record<string, string>;
    tags?: string[];
    category: string;
    trust_level: string;
    content: string;
    provenance: string;
    verified: boolean;
    invalidated: boolean;
    invalidation_reason?: string | null;
    created_at: string;
  }>;
}

export interface CheckpointsSnapshotResponse {
  run_id: string;
  checkpoints: Array<{
    checkpoint_id: string;
    artifact_hashes?: Record<string, string>;
    seq: number;
    plan_version: number;
    active_subtask_id?: string | null;
    state_sha256: string;
    budget_snapshot: Record<string, unknown>;
    created_at: string;
  }>;
  journal: Array<{
    journal_id: string;
    idempotency_key: string;
    subtask_id: string;
    attempt: number;
    side_effect_kind: string;
    status: string;
    updated_at: string;
  }>;
}

export interface RecoveryAndRoutingResponse {
  run_id: string;
  pending_intervention?: {
    intervention_id: string;
    kind: string;
    subtask_id?: string | null;
    prompt: string;
    proposed_action: string;
    status: string;
  } | null;
  human_decisions: Array<Record<string, unknown>>;
  contract_version: number;
  contract_revisions: Array<Record<string, unknown>>;
  recovery_decisions: Array<{
    seq: number;
    subtask_id?: string | null;
    action: string;
    reason: string;
    failure_record?: {
      category: string;
      severity: string;
      recoverable: boolean;
    } | null;
    backoff_seconds?: number;
  }>;
  model_routing: {
    stats?: {
      default_model: string;
      total_requests: number;
      total_tokens: number;
      failures: number;
      fallbacks: number;
    } | null;
    history: Array<Record<string, unknown>>;
  };
}

export interface Phase2BenchmarkResponse {
  available: boolean;
  phase2_ablation?: {
    generated_at: string;
    mode: string;
    model: string;
    task_count: number;
    domains: string[];
    total_trials: number;
    summary: Array<{
      config_id: string;
      label: string;
      trials: number;
      claimed_completions: number;
      verified_completions: number;
      false_acceptances: number;
      recoveries_succeeded: number;
      checkpoint_recoveries: number;
      repeated_completed_subtasks: number;
      wasted_permanent_retries: number;
      avg_tool_calls: number;
      avg_llm_requests: number;
      avg_runtime_ms: number;
    }>;
  } | null;
  live_llm_slice?: {
    generated_at: string;
    mode: string;
    model: string;
    trials: number;
    verified_completions: number;
    results: Array<{
      task_id: string;
      domain: string;
      overall_status: string;
      verified_complete: boolean;
      plan_version: number;
      replan_count: number;
      total_rounds: number;
      total_tool_calls: number;
      llm_requests: number;
      total_tokens: number;
      checkpoints_saved: number;
      verified_memories_stored: number;
      duration_seconds: number;
    }>;
  } | null;
}

export interface SystemCapabilitiesResponse {
  phase: string;
  ownership: string;
  domains: Array<{
    kind: string;
    display_name: string;
    description: string;
    permitted_tools?: string[];
    verification_layers?: string[];
    security_policy: string;
    deterministic_scope_note?: string;
  }>;
  sandbox: {
    docker_available: boolean;
    untrusted_code_execution_enabled?: boolean;
    isolation_mode: string;
    details: string;
  };
  capabilities: Record<string, boolean>;
}
