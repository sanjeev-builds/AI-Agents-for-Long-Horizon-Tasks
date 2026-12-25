import {
  FolderGit2,
  ArrowUpRight,
  Bell,
  Boxes,
  Cpu,
  Database,
  FlaskConical,
  GitBranch,
  History,
  LayoutDashboard,
  Menu,
  PanelLeft,
  Plus,
  Presentation,
  RefreshCw,
  Search,
  Settings,
  ShieldAlert,
  TerminalSquare,
  X,
} from 'lucide-react';
import React, { Suspense, useCallback, useEffect, useRef, useState } from 'react';
import { api } from './api';
import { CommandCentreView } from './components/CommandCentreView';
import { EngineeringInspector } from './components/EngineeringInspector';
import { MemoryExplorerView } from './components/MemoryExplorerView';
import { RepositoryStudio, SoftwareResearch } from './components/RepositoryStudio';
import { NewRunPanel } from './components/NewRunPanel';
import { PresentationView } from './components/PresentationView';
import { RecoveryCentreView } from './components/RecoveryCentreView';
import { ResearchAnalyticsView } from './components/ResearchAnalyticsView';
import { RunHistoryView } from './components/RunHistoryView';
import { SettingsView } from './components/SettingsView';
import { WorkflowStudioView } from './components/WorkflowStudioView';
import { date, mode, title } from './components/common';
import { ConfirmDialog, ToastContainer, type ToastMessage } from './components/ui/Primitives';
import {
  clearStoredRunId,
  loadStoredRunId,
  reconcileRunFetchError,
  saveStoredRunId,
} from './state/activeRunStorage';
import { INITIAL_PROJECTION, reduceRunEvents, type DerivedRunProjection } from './state/eventReducer';
import { loadStoredTheme, saveStoredTheme, type ThemeMode } from './state/metrics';
import type {
  BenchmarkResponse,
  CheckpointsSnapshotResponse,
  DomainInfo,
  HealthResponse,
  HierarchyResponse,
  LogEntryEvent,
  MemorySnapshotResponse,
  ModelStatusResponse,
  Phase2BenchmarkResponse,
  RecoveryAndRoutingResponse,
  RunDetailResponse,
  RunSummary,
  ScenarioInfo,
  SystemCapabilitiesResponse,
  VerificationReportResponse,
  WorkstationId,
} from './types';

const AgentWorldCanvas = React.lazy(() => import('./components/AgentWorldCanvas'));

type PageId =
  | 'repository'
  | 'overview'
  | 'world'
  | 'workflows'
  | 'memory'
  | 'recovery'
  | 'research'
  | 'runs'
  | 'settings'
  | 'new_run';

const NAV_ITEMS: Array<{
  id: Exclude<PageId, 'new_run'>;
  label: string;
  icon: React.FC<{ className?: string }>;
}> = [
  { id: 'overview', label: 'Command Centre', icon: LayoutDashboard },
  { id: 'repository', label: 'Repository Studio', icon: FolderGit2 },
  { id: 'world', label: 'Agent World', icon: Boxes },
  { id: 'workflows', label: 'Workflows', icon: GitBranch },
  { id: 'memory', label: 'Memory', icon: Database },
  { id: 'recovery', label: 'Recovery', icon: RefreshCw },
  { id: 'research', label: 'Research Lab', icon: FlaskConical },
  { id: 'runs', label: 'Run History', icon: History },
  { id: 'settings', label: 'Settings', icon: Settings },
];

const PAGE_TITLES: Record<PageId, { title: string }> = {
  repository: { title: 'Repository Studio' },
  overview: {
    title: 'Command Centre',
  },
  world: {
    title: 'Agent World 4.0',
  },
  workflows: {
    title: 'Workflow Studio',
  },
  memory: {
    title: 'Memory Explorer',
  },
  recovery: {
    title: 'Recovery Centre',
  },
  research: {
    title: 'Research Lab',
  },
  runs: {
    title: 'Run History',
  },
  settings: {
    title: 'Settings & Diagnostics',
  },
  new_run: {
    title: 'Create Workflow',
  },
};

