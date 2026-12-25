import type {
  ArtifactItem,
  BenchmarkResponse,
  CheckpointsSnapshotResponse,
  DomainsResponse,
  HealthResponse,
  HierarchyResponse,
  LogEntryEvent,
  MemorySnapshotResponse,
  ModelStatusResponse,
  Phase2BenchmarkResponse,
  RecoveryAndRoutingResponse,
  RunDetailResponse,
  RunSummary,
  SystemCapabilitiesResponse,
  VerificationReportResponse,
} from './types';

const API_BASE = '/api/v1';

export class ApiError extends Error {
  public readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  const resp = await fetch(url, init);
  if (!resp.ok) {
    let detail = `HTTP ${resp.status}`;
    try {
      const body = await resp.json();
      if (body?.detail) detail = String(body.detail);
    } catch {
      // ignore non-JSON error bodies
    }
    throw new ApiError(detail, resp.status);
  }
  return (await resp.json()) as T;
}

export type RepoOption = {key:string; issue:string; target:string; difficulty:string; allowed?:string[]}
export type Snapshot = {baseline:Record<string,string>; candidate:Record<string,string>; patch:string; verified:boolean}
export type SoftwareTrial = {id:string; configuration:string; case:string; verified:boolean; claims:number; difficulty:string; status:string; tools:number; seconds:number; verification_seconds:number; prompt_tokens:number; output_tokens:number; replans:number; preserved:number; repeated:number; rejected_claims:number; checks:Record<string,string>}
export const api = {
  repositories: () => fetchJson<{image:string|null;items:RepoOption[]}>(API_BASE+'/repositories'),
  launchRepair: (key:string,issue:string,seconds:number,tools:number) =>
    fetchJson<RunSummary>(API_BASE+'/repositories',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key,issue,seconds,tools})}),
  repository: (id:string) => fetchJson<Snapshot>(API_BASE+'/runs/'+encodeURIComponent(id)+'/repository'),
  softwareTrials: () => fetchJson<SoftwareTrial[]>(API_BASE+'/benchmarks/software'),
  getHealth: () => fetchJson<HealthResponse>(`${API_BASE}/health`),
  getModelStatus: () => fetchJson<ModelStatusResponse>(`${API_BASE}/model/status`),
  getDomains: () => fetchJson<DomainsResponse>(`${API_BASE}/domains`),
  listRuns: () => fetchJson<RunSummary[]>(`${API_BASE}/runs`),
  getRunDetail: (runId: string) => fetchJson<RunDetailResponse>(`${API_BASE}/runs/${encodeURIComponent(runId)}`),
  getRunEvents: (runId: string, afterSeq = 0) =>
    fetchJson<{ run_id: string; count: number; events: LogEntryEvent[] }>(
      `${API_BASE}/runs/${encodeURIComponent(runId)}/events?after_seq=${afterSeq}`
    ),
  getRunVerification: (runId: string) =>
    fetchJson<VerificationReportResponse>(`${API_BASE}/runs/${encodeURIComponent(runId)}/verification`),
  getRunArtifacts: (runId: string) =>
    fetchJson<ArtifactItem[]>(`${API_BASE}/runs/${encodeURIComponent(runId)}/artifacts`),
  getArtifactDownloadUrl: (runId: string, artifactId: string) =>
    `${API_BASE}/runs/${encodeURIComponent(runId)}/artifacts/${encodeURIComponent(artifactId)}`,
  getBenchmarks: () => fetchJson<BenchmarkResponse>(`${API_BASE}/benchmarks`),
  getPhase2Benchmarks: () => fetchJson<Phase2BenchmarkResponse>(`${API_BASE}/benchmarks/phase2`),
  getSystemCapabilities: () => fetchJson<SystemCapabilitiesResponse>(`${API_BASE}/system/capabilities`),
  getRunHierarchy: (runId: string) =>
    fetchJson<HierarchyResponse>(`${API_BASE}/runs/${encodeURIComponent(runId)}/hierarchy`),
  getRunMemory: (runId: string) =>
    fetchJson<MemorySnapshotResponse>(`${API_BASE}/runs/${encodeURIComponent(runId)}/memory`),
  getRunCheckpoints: (runId: string) =>
    fetchJson<CheckpointsSnapshotResponse>(`${API_BASE}/runs/${encodeURIComponent(runId)}/checkpoints`),
  getRunRecovery: (runId: string) =>
    fetchJson<RecoveryAndRoutingResponse>(`${API_BASE}/runs/${encodeURIComponent(runId)}/recovery`),
  resumeRun: (runId: string, confirmUnknownAction?: 'retry' | 'abort') =>
    fetchJson<RunDetailResponse>(`${API_BASE}/runs/${encodeURIComponent(runId)}/resume`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ confirm_unknown_action: confirmUnknownAction ?? null }),
    }),
  cancelRun: (runId: string, reason = 'Cancelled from UI') =>
    fetchJson<RunSummary>(`${API_BASE}/runs/${encodeURIComponent(runId)}/cancel`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason }),
    }),
  submitIntervention: (
    runId: string,
    payload: { intervention_id: string; decision: 'approve' | 'reject' | 'clarify' | 'cancel'; response_text?: string }
  ) =>
    fetchJson<RunDetailResponse>(`${API_BASE}/runs/${encodeURIComponent(runId)}/interventions`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...payload, response_text: payload.response_text ?? '', actor: 'user' }),
    }),
  createRun: async (formData: FormData): Promise<RunSummary> =>
    fetchJson<RunSummary>(`${API_BASE}/runs`, { method: 'POST', body: formData }),
};
