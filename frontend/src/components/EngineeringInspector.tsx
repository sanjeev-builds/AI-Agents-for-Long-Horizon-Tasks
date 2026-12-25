import React, { useMemo, useState } from 'react';
import {
  CheckCircle2,
  Cpu,
  Database,
  Download,
  FileCode2,
  GitBranch,
  History,
  Info,
  Lock,
  Play,
  ShieldAlert,
  ShieldCheck,
  Square,
  Terminal,
  Wrench,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import { STATIONS } from '../game/stations';
import type { DerivedRunProjection } from '../state/eventReducer';
import type {
  ArtifactItem,
  CheckpointsSnapshotResponse,
  HierarchyResponse,
  LogEntryEvent,
  MemorySnapshotResponse,
  RecoveryAndRoutingResponse,
  RunDetailResponse,
  VerificationReportResponse,
  WorkstationId,
} from '../types';
import { StatusBadge } from './ui/Primitives';

interface Props {
  runDetail: RunDetailResponse | null;
  verification: VerificationReportResponse | null;
  projection: DerivedRunProjection;
  selectedStation: WorkstationId;
  hierarchy?: HierarchyResponse | null;
  memory?: MemorySnapshotResponse | null;
  checkpoints?: CheckpointsSnapshotResponse | null;
  recovery?: RecoveryAndRoutingResponse | null;
  onResumeRun?: () => void;
  onCancelRun?: () => void;
  onSubmitIntervention?: (payload: {
    intervention_id: string;
    decision: 'approve' | 'reject' | 'clarify' | 'cancel';
    response_text?: string;
  }) => void;
}

type InspectorTab =
  | 'overview'
  | 'plan'
  | 'tools'
  | 'verification'
  | 'memory'
  | 'checkpoints'
  | 'recovery'
  | 'routing'
  | 'artifacts'
  | 'timeline';

export const EngineeringInspector: React.FC<Props> = ({
  runDetail,
  verification,
  projection,
  selectedStation,
  hierarchy = null,
  memory = null,
  checkpoints = null,
  recovery = null,
  onResumeRun,
  onCancelRun,
  onSubmitIntervention,
}) => {
  const [tab, setTab] = useState<InspectorTab>('verification');
  const [timelineFilter, setTimelineFilter] = useState<string>('all');
  const [expandedSeq, setExpandedSeq] = useState<number | null>(null);
  const [previewArtifact, setPreviewArtifact] = useState<ArtifactItem | null>(null);
  const [clarifyText, setClarifyText] = useState<string>('');

  const filteredEvents = useMemo(() => {
    if (timelineFilter === 'all') return projection.events;
    return projection.events.filter((e) => {
      const comp = (e.component || '').toLowerCase();
      if (timelineFilter === 'errors') {
        return (
          e.event_type.includes('blocked') ||
          e.event_type.includes('failed') ||
          e.event_type.includes('budget') ||
          (e.event_type === 'verification_completed' && e.payload?.passed === false)
        );
      }
      if (timelineFilter === 'recovery') {
        return (
          comp === 'recovery' ||
          comp === 'policy' ||
          e.event_type.includes('retry') ||
          e.event_type.includes('replan')
        );
      }
      return comp === timelineFilter || e.event_type.includes(timelineFilter);
    });
  }, [projection.events, timelineFilter]);

  const allToolCalls = useMemo(() => {
    const out: Array<{
      subtaskId: string;
      attempt: number;
      toolName: string;
      arguments: Record<string, unknown>;
      output: string;
      succeeded: boolean;
      executedAt: string;
    }> = [];
    for (const req of verification?.requirements ?? []) {
      req.attempt_history.forEach((att, idx) => {
        for (const tc of att.tool_calls) {
          out.push({
            subtaskId: req.subtask_id,
            attempt: idx + 1,
            toolName: tc.tool_name,
            arguments: tc.arguments,
            output: tc.output,
            succeeded: tc.succeeded,
            executedAt: tc.executed_at,
          });
        }
      });
    }
    return out;
  }, [verification]);

  if (!runDetail) {
    return (
      <div className="h-full rounded-xl border border-subtle bg-surface p-6 flex flex-col items-center justify-center text-center">
        <ShieldCheck className="w-8 h-8 text-emerald-400 mb-2 opacity-80" />
        <p className="text-sm font-semibold text-primary">Engineering Inspector 2.0 Ready</p>
        <p className="text-xs text-secondary mt-1 max-w-xs leading-relaxed">
          Launch or select a run to inspect immutable contracts, expected-vs-observed verification checks, sanitized tool calls, memory records, checkpoints, and routing telemetry.
        </p>
      </div>
    );
  }

  const runId = runDetail.meta.run_id;
  const reqs = verification?.requirements ?? [];
  const contract = verification?.acceptance_contract ?? null;
  const goalVer = verification?.goal_verification ?? null;
  const stationMeta = STATIONS[selectedStation];

  const tabs: Array<[InspectorTab, string, React.FC<{ className?: string }>]> = [
    ['overview', 'Overview', Info],
    ['verification', 'Verifier', ShieldCheck],
    ['plan', 'Plan', GitBranch],
    ['tools', `Tools (${allToolCalls.length})`, Wrench],
    ['memory', `Mem (${memory?.count ?? 0})`, Database],
    ['checkpoints', `CP (${checkpoints?.checkpoints.length ?? 0})`, History],
    ['recovery', 'Recovery', ShieldAlert],
    ['routing', 'Routing', Cpu],
    ['artifacts', `Files (${runDetail.artifacts.length})`, FileCode2],
    ['timeline', `Log (${projection.events.length})`, Terminal],
  ];

  return (
    <div className="flex flex-col h-full rounded-xl border border-subtle bg-surface overflow-hidden">
      {/* Clean Wrapped 2-Row Tab Bar (ZERO clipped hidden tabs!) */}
      <div
        role="tablist"
        aria-label="Engineering Inspector sections"
        className="flex flex-wrap items-center gap-1 px-2.5 py-2 border-b border-subtle bg-panel"
      >
        {tabs.map(([id, label, Icon]) => (
          <button
            key={id}
            role="tab"
            aria-selected={tab === id}
            type="button"
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-1 px-2 py-1 rounded-md text-[11px] font-medium transition ${
              tab === id
                ? 'bg-sky-500/15 text-sky-300 border border-sky-500/40'
                : 'text-secondary hover:text-primary hover:bg-elevated border border-transparent'
            }`}
          >
            <Icon className="w-3 h-3 shrink-0" />
            <span>{label}</span>
          </button>
        ))}
      </div>

      {/* Tab Body */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3 text-xs">
        {/* Live Human Oversight Banner */}
        {recovery?.pending_intervention && recovery.pending_intervention.status === 'pending' && (
          <div className="rounded-lg border border-amber-500/50 bg-amber-500/10 p-3 space-y-2">
            <div className="flex items-center gap-1.5 font-semibold text-amber-200">
              <ShieldAlert className="w-4 h-4 text-amber-400" />
              <span>Human Oversight Required ({recovery.pending_intervention.kind})</span>
            </div>
            <p className="text-[11px] text-amber-100/90">{recovery.pending_intervention.prompt}</p>
            {recovery.pending_intervention.proposed_action && (
              <div className="font-mono text-[10px] text-amber-200 bg-canvas px-2 py-1 rounded">
                proposed: {recovery.pending_intervention.proposed_action}
              </div>
            )}
            <input
              type="text"
              value={clarifyText}
              onChange={(e) => setClarifyText(e.target.value)}
              placeholder="Optional clarification or rationale..."
              aria-label="Human oversight response"
              className="w-full rounded bg-canvas border border-subtle px-2 py-1 text-[11px] text-primary"
            />
            {onSubmitIntervention && (
              <div className="flex flex-wrap gap-1.5">
                {(['approve', 'reject', 'clarify', 'cancel'] as const).map((dec) => (
                  <button
                    key={dec}
                    type="button"
                    onClick={() => {
                      onSubmitIntervention({
                        intervention_id: recovery.pending_intervention!.intervention_id,
                        decision: dec,
                        response_text: clarifyText,
                      });
                      setClarifyText('');
                    }}
                    className={`px-2 py-1 rounded text-[10px] font-mono uppercase border ${
                      dec === 'approve'
                        ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300'
                        : dec === 'reject' || dec === 'cancel'
                        ? 'bg-red-500/20 border-red-500/40 text-red-300'
                        : 'bg-sky-500/20 border-sky-500/40 text-sky-300'
                    }`}
                  >
                    {dec}
                  </button>
                ))}
              </div>
            )}
          </div>
        )}

        {tab === 'overview' && (
          <div className="space-y-3">
            <div className="rounded-lg border border-subtle bg-panel p-3 space-y-1.5">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-[11px] font-semibold text-sky-300">{runId}</span>
                <StatusBadge status={runDetail.meta.run_status} />
              </div>
              <p className="text-[11px] text-primary leading-relaxed">{runDetail.meta.user_goal}</p>
              <div className="grid grid-cols-2 gap-1.5 pt-1 font-mono text-[10px] text-secondary">
                <div>domain: {runDetail.meta.domain}</div>
                <div>mode: {runDetail.meta.execution_mode}</div>
                <div>plan: v{runDetail.meta.plan_version}</div>
                <div>contract: v{hierarchy?.contract_version ?? 1}</div>
                <div>tools: {runDetail.meta.total_tool_calls}</div>
                <div>replans: {runDetail.meta.replan_count}</div>
              </div>
            </div>

            <div className="rounded-lg border border-sky-500/30 bg-panel p-3 space-y-1">
              <div className="text-[11px] font-semibold text-sky-300">
                Selected Lab Station: {stationMeta.label}
              </div>
              <p className="text-[11px] text-secondary leading-relaxed">{stationMeta.responsibility}</p>
            </div>

            <div className="space-y-1.5">
              <div className="text-[10px] font-mono uppercase text-muted">Recent Station Events</div>
              {projection.events
                .filter(
                  (e) =>
                    e.component === selectedStation ||
                    selectedStation === 'orchestrator' ||
                    selectedStation === 'audit_log'
                )
                .slice(-6)
                .map((ev) => (
                  <div key={ev.seq} className="rounded border border-subtle bg-panel px-2.5 py-1.5 font-mono text-[10px]">
                    <span className="text-muted mr-1.5">#{ev.seq}</span>
                    <span className="text-primary">{ev.event_type}</span>
                    {ev.subtask_id && <span className="text-sky-300 ml-1.5">[{ev.subtask_id}]</span>}
                  </div>
                ))}
            </div>
          </div>
        )}

        {tab === 'verification' && (
          <>
            <div className="rounded-lg border border-subtle bg-panel p-3">
              <div className="flex items-center justify-between gap-2 mb-2">
                <div className="flex items-center gap-1.5 font-semibold text-primary">
                  <Lock className="w-3.5 h-3.5 text-emerald-400" />
                  <span>Immutable Goal Contract</span>
                </div>
                {goalVer ? (
                  goalVer.verification.passed ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/15 text-emerald-300 border border-emerald-500/40 font-mono text-[10px]">
                      <CheckCircle2 className="w-3 h-3" /> PASSED
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-red-500/15 text-red-300 border border-red-500/40 font-mono text-[10px]">
                      <XCircle className="w-3 h-3" /> FAILED
                    </span>
                  )
                ) : (
                  <span className="px-2 py-0.5 rounded bg-surface text-secondary font-mono text-[10px] border border-subtle">
                    PENDING GATE
                  </span>
                )}
              </div>

              {contract && (
                <div className="grid grid-cols-2 gap-1.5 font-mono text-[10px] text-secondary">
                  <div>kind: <span className="text-primary">{String(contract.kind)}</span></div>
                  <div>output: <span className="text-primary">{String(contract.output_json)}</span></div>
                  <div>source: <span className="text-primary">{String(contract.source_csv ?? contract.source_json ?? '')}</span></div>
                  <div>
                    source_sha:{' '}
                    <span className="text-primary">
                      {contract.source_sha256 ? `${String(contract.source_sha256).slice(0, 12)}…` : 'unbound'}
                    </span>
                  </div>
                </div>
              )}
              {goalVer && (
                <div className="mt-2 pt-2 border-t border-subtle space-y-1 text-[11px] text-secondary">
                  <div>{goalVer.verification.summary}</div>
                  {goalVer.output_sha256 && (
                    <div className="font-mono text-[10px] text-emerald-300 break-all">
                      output_sha256: {goalVer.output_sha256}
                    </div>
                  )}
                </div>
              )}
            </div>

            {reqs.map((req) => (
              <div key={req.subtask_id} className="rounded-lg border border-subtle bg-panel p-3 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <div className="font-semibold text-primary truncate">
                      {req.subtask_id} — {req.title}
                    </div>
                    <div className="font-mono text-[10px] text-muted">
                      req={req.requirement_id ?? 'n/a'} · attempts={req.attempts}
                    </div>
                  </div>
                  <StatusBadge status={req.status} />
                </div>

                {req.verification_history.length > 0 ? (
                  <div className="space-y-2">
                    {req.verification_history.map((ev, idx) => (
                      <div
                        key={idx}
                        className={`rounded border p-2 ${
                          ev.passed
                            ? 'border-emerald-500/30 bg-emerald-500/5'
                            : 'border-red-500/30 bg-red-500/5'
                        }`}
                      >
                        <div className="flex items-center justify-between font-mono text-[10px] mb-1">
                          <span className="text-primary">Attempt #{idx + 1}</span>
                          <span className={ev.passed ? 'text-emerald-300 font-semibold' : 'text-red-300 font-semibold'}>
                            {ev.passed ? 'PASS' : 'REJECTED'}
                          </span>
                        </div>
                        <table className="w-full text-[10px] font-mono">
                          <thead>
                            <tr className="text-muted border-b border-subtle">
                              <th className="text-left py-0.5">Criterion</th>
                              <th className="text-left py-0.5">Observed / Details</th>
                              <th className="text-right py-0.5">Status</th>
                            </tr>
                          </thead>
                          <tbody>
                            {ev.check_results.map((cr, cIdx) => (
                              <tr key={cIdx} className="border-b border-subtle/50 align-top">
                                <td className="py-1 pr-1.5 text-primary">
                                  <div>{cr.check_type}</div>
                                  <div className="text-[9px] text-muted">{cr.target_path}</div>
                                </td>
                                <td className="py-1 pr-1.5 text-secondary font-sans break-words">
                                  {cr.details}
                                </td>
                                <td className={`py-1 text-right font-semibold ${cr.passed ? 'text-emerald-400' : 'text-red-400'}`}>
                                  {cr.passed ? 'PASS' : 'FAIL'}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p className="text-[11px] text-muted italic">No verification checks recorded yet.</p>
                )}
              </div>
            ))}
          </>
        )}

        {tab === 'plan' && (
          <div className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              <MetricMini label="Plan Ver" value={`v${projection.planVersion || runDetail.meta.plan_version}`} accent="text-sky-300" />
              <MetricMini label="Retries" value={String(projection.retryCount)} accent="text-amber-300" />
              <MetricMini label="Replans" value={String(projection.replanCount)} accent="text-violet-300" />
            </div>
            {projection.planHistory.length > 0 ? (
              projection.planHistory.map((ph) => (
                <div
                  key={ph.version}
                  className={`rounded-lg border p-2.5 space-y-1.5 ${
                    ph.isReplan ? 'border-violet-500/40 bg-violet-500/5' : 'border-blue-500/30 bg-blue-500/5'
                  }`}
                >
                  <div className="font-mono text-[11px] font-semibold text-primary">
                    Plan v{ph.version} {ph.isReplan ? '(Selective Replan)' : '(Initial)'}
                  </div>
                  <div className="flex flex-wrap gap-1">
                    {ph.preservedIds.map((pid) => (
                      <span
                        key={`p-${pid}`}
                        className="px-1.5 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300 font-mono text-[10px]"
                      >
                        PRESERVED: {pid}
                      </span>
                    ))}
                    {ph.subtaskIds
                      .filter((s) => !ph.preservedIds.includes(s))
                      .map((sid) => (
                        <span
                          key={`s-${sid}`}
                          className="px-1.5 py-0.5 rounded bg-surface border border-subtle text-primary font-mono text-[10px]"
                        >
                          {ph.isReplan ? 'REVISED: ' : ''}
                          {sid}
                        </span>
                      ))}
                  </div>
                </div>
              ))
            ) : (
              <p className="text-muted italic">No plan history recorded yet.</p>
            )}
          </div>
        )}

        {tab === 'tools' && (
          <div className="space-y-2">
            {allToolCalls.length === 0 ? (
              <p className="text-muted italic">No tool calls recorded for this run yet.</p>
            ) : (
              allToolCalls.map((tc, idx) => (
                <div key={idx} className="rounded-lg border border-subtle bg-panel p-2.5 space-y-1 font-mono text-[10px]">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-violet-300 font-semibold">
                      {tc.toolName} <span className="text-muted font-normal">({tc.subtaskId} #{tc.attempt})</span>
                    </span>
                    <span className={tc.succeeded ? 'text-emerald-400' : 'text-red-400'}>
                      {tc.succeeded ? 'OK' : 'ERROR'}
                    </span>
                  </div>
                  <div className="text-secondary break-all">args: {JSON.stringify(tc.arguments)}</div>
                  <div className="text-muted break-all">out: {tc.output.slice(0, 220)}</div>
                </div>
              ))
            )}
          </div>
        )}

        {tab === 'memory' && (
          <div className="space-y-2">
            {memory && memory.records.length > 0 ? (
              memory.records.map((m) => (
                <div key={m.memory_id} className="rounded-lg border border-subtle bg-panel p-2.5 space-y-1">
                  <div className="flex items-center justify-between gap-1 font-mono text-[10px]">
                    <span className="text-teal-300 font-semibold">
                      {m.category} · {m.trust_level}
                    </span>
                    <span
                      className={`px-1.5 py-0.5 rounded text-[9px] ${
                        m.invalidated
                          ? 'bg-red-500/15 text-red-300'
                          : m.verified
                          ? 'bg-emerald-500/15 text-emerald-300'
                          : 'bg-amber-500/15 text-amber-300'
                      }`}
                    >
                      {m.invalidated ? 'INVALIDATED' : m.verified ? 'VERIFIED' : 'UNTRUSTED'}
                    </span>
                  </div>
                  <div className="text-[11px] text-primary break-words">{m.content.slice(0, 220)}</div>
                  <div className="font-mono text-[9px] text-muted">provenance: {m.provenance}</div>
                </div>
              ))
            ) : (
              <p className="text-muted italic">No persisted SQLite memory records for this run.</p>
            )}
          </div>
        )}

        {tab === 'checkpoints' && (
          <div className="space-y-2.5">
            <div className="flex items-center justify-between rounded-lg border border-subtle bg-panel px-2.5 py-2 font-mono text-[10px]">
              <span className="text-secondary">
                Checkpoints: <strong className="text-sky-300">{checkpoints?.checkpoints.length ?? 0}</strong> · Journal:{' '}
                <strong className="text-violet-300">{checkpoints?.journal.length ?? 0}</strong>
              </span>
              <div className="flex items-center gap-1.5">
                {onResumeRun &&
                  ['blocked', 'budget_exceeded', 'failed', 'paused'].includes(runDetail.meta.run_status) && (
                    <button
                      type="button"
                      onClick={onResumeRun}
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/40 text-emerald-300"
                    >
                      <Play className="w-3 h-3" /> Resume
                    </button>
                  )}
                {onCancelRun && runDetail.meta.run_status === 'running' && (
                  <button
                    type="button"
                    onClick={onCancelRun}
                    className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-red-500/15 border border-red-500/40 text-red-300"
                  >
                    <Square className="w-3 h-3" /> Cancel
                  </button>
                )}
              </div>
            </div>

            {(checkpoints?.checkpoints ?? []).map((cp) => (
              <div key={cp.checkpoint_id} className="rounded-lg border border-subtle bg-panel p-2.5 font-mono text-[10px]">
                <div className="flex justify-between text-primary">
                  <span>seq={cp.seq} · {cp.checkpoint_id}</span>
                  <span className="text-sky-300">v{cp.plan_version}</span>
                </div>
                <div className="text-muted mt-0.5">
                  subtask={cp.active_subtask_id ?? 'none'} · sha={cp.state_sha256.slice(0, 14)}…
                </div>
              </div>
            ))}

            {(checkpoints?.journal ?? []).length > 0 && (
              <div className="space-y-1">
                <div className="text-[10px] font-mono uppercase text-muted">Execution Journal</div>
                {checkpoints!.journal.map((j) => (
                  <div key={j.journal_id} className="rounded border border-subtle bg-panel px-2 py-1.5 font-mono text-[10px] flex justify-between gap-2">
                    <span className="text-secondary truncate">{j.subtask_id} · {j.side_effect_kind}</span>
                    <span className="text-emerald-300 shrink-0">{j.status}</span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {tab === 'recovery' && (
          <div className="space-y-2">
            {recovery && recovery.recovery_decisions.length > 0 ? (
              recovery.recovery_decisions.map((d) => (
                <div key={d.seq} className="rounded-lg border border-subtle bg-panel p-2.5 space-y-1">
                  <div className="flex items-center justify-between font-mono text-[10px]">
                    <span className="text-primary font-semibold">#{d.seq} · {d.action}</span>
                    {d.failure_record && (
                      <span className="text-amber-300">{d.failure_record.category}</span>
                    )}
                  </div>
                  <div className="text-[11px] text-secondary">{d.reason}</div>
                </div>
              ))
            ) : (
              <p className="text-muted italic">No failure recovery decisions triggered in this run.</p>
            )}
          </div>
        )}

        {tab === 'routing' && (
          <div className="space-y-2.5">
            <div className="rounded-lg border border-subtle bg-panel p-3 space-y-1.5">
              <div className="text-xs font-semibold text-primary">Model Router &amp; Token Telemetry</div>
              {recovery?.model_routing?.stats ? (
                <div className="grid grid-cols-2 gap-1.5 font-mono text-[10px] text-secondary">
                  <div>model: <span className="text-primary">{recovery.model_routing.stats.default_model}</span></div>
                  <div>requests: <span className="text-primary">{recovery.model_routing.stats.total_requests}</span></div>
                  <div>tokens: <span className="text-primary">{recovery.model_routing.stats.total_tokens.toLocaleString()}</span></div>
                  <div>fallbacks: <span className="text-primary">{recovery.model_routing.stats.fallbacks}</span></div>
                </div>
              ) : (
                <p className="text-[11px] text-muted italic">No router telemetry recorded for this run.</p>
              )}
            </div>
            <div className="rounded-lg border border-subtle bg-panel p-3 space-y-1.5 font-mono text-[10px] text-secondary">
              <div className="text-xs font-sans font-semibold text-primary">Consumed Run Budget</div>
              <div>rounds: {runDetail.meta.total_rounds}</div>
              <div>tool_calls: {runDetail.meta.total_tool_calls}</div>
              <div>replans: {runDetail.meta.replan_count}</div>
              <div>contract_version: v{recovery?.contract_version ?? 1}</div>
            </div>
          </div>
        )}

        {tab === 'artifacts' && (
          <div className="space-y-2">
            {runDetail.artifacts.map((art) => (
              <div key={art.artifact_id} className="rounded-lg border border-subtle bg-panel p-2.5 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="font-mono font-semibold text-primary break-all">{art.path}</div>
                  <StatusBadge
                    status={
                      art.verified
                        ? 'verified'
                        : art.produced_by_subtask === 'input_dataset'
                        ? 'pending'
                        : 'untrusted'
                    }
                  />
                </div>
                <div className="font-mono text-[10px] text-muted">
                  size={art.size_bytes ?? 0}B · producer={art.produced_by_subtask}
                </div>
                {art.sha256_hash && (
                  <div className="font-mono text-[9px] text-muted break-all">sha256: {art.sha256_hash}</div>
                )}
                <div className="flex items-center gap-2 pt-0.5">
                  {art.preview && (
                    <button
                      type="button"
                      onClick={() =>
                        setPreviewArtifact(previewArtifact?.artifact_id === art.artifact_id ? null : art)
                      }
                      className="px-2 py-1 rounded bg-surface hover:bg-elevated text-primary text-[10px] border border-subtle"
                    >
                      {previewArtifact?.artifact_id === art.artifact_id ? 'Hide Preview' : 'Preview'}
                    </button>
                  )}
                  <a
                    href={api.getArtifactDownloadUrl(runId, art.artifact_id)}
                    download
                    className="inline-flex items-center gap-1 px-2 py-1 rounded bg-emerald-500/15 hover:bg-emerald-500/25 text-emerald-300 border border-emerald-500/40 text-[10px]"
                  >
                    <Download className="w-3 h-3" /> Download
                  </a>
                </div>
                {previewArtifact?.artifact_id === art.artifact_id && art.preview && (
                  <pre className="mt-1.5 p-2 rounded bg-canvas border border-subtle text-[10px] font-mono text-emerald-300 overflow-x-auto max-h-44">
                    {art.preview}
                  </pre>
                )}
              </div>
            ))}
          </div>
        )}

        {tab === 'timeline' && (
          <div className="space-y-2">
            <div className="flex flex-wrap gap-1">
              {['all', 'planner', 'executor', 'verifier', 'recovery', 'state_store', 'errors'].map((f) => (
                <button
                  key={f}
                  type="button"
                  onClick={() => setTimelineFilter(f)}
                  className={`px-2 py-0.5 rounded text-[10px] font-mono border ${
                    timelineFilter === f
                      ? 'bg-sky-500/15 border-sky-400 text-sky-300'
                      : 'bg-panel border-subtle text-secondary hover:text-primary'
                  }`}
                >
                  {f}
                </button>
              ))}
            </div>
            <div className="space-y-1">
              {filteredEvents.map((ev: LogEntryEvent) => (
                <div
                  key={ev.seq}
                  className="rounded border border-subtle bg-panel p-2 cursor-pointer hover:border-strong"
                  onClick={() => setExpandedSeq(expandedSeq === ev.seq ? null : ev.seq)}
                >
                  <div className="flex items-center justify-between font-mono text-[10px]">
                    <span className="text-primary">
                      <span className="text-muted mr-1.5">#{String(ev.seq).padStart(2, '0')}</span>
                      {ev.event_type}
                    </span>
                    <span className="text-muted">{ev.subtask_id ?? ev.component}</span>
                  </div>
                  {expandedSeq === ev.seq && (
                    <pre className="mt-1.5 p-1.5 rounded bg-canvas text-[9px] font-mono text-secondary overflow-x-auto">
                      {JSON.stringify(ev, null, 2)}
                    </pre>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
};

const MetricMini: React.FC<{ label: string; value: string; accent: string }> = ({
  label,
  value,
  accent,
}) => (
  <div className="rounded-lg border border-subtle bg-panel p-2 text-center">
    <div className="text-[10px] text-secondary">{label}</div>
    <div className={`text-sm font-mono font-bold mt-0.5 ${accent}`}>{value}</div>
  </div>
);
