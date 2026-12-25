import React, { useCallback, useEffect, useRef, useState } from 'react';
import {
  Activity,
  BarChart3,
  Cpu,
  History,
  Info,
  LayoutDashboard,
  Maximize2,
  Minimize2,
  PlayCircle,
  PlusCircle,
  RefreshCw,
  Settings,
  ShieldCheck,
} from 'lucide-react';
import { api } from './api';
import { AgentWorldCanvas } from './components/AgentWorldCanvas';
import { EngineeringInspector } from './components/EngineeringInspector';
import { NewRunPanel } from './components/NewRunPanel';
import { ResearchAnalyticsView } from './components/ResearchAnalyticsView';
import {
  clearStoredRunId,
  loadStoredRunId,
  reconcileRunFetchError,
  saveStoredRunId,
} from './state/activeRunStorage';
import { INITIAL_PROJECTION, reduceRunEvents, type DerivedRunProjection } from './state/eventReducer';
import type {
  BenchmarkResponse,
  DomainInfo,
  HealthResponse,
  LogEntryEvent,
  ModelStatusResponse,
  RunDetailResponse,
  RunSummary,
  ScenarioInfo,
  VerificationReportResponse,
  WorkstationId,
} from './types';

type PageId = 'world' | 'new_run' | 'dashboard' | 'runs' | 'research' | 'settings' | 'about';