export const App: React.FC = () => {
  const [page, setPage] = useState<PageId>('overview');
  const [jump, jumpTo] = useState<{ run: string | null; event: number }>();
  const [presentationMode, setPresentationMode] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => innerWidth >= 961 && innerWidth < 1140);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  const [inspectorOpen, setInspectorOpen] = useState(false);

  const [theme, setTheme] = useState<ThemeMode>(() =>
    loadStoredTheme(typeof window !== 'undefined' ? window.localStorage : null),
  );

  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [modelStatus, setModelStatus] = useState<ModelStatusResponse | null>(null);
  const [domains, setDomains] = useState<DomainInfo[]>([]);
  const [scenarios, setScenarios] = useState<ScenarioInfo[]>([]);
  const [runs, setRuns] = useState<RunSummary[]>([]);
  const [benchmarks, setBenchmarks] = useState<BenchmarkResponse | null>(null);
  const [phase2Benchmarks, setPhase2Benchmarks] = useState<Phase2BenchmarkResponse | null>(null);
  const [capabilities, setCapabilities] = useState<SystemCapabilitiesResponse | null>(null);

  const [selectedRunId, setSelectedRunId] = useState<string | null>(() =>
    loadStoredRunId(typeof window !== 'undefined' ? window.localStorage : null),
  );
  const selectedRunIdRef = useRef<string | null>(selectedRunId);
  selectedRunIdRef.current = selectedRunId;
  const runsRef = useRef<RunSummary[]>([]);
  runsRef.current = runs;

  const [runDetail, setRunDetail] = useState<RunDetailResponse | null>(null);
  const [verification, setVerification] = useState<VerificationReportResponse | null>(null);
  const [hierarchy, setHierarchy] = useState<HierarchyResponse | null>(null);
  const [memorySnapshot, setMemorySnapshot] = useState<MemorySnapshotResponse | null>(null);
  const [checkpointsSnapshot, setCheckpointsSnapshot] = useState<CheckpointsSnapshotResponse | null>(null);
  const [recoveryRouting, setRecoveryRouting] = useState<RecoveryAndRoutingResponse | null>(null);
  const [projection, setProjection] = useState<DerivedRunProjection>(INITIAL_PROJECTION);
  const [selectedStation, setSelectedStation] = useState<WorkstationId>('orchestrator');
  const [sseConnected, setSseConnected] = useState(false);
  const [apiError, setApiError] = useState<string | null>(null);
  const [loadingBootstrap, setLoadingBootstrap] = useState(true);

  const [toasts, setToasts] = useState<ToastMessage[]>([]);
  const [confirmState, setConfirmState] = useState<{
    open: boolean;
    action: 'cancel' | 'resume' | null;
  }>({ open: false, action: null });

  const sseRef = useRef<EventSource | null>(null);

  // Apply theme attribute to document root
  useEffect(() => {
    if (typeof document !== 'undefined') {
      document.documentElement.dataset.theme = theme;
    }
    saveStoredTheme(typeof window !== 'undefined' ? window.localStorage : null, theme);
  }, [theme]);

  // Close mobile drawer on Escape
  useEffect(() => {
    if (!mobileNavOpen && !presentationMode && !inspectorOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape' && !document.fullscreenElement && !palette.current?.open) {
        if (inspectorOpen) setInspectorOpen(false);
        else if (mobileNavOpen) setMobileNavOpen(false);
        else setPresentationMode(false);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [mobileNavOpen, presentationMode, inspectorOpen]);

  const pushToast = useCallback((tone: ToastMessage['tone'], title: string, detail?: string) => {
    const id = `${Date.now()}_${Math.random().toString(36).slice(2, 7)}`;
    setToasts((prev) => [...prev.slice(-3), { id, tone, title, detail }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 4500);
  }, []);

  const dismissToast = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const [cycle, reload] = React.useReducer((n) => n + 1, 0);
  const [memoryRun, setMemoryRun] = useState<RunSummary>();
  const [motion, setMotion] = useState(() => {
    try {
      return localStorage.getItem('aw-motion') === 'reduce';
    } catch {
      return false;
    }
  });
  useEffect(() => {
    document.documentElement.dataset.reduce = String(motion);
    try {
      localStorage.setItem('aw-motion', motion ? 'reduce' : 'auto');
    } catch {
      /* Use in-memory preference when storage is unavailable. */
    }
  }, [motion]);
  useEffect(() => {
    let stale = false;
    async function find() {
      for (const run of runs) {
        if (stale) return;
        const mem = await api.getRunMemory(run.run_id).catch(() => null);
        if (mem?.records.length) {
          if (!stale) {
            setMemoryRun(run);
            if (!selectedRunIdRef.current) setSelectedRunId(run.run_id);
          }
          return;
        }
      }
      if (!stale && !selectedRunIdRef.current) setSelectedRunId(runs[0]?.run_id ?? null);
    }
    if (
      runs.length &&
      !memoryRun &&
      (!selectedRunId || memorySnapshot?.count === 0 || checkpointsSnapshot?.checkpoints.length === 0)
    )
      void find();
    return () => {
      stale = true;
    };
  }, [runs, selectedRunId, memorySnapshot, memoryRun, checkpointsSnapshot]);
  const refreshBootstrap = useCallback(async () => {
    try {
      setLoadingBootstrap(true);
      setApiError(null);
      const [h, d, r, b, b2, cap] = await Promise.all([
        api.getHealth(),
        api.getDomains(),
        api.listRuns(),
        api.getBenchmarks().catch(() => null),
        api.getPhase2Benchmarks().catch(() => null),
        api.getSystemCapabilities().catch(() => null),
      ]);
      setHealth(h);
      setDomains(d.domains);
      setScenarios(d.scenarios);
      setRuns(r);
      setBenchmarks(b);
      setPhase2Benchmarks(b2);
      setCapabilities(cap);
      api
        .getModelStatus()
        .then(setModelStatus)
        .catch(() => setModelStatus(null));

      const curSelected = selectedRunIdRef.current;
      if (!curSelected && r.length > 0) {
        const active = r.find((x) =>
          ['running', 'queued', 'approval_required', 'clarification_required'].includes(x.run_status),
        );
        if (active) setSelectedRunId(active.run_id);
      } else if (
        curSelected &&
        !runsRef.current.some((x) => x.run_id === curSelected) &&
        !r.some((item) => item.run_id === curSelected)
      ) {
        const fallback = r.length > 0 ? r[0].run_id : null;
        if (fallback) {
          saveStoredRunId(typeof window !== 'undefined' ? window.localStorage : null, fallback);
        } else {
          clearStoredRunId(typeof window !== 'undefined' ? window.localStorage : null);
        }
        setSelectedRunId(fallback);
        pushToast('info', 'Saved workflow unavailable', 'Showing the most recent available run.');
      }
    } catch (err) {
      setApiError(err instanceof Error ? err.message : 'Backend API unreachable on http://127.0.0.1:8000');
    } finally {
      setLoadingBootstrap(false);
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
      typeof window !== 'undefined' ? window.localStorage : null,
    );
    if (res.handledAsMissing) {
      setApiError(null);
      pushToast(
        'info',
        'Saved workflow unavailable',
        res.nextRunId ? 'Showing another recorded run.' : 'No selected workflow.',
      );
      setSelectedRunId(res.nextRunId);
      return true;
    }
    setApiError(res.errorMessage);
    return false;
  }, []);

  const revision = useRef(0);
  const refreshRunAuthoritativeState = useCallback(
    async (runId: string): Promise<boolean> => {
      const token = ++revision.current;
      try {
        const [det, ver, hier, mem, cp, rec] = await Promise.all([
          api.getRunDetail(runId),
          api.getRunVerification(runId),
          api.getRunHierarchy(runId).catch(() => null),
          api.getRunMemory(runId).catch(() => null),
          api.getRunCheckpoints(runId).catch(() => null),
          api.getRunRecovery(runId).catch(() => null),
        ]);
        if (selectedRunIdRef.current !== runId || revision.current !== token) return false;
        setApiError(null);
        setRunDetail(det);
        setVerification(ver);
        setHierarchy(hier);
        setMemorySnapshot(mem);
        setCheckpointsSnapshot(cp);
        setRecoveryRouting(rec);
        return true;
      } catch (err) {
        if (selectedRunIdRef.current === runId && revision.current === token)
          handleRunFetchFailure(runId, err);
        return false;
      }
    },
    [handleRunFetchFailure],
  );

  // Subscribe to SSE stream & catch-up persisted events whenever selectedRunId changes
  useEffect(() => {
    if (sseRef.current) {
      sseRef.current.close();
      sseRef.current = null;
    }
    setSseConnected(false);
    setRunDetail(null);
    setVerification(null);
    setHierarchy(null);
    setMemorySnapshot(null);
    setCheckpointsSnapshot(null);
    setRecoveryRouting(null);
    setProjection(INITIAL_PROJECTION);
    if (!selectedRunId) return;

    saveStoredRunId(typeof window !== 'undefined' ? window.localStorage : null, selectedRunId);

    let cancelled = false;

    let refreshTimer: number | undefined;
    const scheduleSnapshot = () => {
      window.clearTimeout(refreshTimer);
      refreshTimer = window.setTimeout(() => {
        if (!cancelled) {
          void refreshRunAuthoritativeState(selectedRunId);
          api
            .listRuns()
            .then((list) => {
              if (!cancelled) setRuns(list);
            })
            .catch(() => {});
        }
      }, 120);
    };
    const pendingEvents: LogEntryEvent[] = [];
    let flushTimer: number | undefined;
    const connect = async () => {
      const loaded = await refreshRunAuthoritativeState(selectedRunId);
      if (cancelled || !loaded) return;
      const evResp = await api.getRunEvents(selectedRunId, 0);
      if (cancelled) return;
      setProjection((prev) => reduceRunEvents(prev, evResp.events));
      const lastSeq = evResp.events.length ? evResp.events[evResp.events.length - 1].seq : 0;

      if (
        ['task_completed', 'task_failed', 'task_blocked', 'task_cancelled', 'budget_exceeded'].includes(
          evResp.events.at(-1)?.event_type || '',
        )
      ) {
        if (
          ['running', 'queued'].includes(
            runsRef.current.find((x) => x.run_id === selectedRunId)?.run_status || '',
          )
        ) {
          void refreshRunAuthoritativeState(selectedRunId);
          api
            .listRuns()
            .then(setRuns)
            .catch(() => {});
        }
        return;
      }
      if (
        !['queued', 'running'].includes(
          runsRef.current.find((x) => x.run_id === selectedRunId)?.run_status ?? 'running',
        )
      )
        return;
      const src = new EventSource(
        `/api/v1/runs/${encodeURIComponent(selectedRunId)}/stream?after_seq=${lastSeq}`,
      );
      sseRef.current = src;
      src.onopen = () => setSseConnected(true);
      src.onerror = () => setSseConnected(false);

      const handleEvent = (raw: MessageEvent) => {
        try {
          const parsed = JSON.parse(raw.data) as LogEntryEvent;
          pendingEvents.push(parsed);
          if (flushTimer === undefined)
            flushTimer = window.setTimeout(() => {
              flushTimer = undefined;
              const batch = pendingEvents.splice(0);
              if (!cancelled) setProjection((prev) => reduceRunEvents(prev, batch));
            }, 32);
          if (
            [
              'plan_created',
              'milestone_plan_created',
              'milestone_refined',
              'checkpoint_saved',
              'checkpoint_restored',
              'human_intervention_requested',
              'human_decision_recorded',
              'contract_revised',
              'execution_reported',
              'verification_completed',
              'replan_applied',
              'goal_verification_completed',
              'task_completed',
              'task_blocked',
              'task_cancelled',
              'budget_exceeded',
              'task_failed',
            ].includes(parsed.event_type)
          ) {
            scheduleSnapshot();
          }
          if (
            ['task_completed', 'task_blocked', 'task_cancelled', 'budget_exceeded', 'task_failed'].includes(
              parsed.event_type,
            )
          ) {
            src.close();
            setSseConnected(false);
          }
        } catch {
          // ignore non-JSON heartbeat
        }
      };

      const knownTypes = [
        'repository_index',
        'candidate_published',
        'repair_attempt',
        'repair_revision',
        'repository_check',
        'journal_reconciled_verified',
        'human_approval_required',
        'task_initialized',
        'planning_started',
        'plan_created',
        'milestone_plan_created',
        'milestone_refined',
        'subtask_started',
        'parallel_batch_started',
        'parallel_batch_completed',
        'tool_call_started',
        'tool_call_completed',
        'artifact_created',
        'execution_reported',
        'verification_started',
        'verification_completed',
        'policy_decision',
        'adaptive_recovery_decision',
        'subtask_queued_for_retry',
        'replanning_started',
        'verified_progress_preserved',
        'replan_applied',
        'checkpoint_saved',
        'task_resuming',
        'checkpoint_restored',
        'memory_promoted',
        'memory_invalidated',
        'experience_recorded',
        'human_intervention_requested',
        'human_decision_recorded',
        'contract_revised',
        'goal_verification_started',
        'goal_verification_completed',
        'task_completed',
        'task_blocked',
        'task_cancelled',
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
      window.clearTimeout(refreshTimer);
      window.clearTimeout(flushTimer);
      cancelled = true;
      if (sseRef.current) {
        sseRef.current.close();
        sseRef.current = null;
      }
    };
  }, [selectedRunId, refreshRunAuthoritativeState, handleRunFetchFailure, cycle]);

  const handleRunStarted = (created: RunSummary) => {
    setRuns((prev) => [created, ...prev.filter((r) => r.run_id !== created.run_id)]);
    jumpTo(undefined);
    setSelectedRunId(created.run_id);
    navigateTo(created.domain === 'repository_maintenance_v1' ? 'repository' : 'world');
    pushToast('success', 'Workflow Started', `${created.run_id} (${created.domain})`);
  };

  const executeResumeRun = async () => {
    if (!selectedRunId) return;
    try {
      await api.resumeRun(selectedRunId);
      await refreshRunAuthoritativeState(selectedRunId);
      reload();
      const updated = await api.listRuns();
      setRuns(updated);
      pushToast('success', 'Resume request processed');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to resume run';
      setApiError(msg);
      pushToast('error', 'Resume Failed', msg);
    }
  };

  const executeCancelRun = async () => {
    if (!selectedRunId) return;
    try {
      await api.cancelRun(selectedRunId);
      await refreshRunAuthoritativeState(selectedRunId);
      reload();
      const updated = await api.listRuns();
      setRuns(updated);
      pushToast('warning', 'Cancellation requested', 'Wait for the worker to confirm its terminal status.');
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to cancel run';
      setApiError(msg);
      pushToast('error', 'Cancel Failed', msg);
    }
  };

  const handleSubmitIntervention = async (payload: {
    intervention_id: string;
    decision: 'approve' | 'reject' | 'clarify' | 'cancel';
    response_text?: string;
  }) => {
    if (!selectedRunId) return;
    try {
      await api.submitIntervention(selectedRunId, payload);
      await refreshRunAuthoritativeState(selectedRunId);
      reload();
      const updated = await api.listRuns();
      setRuns(updated);
      pushToast('success', 'Human Decision Recorded', `Decision "${payload.decision}" saved to audit log.`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to submit intervention decision';
      setApiError(msg);
      pushToast('error', 'Intervention Error', msg);
    }
  };

  const [scenario, setScenario] = useState('');
  const [launching, setLaunching] = useState(false);
  const quickLaunchScenario = async (scenarioId: string) => {
    const sc = scenarios.find((s) => s.id === scenarioId);
    if (!sc || launching) return;
    setLaunching(true);
    const fd = new FormData();
    fd.append('domain', sc.domain);
    fd.append('execution_mode', sc.mode);
    fd.append('scenario_id', sc.id);
    fd.append('user_goal', sc.description);
    try {
      const created = await api.createRun(fd);
      setRuns((prev) => [created, ...prev.filter((r) => r.run_id !== created.run_id)]);
      setSelectedRunId(created.run_id);
      if (!presentationMode) setPage('world');
      pushToast('success', 'Scenario Launched', `${sc.name} → ${created.run_id}`);
    } catch (err) {
      const msg = err instanceof Error ? err.message : 'Failed to launch scenario';
      setApiError(msg);
      pushToast('error', 'Launch Failed', msg);
    } finally {
      setLaunching(false);
    }
  };

  const navigateTo = (target: PageId) => {
    window.scrollTo(0, 0);
    jumpTo(undefined);
    setPage(target);
    setInspectorOpen(false);
    if (target !== 'world') setPresentationMode(false);
    setMobileNavOpen(false);
  };

  const handleSelectRunAndOpen = (
    runId: string,
    targetPage?: 'world' | 'workflows' | 'memory' | 'recovery',
  ) => {
    setSelectedRunId(runId);
    if (targetPage) navigateTo(targetPage);
  };

  const activeMeta = runDetail?.meta ?? null;
  const pageHeader = PAGE_TITLES[page];

  const palette = useRef<HTMLDialogElement>(null);
  const [query, setQuery] = useState('');
  const show = () => {
    setQuery('');
    palette.current?.showModal();
  };
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k') {
        e.preventDefault();
        show();
      }
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);
  const commands = [
    { label: 'New Workflow', action: () => navigateTo('new_run') },
    ...NAV_ITEMS.map((n) => ({ label: n.label, action: () => navigateTo(n.id) })),
    ...runs.map((r) => ({
      label: r.user_goal + ' · ' + r.run_id,
      action: () => handleSelectRunAndOpen(r.run_id, 'world'),
    })),
  ].filter((c) => c.label.toLowerCase().includes(query.toLowerCase()));
  const groups: Record<string, string> = {
    overview: 'Workspace',
    memory: 'Intelligence',
    research: 'Research',
    settings: 'System',
  };
  const pending = recoveryRouting?.pending_intervention?.status === 'pending';
  const choose = navigateTo;
  const nav = (
    <aside className={'side ' + (sidebarCollapsed ? 'rail ' : '') + (mobileNavOpen ? 'visible-nav' : '')}>
      <div className="brand">
        <svg width="34" height="36" viewBox="0 0 34 36" fill="currentColor">
          <path d="M1 25 14 3h6L7 25zM10 25 22 5l11 20h-7l-4-8-5 8zM8 28h25l-3 5H5z" />
        </svg>
        <div>
          <strong>AAFLHT</strong>
          <small>Agent World 4.0</small>
        </div>
      </div>
      <button className="btn primary" title="New Workflow" onClick={() => choose('new_run')}>
        <Plus />
        <span>New Workflow</span>
      </button>
      <nav>
        {NAV_ITEMS.map((n) => (
          <React.Fragment key={n.id}>
            {groups[n.id] && <small className="kicker">{groups[n.id]}</small>}
            <button
              title={n.label}
              aria-current={page === n.id ? 'page' : undefined}
              onClick={() => choose(n.id)}
            >
              <n.icon />
              <span>{n.label}</span>
              {pending && n.id === 'recovery' && <i className="warn" />}
            </button>
          </React.Fragment>
        ))}
      </nav>
      <button
        className="machine"
        onClick={() => choose('settings')}
        title={modelStatus?.configured_model || 'Model status'}
      >
        <Cpu />
        <div>
          {modelStatus?.configured_model || 'Local model'}
          <small>
            <i className={modelStatus?.model_available ? 'good' : 'warn'} />
            {modelStatus?.model_available ? 'Available' : modelStatus ? 'Unavailable' : 'Unknown'}
          </small>
        </div>
      </button>
    </aside>
  );
  const ready = runDetail?.meta.run_id === selectedRunId;
  return (
    <div className={'shell ' + (presentationMode ? 'present' : '')}>
      {!presentationMode && nav}
      {mobileNavOpen && (
        <button className="shade" aria-label="Close navigation" onClick={() => setMobileNavOpen(false)} />
      )}
      <dialog
        ref={palette}
        onClick={(e) => {
          if (e.target === palette.current) palette.current.close();
        }}
        onKeyDown={(e) => {
          if (['ArrowUp', 'ArrowDown'].includes(e.key)) {
            e.preventDefault();
            const els = Array.from(palette.current!.querySelectorAll<HTMLElement>('input,button'));
            els[
              (els.indexOf(document.activeElement as HTMLElement) +
                (e.key === 'ArrowUp' ? -1 : 1) +
                els.length) %
                els.length
            ].focus();
          }
        }}
      >
        <div className="stack">
          <input
            autoFocus
            className="field"
            placeholder="Find a page or run…"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && commands.length) {
                commands[0].action();
                palette.current?.close();
              }
            }}
          />
          {!commands.length && 'No matches'}
          {commands.map((c, i) => (
            <button
              className="row"
              key={i}
              onClick={() => {
                c.action();
                palette.current?.close();
              }}
            >
              {c.label}
              <ArrowUpRight />
            </button>
          ))}
        </div>
      </dialog>
      <div className="min-w-0 grow">
        <header className="top">
          {!presentationMode && (
            <>
              <button
                className="btn flat desktop"
                title="Toggle sidebar"
                onClick={() => setSidebarCollapsed(!sidebarCollapsed)}
              >
                <PanelLeft />
              </button>
              <button className="btn flat mobile" title="Menu" onClick={() => setMobileNavOpen(true)}>
                <Menu />
              </button>
            </>
          )}
          {!['research', 'settings', 'new_run'].includes(page) && runs.length > 0 ? (
            <>
              <select
                className="runPick"
                title={activeMeta?.user_goal}
                aria-label="Active Run"
                value={selectedRunId ?? ''}
                onChange={(e) => {
                  jumpTo(undefined);
                  setSelectedRunId(e.target.value);
                }}
              >
                {!selectedRunId && <option value="">Select workflow</option>}
                {runs.map((r) => (
                  <option key={r.run_id} value={r.run_id}>
                    {title(r)} · {date(r.created_at)} · {r.run_id.slice(-5)}
                  </option>
                ))}
              </select>
              {ready && activeMeta && <span className="desktop small">{mode(activeMeta)}</span>}
            </>
          ) : (
            <span className="small desktop">Autonomous Intelligence Workspace</span>
          )}
          <div className="grow" />
          <button className="btn flat" title="Command palette" onClick={show}>
            <Search />
            <kbd className="desktop">Ctrl K</kbd>
          </button>
          <button
            className="btn flat desktop"
            title="Refresh"
            onClick={() => {
              refreshBootstrap();
              reload();
            }}
          >
            <RefreshCw className={loadingBootstrap ? 'animate-spin' : ''} />
          </button>
          <button
            className={'btn flat ' + (pending ? 'warn' : '')}
            title={pending ? 'Action required' : 'Interventions'}
            onClick={() =>
              pending
                ? choose('recovery')
                : pushToast(
                    'info',
                    recoveryRouting ? 'No pending requests for this run' : 'No intervention data',
                  )
            }
          >
            <Bell />
            {pending && <i />}
          </button>
          <button
            className="btn flat"
            title="Presentation mode"
            onClick={() => {
              if (!presentationMode) choose('world');
              setPresentationMode(!presentationMode);
            }}
          >
            {presentationMode ? (
              <>
                <X />
                Exit
              </>
            ) : (
              <Presentation />
            )}
          </button>
        </header>
        {/* Backend Error / Disconnection Banner */}
        {apiError && (
          <div
            role="alert"
            className="mx-3 sm:mx-5 mt-3 rounded-xl border border-red-500/40 bg-red-500/10 px-4 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs text-red-300"
          >
            <div className="flex items-center gap-2 min-w-0">
              <ShieldAlert className="w-4 h-4 shrink-0 text-red-400" />
              <span className="truncate">
                Backend communication issue: <span className="font-mono">{apiError}</span>
              </span>
            </div>
            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() => {
                  refreshBootstrap();
                  reload();
                }}
                className="px-2.5 py-1 rounded-md border border-red-500/40 bg-surface hover:bg-elevated text-[11px] font-semibold text-primary"
              >
                Retry Connection
              </button>
              <button
                type="button"
                onClick={() => setApiError(null)}
                aria-label="Dismiss error banner"
                className="p-1 rounded hover:bg-red-500/20 text-red-300"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>
        )}

        {/* Main Workspace Surface */}
        <main id="main-content" key={page}>
          <div className="row heading">
            <h1>{pageHeader.title}</h1>
            {page === 'world' && (
              <div className="line">
                <select
                  className="field"
                  aria-label="Choose scenario"
                  title={scenarios.find((s) => s.id === scenario)?.name}
                  value={scenario}
                  onChange={(e) => setScenario(e.target.value)}
                >
                  <option value="" disabled>
                    Choose scenario
                  </option>
                  {scenarios.map((s) => (
                    <option key={s.id} value={s.id}>
                      {s.name}
                    </option>
                  ))}
                </select>
                {scenario && (
                  <button
                    className="btn primary"
                    disabled={launching}
                    onClick={() => quickLaunchScenario(scenario)}
                  >
                    Launch
                  </button>
                )}
                <button className="btn" onClick={() => setInspectorOpen(!inspectorOpen)}>
                  <TerminalSquare />
                  {inspectorOpen ? 'Close snapshot' : 'Run snapshot'}
                </button>
              </div>
            )}
          </div>
          {!selectedRunId || ready || ['research', 'settings', 'new_run', 'runs'].includes(page) ? (
            <>
              {page === 'repository' && <RepositoryStudio key={selectedRunId ?? 'empty'}
                run={activeMeta} events={projection.events} onStart={handleRunStarted}
                ready={!!modelStatus?.model_available} onWorld={() => choose('world')} />}
              {page === 'overview' && (
                <CommandCentreView
                  runs={runs}
                  activeRun={runDetail}
                  recovery={recoveryRouting}
                  modelStatus={modelStatus}
                  capabilities={capabilities}
                  events={projection.events}
                  verification={verification}
                  onSelectRun={handleSelectRunAndOpen}
                  onNewTask={() => navigateTo('new_run')}
                  onNavigate={(target) => navigateTo(target)}
                />
              )}

              {page === 'world' && (
                <div className="space-y-3">
                  <Suspense fallback={<div className="panel">Preparing laboratory…</div>}>
                    <AgentWorldCanvas
                      initial={jump?.run === selectedRunId ? jump.event : undefined}
                      key={selectedRunId}
                      events={projection.events}
                      present={presentationMode}
                      setPresent={setPresentationMode}
                      checkpoints={checkpointsSnapshot?.checkpoints}
                      runId={selectedRunId ?? ''}
                      status={activeMeta?.run_status}
                      connected={sseConnected}
                      reduced={motion}
                      onSelectStation={setSelectedStation}
                      onRecovery={() => choose('recovery')}
                      onNew={() => choose('new_run')}
                    />
                  </Suspense>
                  {presentationMode && runDetail && (
                    <PresentationView
                      runDetail={runDetail}
                      verification={verification}
                      projection={projection}
                      onOpen={choose}
                    />
                  )}
                  {inspectorOpen && (
                    <>
                      <button
                        className="shade"
                        aria-label="Close snapshot"
                        onClick={() => setInspectorOpen(false)}
                      />
                      <div className="drawer stack">
                        <div className="row">
                          <h2>Latest backend snapshot</h2>
                          <button className="btn" title="Close" onClick={() => setInspectorOpen(false)}>
                            <X />
                          </button>
                        </div>
                        <p>Includes all recorded events, independent of replay position.</p>
                        <EngineeringInspector
                          key={selectedRunId}
                          runDetail={runDetail}
                          verification={verification}
                          projection={projection}
                          selectedStation={selectedStation}
                          hierarchy={hierarchy}
                          memory={memorySnapshot}
                          checkpoints={checkpointsSnapshot}
                          recovery={recoveryRouting}
                          onCancelRun={() => setConfirmState({ open: true, action: 'cancel' })}
                          onSubmitIntervention={handleSubmitIntervention}
                        />
                      </div>
                    </>
                  )}
                </div>
              )}
              {page === 'workflows' && (
                <WorkflowStudioView
                  key={selectedRunId}
                  runDetail={runDetail}
                  hierarchy={hierarchy}
                  verification={verification}
                  projection={projection}
                  onNewTask={() => navigateTo('new_run')}
                />
              )}

              {page === 'memory' && (
                <MemoryExplorerView
                  key={selectedRunId}
                  checkpoints={checkpointsSnapshot}
                  alternative={memoryRun}
                  onSwitch={setSelectedRunId}
                  runDetail={runDetail}
                  memory={memorySnapshot}
                  verification={verification}
                  onNewTask={() => navigateTo('new_run')}
                />
              )}

              {page === 'recovery' && (
                <RecoveryCentreView
                  replay={(n) => {
                    navigateTo('world');
                    jumpTo({ run: selectedRunId, event: n });
                  }}
                  key={selectedRunId}
                  alternative={memoryRun}
                  onSwitch={setSelectedRunId}
                  runDetail={runDetail}
                  checkpoints={checkpointsSnapshot}
                  recovery={recoveryRouting}
                  projection={projection}
                  onRequestResume={() => setConfirmState({ open: true, action: 'resume' })}
                  onRequestCancel={() => setConfirmState({ open: true, action: 'cancel' })}
                  onSubmitIntervention={handleSubmitIntervention}
                  onNewTask={() => navigateTo('new_run')}
                />
              )}

              {page === 'research' && (
                <><SoftwareResearch/><ResearchAnalyticsView
                  benchmarks={benchmarks}
                  phase2Benchmarks={phase2Benchmarks}
                  onNotify={(title, detail) => pushToast('info', title, detail)}
                /></>
              )}

              {page === 'runs' && (
                <RunHistoryView
                  runs={runs}
                  selectedRunId={selectedRunId}
                  runDetail={runDetail}
                  verification={verification}
                  checkpoints={checkpointsSnapshot}
                  onSelectRun={(id) => setSelectedRunId(id)}
                  onOpenRunIn={(id, target) => handleSelectRunAndOpen(id, target)}
                  onNewTask={() => navigateTo('new_run')}
                />
              )}

              {page === 'settings' && (
                <SettingsView
                  reduced={motion}
                  setReduced={setMotion}
                  domains={domains}
                  health={health}
                  modelStatus={modelStatus}
                  capabilities={capabilities}
                  theme={theme}
                  onChangeTheme={setTheme}
                  onRefresh={() => {
                    refreshBootstrap();
                    pushToast(
                      'info',
                      'Diagnostics Refreshed',
                      'Queried live FastAPI health, Ollama & sandbox status.',
                    );
                  }}
                />
              )}

              {page === 'new_run' && (
                <><button className="btn primary mb-4" onClick={()=>choose('repository')}><FolderGit2/> Repair a Python repository</button><NewRunPanel
                  domains={domains}
                  scenarios={scenarios}
                  modelStatus={modelStatus}
                  onRunStarted={handleRunStarted}
                /></>
              )}
            </>
          ) : (
            <p>{apiError ? 'Workflow unavailable' : 'Loading workflow…'}</p>
          )}
        </main>
      </div>

      {/* Confirmation Dialog for Destructive / State-Changing Controls */}
      <ConfirmDialog
        open={confirmState.open}
        title={
          confirmState.action === 'cancel'
            ? 'Cancel Active Workflow?'
            : 'Resume Workflow from Latest Checkpoint?'
        }
        description={
          confirmState.action === 'cancel'
            ? `This will signal the backend to stop run ${selectedRunId ?? ''} and persist a terminal cancelled state.`
            : `The backend will validate saved state and use checkpoint fallback if needed for ${selectedRunId}.`
        }
        confirmLabel={confirmState.action === 'cancel' ? 'Confirm Cancel' : 'Confirm Resume'}
        tone={confirmState.action === 'cancel' ? 'danger' : 'primary'}
        onCancel={() => setConfirmState({ open: false, action: null })}
        onConfirm={() => {
          const act = confirmState.action;
          setConfirmState({ open: false, action: null });
          if (act === 'cancel') executeCancelRun();
          else if (act === 'resume') executeResumeRun();
        }}
      />

      {/* Live Toast Notifications */}
      <ToastContainer toasts={toasts} onDismiss={dismissToast} />
    </div>
  );
};

export default App;
