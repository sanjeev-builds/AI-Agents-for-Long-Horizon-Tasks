import type {
  ArtifactItem,
  BenchmarkResponse,
  DomainsResponse,
  HealthResponse,
  LogEntryEvent,
  ModelStatusResponse,
  RunDetailResponse,
  RunSummary,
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

export const api = {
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
  createRun: async (formData: FormData): Promise<RunSummary> =>
    fetchJson<RunSummary>(`${API_BASE}/runs`, { method: 'POST', body: formData }),
};