export const App: React.FC = () => {
  const [page, setPage] = useState<PageId>('world');
  const [presentationMode, setPresentationMode] = useState(false);

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [modelStatus, setModelStatus] = useState<ModelStatusResponse | null>(null);
  const [domains, setDomains] = useState<DomainInfo[]>([]);
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([]);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [benchmarks, setBenchmarks] = useState<BenchmarkResponse | null>(null);

  const [selectedRunId, setSelectedRunId] = useState<string | null>(() =>
    loadStoredRunId(typeof window !== 'undefined' ? window.localStorage : null)
  );
  const selectedRunIdRef = useRef<string | null>(selectedRunId);
  selectedRunIdRef.current = selectedRunId;
  const runsRef = useRef<RunSummary[]>([]);
  runsRef.current = runs;
  const [runDetail, setRunDetail] = useState<RunDetailResponse | null>(null);
  const [verification, setVerification] = useState<VerificationReportResponse | null>(null);
  const [projection, setProjection] = useState<DerivedRunProjection>(INITIAL_PROJECTION);
  const [selectedStation, setSelectedStation] = useState<WorkstationId>('orchestrator');
  const [sseConnected, setSseConnected] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);

  const sseRef = useRef<EventSource | null>(null);

  const refreshBootstrap = useCallback(async () => {
    try {
      setApiError(null);
      const [h, m, d, r, b] = await Promise.all([
        api.getHealth(),
        api.getModelStatus(),
        api.getDomains(),
        api.listRuns(),
        api.getBenchmarks(),
      ]);
      setHealth(h);
      setModelStatus(m);
      setDomains(d.domains);
      setScenarios(d.scenarios);
      setRuns(r);
      setBenchmarks(b);
      const curSelected = selectedRunIdRef.current;
      if (!curSelected && r.length > 0) {
        setSelectedRunId(r[0].run_id);
      } else if (curSelected && !r.some((item) => item.run_id === curSelected)) {
        // Verify deleted/nonexistent stored run ID only after backend run list succeeded
        const fallback = r.length > 0 ? r[0].run_id : null;
        if (fallback) {
          saveStoredRunId(typeof window !== 'undefined' ? window.localStorage : null, fallback);
        } else {
          clearStoredRunId(typeof window !== 'undefined' ? window.localStorage : null);
        }
        setSelectedRunId(fallback);
      }
    } catch (err) {
      setApiError(err instanceof Error ? err.message : 'Backend API unreachable on http://127.0.0.1:8000');
    }
  }, []);

  useEffect(() => {
    refreshBootstrap();
  }, [refreshBootstrap]);

  const handleRunFetchFailure = useCallback((runId: string, err: unknown): boolean => {
    const res = reconcileRunFetchError(
      err,
      runId,
      runsRef.current,
      typeof window !== 'undefined' ? window.localStorage : null
    );
    if (res.handledAsMissing) {
      setApiError(null);
      setSelectedRunId(res.nextRunId);
      return true;
    }
    setApiError(res.errorMessage);
    return false;
  }, []);

  const refreshRunAuthoritativeState = useCallback(
    async (runId: string): Promise<boolean> => {
      try {
        const [det, ver] = await Promise.all([
          api.getRunDetail(runId),
          api.getRunVerification(runId),
        ]);
        setApiError(null);
        setRunDetail(det);
        setVerification(ver);
        return true;
      } catch (err) {
        handleRunFetchFailure(runId, err);
        return false;
      }
    },
    [handleRunFetchFailure]
  );

  // Subscribe to SSE stream & catch-up persisted events whenever selectedRunId changes
  useEffect(() => {
    if (sseRef.current) {
      sseRef.current.close();
      sseRef.current = null;
    }
    setSseConnected(false);
    if (!selectedRunId) {
      setRunDetail(null);
      setVerification(null);
      setProjection(INITIAL_PROJECTION);
      return;
    }

    saveStoredRunId(typeof window !== 'undefined' ? window.localStorage : null, selectedRunId);

    let cancelled = false;
    setProjection(INITIAL_PROJECTION);

    const connect = async () => {
      const loaded = await refreshRunAuthoritativeState(selectedRunId);
      if (cancelled || !loaded) return;
      const evResp = await api.getRunEvents(selectedRunId, 0);
      if (cancelled) return;
      setProjection((prev) => reduceRunEvents(prev, evResp.events));
      const lastSeq = evResp.events.length ? evResp.events[evResp.events.length - 1].seq : 0;

      const src = new EventSource(`/api/v1/runs/${encodeURIComponent(selectedRunId)}/stream?after_seq=${lastSeq}`);
      sseRef.current = src;
      src.onopen = () => setSseConnected(true);
      src.onerror = () => setSseConnected(false);

      const handleEvent = (raw: MessageEvent) => {
        try {
          const parsed = JSON.parse(raw.data) as LogEntryEvent;
          setProjection((prev) => reduceRunEvents(prev, [parsed]));
          if (
            [
              'plan_created',
              'execution_reported',
              'verification_completed',
              'replan_applied',
              'goal_verification_completed',
              'task_completed',
              'task_blocked',
              'budget_exceeded',
              'task_failed',
            ].includes(parsed.event_type)
          ) {
            refreshRunAuthoritativeState(selectedRunId);
            api.listRuns().then(setRuns).catch(() => {});
          }
          if (['task_completed', 'task_blocked', 'budget_exceeded', 'task_failed'].includes(parsed.event_type)) {
            src.close();
            setSseConnected(false);
          }
        } catch {
          // ignore non-JSON heartbeat
        }
      };

      const knownTypes = [
        'task_initialized',
        'planning_started',
        'plan_created',
        'subtask_started',
        'tool_call_started',
        'tool_call_completed',
        'artifact_created',
        'execution_reported',
        'verification_started',
        'verification_completed',
        'policy_decision',
        'subtask_queued_for_retry',
        'replanning_started',
        'verified_progress_preserved',
        'replan_applied',
        'goal_verification_started',
        'goal_verification_completed',
        'task_completed',
        'task_blocked',
        'budget_exceeded',
        'task_failed',
      ];
      for (const t of knownTypes) {
        src.addEventListener(t, handleEvent);
      }
    };

    connect().catch((err) => {
      if (!cancelled) {
        handleRunFetchFailure(selectedRunId, err);
      }
    });

    return () => {
      cancelled = true;
      if (sseRef.current) {
        sseRef.current.close();
        sseRef.current = null;
      }
    };
  }, [selectedRunId, refreshRunAuthoritativeState, handleRunFetchFailure]);

  const handleRunStarted = (created: RunSummary) => {
    setRuns((prev) => [created, ...prev.filter((r) => r.run_id !== created.run_id)]);
    setSelectedRunId(created.run_id);
    setPage('world');
  };

  const quickLaunchScenario = async (scenarioId: string) => {
    const sc = scenarios.find((s) => s.id === scenarioId);
    if (!sc) return;
    const fd = new FormData();
    fd.append('domain', sc.domain);
    fd.append('execution_mode', sc.mode);
    fd.append('scenario_id', sc.id);
    fd.append('user_goal', sc.description);
    const created = await api.createRun(fd);
    handleRunStarted(created);
  };

  const navItems: Array<{ id: PageId; label: string; icon: React.FC<{ className?: string }> }> = [
    { id: 'world', label: 'Agent World', icon: PlayCircle },
    { id: 'new_run', label: 'New Task', icon: PlusCircle },
    { id: 'dashboard', label: 'Overview', icon: LayoutDashboard },
    { id: 'runs', label: `Run History (${runs.length})`, icon: History },
    { id: 'research', label: 'Research Benchmarks', icon: BarChart3 },
    { id: 'settings', label: 'System Status', icon: Settings },
    { id: 'about', label: 'Architecture', icon: Info },
  ];

  const meta = runDetail?.meta ?? null;

  return (
    <div className="min-h-screen flex flex-col bg-[#0B1020] text-[#E5E7EB]">
      {/* Top Bar */}
      <header className="h-14 border-b border-[#293548] bg-[#111827] px-4 flex items-center justify-between gap-3 shrink-0">
        <div className="flex items-center gap-3">
          <div className="w-8 h-8 rounded-lg bg-sky-500/20 border border-sky-400/40 flex items-center justify-center">
            <ShieldCheck className="w-5 h-5 text-[#38BDF8]" />
          </div>
          <div>
            <div className="text-sm font-bold tracking-tight text-slate-100 leading-tight">
              AAFLHT — Agent World
            </div>
            <div className="text-[10px] text-slate-400">
              An Evidence-Gated Agentic AI Execution and Reliability Platform
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2.5 text-xs">
          {/* Truthful Ollama Model Status Pill */}
          <div
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border font-mono text-[11px] ${
              modelStatus?.model_available
                ? 'bg-emerald-500/15 border-emerald-500/40 text-emerald-300'
                : 'bg-amber-500/15 border-amber-500/40 text-amber-300'
            }`}
          >
            <Cpu className="w-3.5 h-3.5" />
            <span>
              {modelStatus?.model_available
                ? `Ollama: ${modelStatus.configured_model}`
                : 'Ollama: Offline / Unavailable'}
            </span>
          </div>

          {meta && (
            <div className="hidden md:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full border border-[#293548] bg-[#0B1020] font-mono text-[11px]">
              <Activity className={`w-3.5 h-3.5 ${sseConnected ? 'text-sky-400 animate-pulse' : 'text-slate-500'}`} />
              <span className="text-slate-300">{meta.execution_mode.toUpperCase()}</span>
              <span className="text-slate-600">|</span>
              <span
                className={
                  meta.run_status === 'completed'
                    ? 'text-emerald-400 font-semibold'
                    : meta.run_status === 'blocked' || meta.run_status === 'failed'
                    ? 'text-red-400 font-semibold'
                    : 'text-sky-300 font-semibold'
                }
              >
                {meta.run_status.toUpperCase()}
              </span>
            </div>
          )}

          <button
            type="button"
            onClick={() => setPresentationMode((p) => !p)}
            title="Toggle projector-friendly presentation mode"
            className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md bg-[#172033] hover:bg-slate-700 border border-[#293548] text-slate-200 text-xs"
          >
            {presentationMode ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
            <span className="hidden sm:inline">{presentationMode ? 'Exit Focus' : 'Present'}</span>
          </button>

          <button
            type="button"
            onClick={refreshBootstrap}
            title="Refresh backend & Ollama status"
            className="p-1.5 rounded-md bg-[#172033] hover:bg-slate-700 border border-[#293548] text-slate-300"
          >
            <RefreshCw className="w-3.5 h-3.5" />
          </button>
        </div>
      </header>

      {apiError && (
        <div className="bg-red-500/15 border-b border-red-500/40 px-4 py-2 text-xs text-red-200 font-mono">
          API Warning: {apiError}
        </div>
      )}

      {/* Body Shell */}
      <div className="flex-1 flex min-h-0">
        {/* Left Navigation Sidebar */}
        {!presentationMode && (
          <aside className="w-52 border-r border-[#293548] bg-[#111827] p-3 flex flex-col justify-between shrink-0 hidden md:flex">
            <nav className="space-y-1">
              {navItems.map(({ id, label, icon: Icon }) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setPage(id)}
                  className={`w-full flex items-center gap-2.5 px-3 py-2 rounded-lg text-xs font-medium transition ${
                    page === id
                      ? 'bg-sky-500/15 text-sky-300 border border-sky-500/40'
                      : 'text-slate-400 hover:text-slate-100 hover:bg-slate-800/60'
                  }`}
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{label}</span>
                </button>
              ))}
            </nav>

            <div className="rounded-lg border border-[#293548] bg-[#0B1020] p-2.5 text-[10px] space-y-1 text-slate-400">
              <div className="font-semibold text-slate-200">Core Architectural Rule</div>
              <p className="leading-relaxed">
                Executor claims. Verifier proves. Contract locks the goal. Selective replanning preserves verified work.
              </p>
              <div className="font-mono text-slate-500 pt-1 border-t border-slate-800">
                REVA · R23EA106 · Phase-I
              </div>
            </div>
          </aside>
        )}

        {/* Main Workspace Content */}
        <main className="flex-1 p-4 overflow-y-auto min-w-0">
          {/* Mobile compact nav */}
          <div className="flex md:hidden gap-1.5 mb-3 overflow-x-auto pb-1">
            {navItems.map(({ id, label }) => (
              <button
                key={id}
                type="button"
                onClick={() => setPage(id)}
                className={`px-2.5 py-1 rounded text-xs whitespace-nowrap border ${
                  page === id ? 'bg-sky-500/20 border-sky-400 text-sky-300' : 'bg-[#111827] border-[#293548] text-slate-400'
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {page === 'world' && (
            <div className="space-y-3">
              {/* Quick One-Click Live Demo Bar */}
              <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-[#293548] bg-[#111827] px-3 py-2">
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="text-[11px] font-semibold text-slate-300 mr-1">Quick Demo:</span>
                  {[
                    ['normal_success', '1. Multi-Stage DAG'],
                    ['false_success_retry', '2. False 99999 -> Retry'],
                    ['selective_replanning', '3. Selective Replan'],
                    ['goal_drift_u02', '4. U02 Goal Drift Blocked'],
                    ['structured_json_success', '5. JSON Domain'],
                  ].map(([id, label]) => (
                    <button
                      key={id}
                      type="button"
                      onClick={() => quickLaunchScenario(id)}
                      className="px-2 py-1 rounded bg-[#172033] hover:bg-sky-500/20 hover:border-sky-400 border border-[#293548] text-[11px] text-slate-200 transition"
                    >
                      {label}
                    </button>
                  ))}
                  <button
                    type="button"
                    onClick={() => setPage('new_run')}
                    className="px-2 py-1 rounded bg-sky-500/20 hover:bg-sky-500/30 border border-sky-400/50 text-[11px] text-sky-300 font-medium"
                  >
                    + Custom / Live Ollama
                  </button>
                </div>

                {meta && (
                  <div className="flex items-center gap-3 font-mono text-[11px] text-slate-300">
                    <span>Plan v{meta.plan_version}</span>
                    <span>Verified {meta.verified_requirements}/{meta.total_requirements}</span>
                    <span>Tools {meta.total_tool_calls}</span>
                    <span>Replans {meta.replan_count}</span>
                  </div>
                )}
              </div>

              {/* Agent World + Live Inspector Split */}
              <div className="grid grid-cols-1 xl:grid-cols-12 gap-4 items-start">
                <div className="xl:col-span-8">
                  <AgentWorldCanvas
                    steps={projection.animationSteps}
                    preservedSubtasks={projection.preservedSubtasks}
                    backendStatus={meta?.run_status ?? 'idle'}
                    isHistoricalReplay={Boolean(runDetail?.is_historical_replay)}
                    onSelectStation={setSelectedStation}
                  />
                </div>
                <div className="xl:col-span-4 xl:h-[630px]">
                  <EngineeringInspector
                    runDetail={runDetail}
                    verification={verification}
                    projection={projection}
                    selectedStation={selectedStation}
                  />
                </div>
              </div>
            </div>
          )}

          {page === 'new_run' && (
            <NewRunPanel
              domains={domains}
              scenarios={scenarios}
              modelStatus={modelStatus}
              onRunStarted={handleRunStarted}
            />
          )}

          {page === 'dashboard' && (
            <div className="space-y-4">
              <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
                <StatCard label="Total Runs" value={String(runs.length)} sub="Persisted isolated workspaces" />
                <StatCard
                  label="Verified Completed"
                  value={String(runs.filter((r) => r.run_status === 'completed').length)}
                  sub="Passed immutable goal gate"
                  accent="text-emerald-400"
                />
                <StatCard
                  label="Blocked / Rejected"
                  value={String(runs.filter((r) => r.run_status === 'blocked' || r.run_status === 'budget_exceeded').length)}
                  sub="Zero false completions"
                  accent="text-amber-300"
                />
                <StatCard
                  label="Supported Domains"
                  value={String(domains.length)}
                  sub="revenue_v1, structured_json_v1"
                  accent="text-sky-300"
                />
              </div>

              <div className="rounded-xl border border-[#293548] bg-[#111827] p-4">
                <h2 className="text-sm font-semibold text-slate-100 mb-3">Recent Runs</h2>
                {runs.length === 0 ? (
                  <p className="text-xs text-slate-400">No runs recorded yet. Launch a scenario from Agent World or New Task.</p>
                ) : (
                  <div className="space-y-2">
                    {runs.slice(0, 8).map((r) => (
                      <button
                        key={r.run_id}
                        type="button"
                        onClick={() => {
                          setSelectedRunId(r.run_id);
                          setPage('world');
                        }}
                        className="w-full flex items-center justify-between gap-2 rounded-lg border border-[#293548] bg-[#0B1020] px-3 py-2 hover:border-sky-400 text-left"
                      >
                        <div>
                          <div className="font-mono text-xs text-slate-100">{r.run_id}</div>
                          <div className="text-[11px] text-slate-400 truncate max-w-xl">{r.user_goal}</div>
                        </div>
                        <div className="flex items-center gap-2 font-mono text-[10px]">
                          <span className="text-slate-400">{r.domain}</span>
                          <span className="px-2 py-0.5 rounded bg-slate-800 text-slate-300">{r.execution_mode}</span>
                          <span
                            className={`px-2 py-0.5 rounded font-semibold uppercase ${
                              r.run_status === 'completed'
                                ? 'bg-emerald-500/20 text-emerald-300'
                                : 'bg-red-500/20 text-red-300'
                            }`}
                          >
                            {r.run_status}
                          </span>
                        </div>
                      </button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {page === 'runs' && (
            <div className="rounded-xl border border-[#293548] bg-[#111827] overflow-hidden">
              <div className="px-4 py-3 border-b border-[#293548] flex items-center justify-between">
                <h2 className="text-sm font-semibold text-slate-100">Run History & Historical Replay</h2>
                <span className="text-xs text-slate-400">Click any run to inspect evidence & replay animation</span>
              </div>
              <div className="overflow-x-auto">
                <table className="w-full text-xs font-mono">
                  <thead>
                    <tr className="bg-[#172033] text-slate-400 border-b border-[#293548]">
                      <th className="text-left px-3 py-2">Run ID</th>
                      <th className="text-left px-3 py-2">Domain</th>
                      <th className="text-left px-3 py-2">Mode</th>
                      <th className="text-left px-3 py-2">Status</th>
                      <th className="text-right px-3 py-2">Plan</th>
                      <th className="text-right px-3 py-2">Tools</th>
                      <th className="text-right px-3 py-2">Replans</th>
                      <th className="text-right px-3 py-2">Runtime</th>
                    </tr>
                  </thead>
                  <tbody>
                    {runs.map((r) => (
                      <tr
                        key={r.run_id}
                        onClick={() => {
                          setSelectedRunId(r.run_id);
                          setPage('world');
                        }}
                        className="border-b border-slate-800/70 hover:bg-sky-500/10 cursor-pointer"
                      >
                        <td className="px-3 py-2 text-sky-300">{r.run_id}</td>
                        <td className="px-3 py-2 text-slate-300">{r.domain}</td>
                        <td className="px-3 py-2 text-slate-400">{r.execution_mode}</td>
                        <td className="px-3 py-2 font-semibold uppercase">{r.run_status}</td>
                        <td className="px-3 py-2 text-right">v{r.plan_version}</td>
                        <td className="px-3 py-2 text-right">{r.total_tool_calls}</td>
                        <td className="px-3 py-2 text-right">{r.replan_count}</td>
                        <td className="px-3 py-2 text-right text-slate-400">
                          {r.elapsed_seconds != null ? `${r.elapsed_seconds}s` : '—'}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {page === 'research' && <ResearchAnalyticsView benchmarks={benchmarks} />}

          {page === 'settings' && (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <div className="rounded-xl border border-[#293548] bg-[#111827] p-4 space-y-2 text-xs font-mono">
                <h2 className="text-sm font-sans font-semibold text-slate-100">Backend Health</h2>
                <pre className="p-3 rounded bg-[#0B1020] text-slate-300 overflow-x-auto">
                  {JSON.stringify(health, null, 2)}
                </pre>
              </div>
              <div className="rounded-xl border border-[#293548] bg-[#111827] p-4 space-y-2 text-xs font-mono">
                <h2 className="text-sm font-sans font-semibold text-slate-100">Local Ollama Model Status</h2>
                <pre className="p-3 rounded bg-[#0B1020] text-slate-300 overflow-x-auto">
                  {JSON.stringify(modelStatus, null, 2)}
                </pre>
              </div>
            </div>
          )}

          {page === 'about' && (
            <div className="rounded-xl border border-[#293548] bg-[#111827] p-6 space-y-4 max-w-4xl">
              <h2 className="text-base font-bold text-slate-100">
                AAFLHT — AI Agents for Long-Horizon Tasks (Phase-I Architecture)
              </h2>
              <p className="text-xs text-slate-300 leading-relaxed">
                Developed at REVA University (School of CSE, B.Tech CSE — AI & ML, Problem Statement{' '}
                <code className="text-sky-300">CAIML_Nimrita_Koul_3_PS_212</code>, Student: Sanjeev Kumar, SRN{' '}
                <code className="text-sky-300">R23EA106</code>). Assigned technical module:{' '}
                <strong className="text-emerald-300">Independent Verification and Selective Replanning</strong>.
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
                <div className="rounded-lg border border-[#293548] bg-[#0B1020] p-3">
                  <div className="font-semibold text-sky-300 mb-1">LLM-Driven Components</div>
                  <p className="text-slate-400">
                    Planner (<code className="text-slate-200">planner.py</code>) and Executor action selection (<code className="text-slate-200">executor.py</code>) powered by local Ollama <code className="text-slate-200">qwen2.5:7b</code> with Pydantic JSON schema enforcement.
                  </p>
                </div>
                <div className="rounded-lg border border-[#293548] bg-[#0B1020] p-3">
                  <div className="font-semibold text-emerald-300 mb-1">Deterministic Verification & Control</div>
                  <p className="text-slate-400">
                    Independent Verifier (<code className="text-slate-200">verifier.py</code>), Immutable Contracts (<code className="text-slate-200">schemas.py</code>), Task State Store (<code className="text-slate-200">state_store.py</code>), Replanning Policy & Budgets (<code className="text-slate-200">policy.py</code>), and 8 Sandboxed Tools (<code className="text-slate-200">tools.py</code>) run with zero LLM self-grading.
                  </p>
                </div>
              </div>
            </div>
          )}
        </main>
      </div>
    </div>
  );
};

const StatCard: React.FC<{ label: string; value: string; sub: string; accent?: string }> = ({
  label,
  value,
  sub,
  accent = 'text-slate-100',
}) => (
  <div className="rounded-xl border border-[#293548] bg-[#111827] p-4">
    <div className="text-xs text-slate-400">{label}</div>
    <div className={`text-2xl font-mono font-bold mt-1 ${accent}`}>{value}</div>
    <div className="text-[11px] text-slate-500 mt-0.5">{sub}</div>
  </div>
);
