import React, { useMemo, useState } from 'react';
import {
  CheckCircle2,
  Download,
  FileCode2,
  GitBranch,
  History,
  Lock,
  ShieldAlert,
  ShieldCheck,
  Terminal,
  XCircle,
} from 'lucide-react';
import { api } from '../api';
import type { DerivedRunProjection } from '../state/eventReducer';
import type {
  ArtifactItem,
  LogEntryEvent,
  RunDetailResponse,
  VerificationReportResponse,
  WorkstationId,
} from '../types';

interface Props {
  runDetail: RunDetailResponse | null;
  verification: VerificationReportResponse | null;
  projection: DerivedRunProjection;
  selectedStation: WorkstationId;
}

type InspectorTab = 'station' | 'verification' | 'replan' | 'artifacts' | 'timeline';

const STATION_LABELS: Record<WorkstationId, string> = {
  orchestrator: 'Orchestrator Hub',
  planner: 'Planner Room',
  executor: 'Executor Lab',
  verifier: 'Independent Verifier',
  state_store: 'State & Evidence Vault',
  recovery: 'Recovery & Replan Room',
  budget: 'Budget Monitor',
  audit_log: 'Audit Log Terminal',
};

export const EngineeringInspector: React.FC<Props> = ({
  runDetail,
  verification,
  projection,
  selectedStation,
}) => {
  const [tab, setTab] = useState<InspectorTab>('verification');
  const [timelineFilter, setTimelineFilter] = useState<string>('all');
  const [expandedSeq, setExpandedSeq] = useState<number | null>(null);
  const [previewArtifact, setPreviewArtifact] = useState<ArtifactItem | null>(null);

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
        return comp === 'recovery' || comp === 'policy' || e.event_type.includes('retry') || e.event_type.includes('replan');
      }
      return comp === timelineFilter || e.event_type.includes(timelineFilter);
    });
  }, [projection.events, timelineFilter]);

  if (!runDetail) {
    return (
      <div className="h-full rounded-xl border border-[#293548] bg-[#111827] p-5 flex flex-col items-center justify-center text-center text-slate-400">
        <ShieldCheck className="w-8 h-8 text-[#2DD4BF] mb-2 opacity-80" />
        <p className="text-sm font-medium text-slate-200">Engineering Inspector Ready</p>
        <p className="text-xs text-slate-400 mt-1 max-w-xs">
          Launch a run or select an existing run to inspect authoritative contracts, verification evidence, retry history, and SHA-256 artifacts.
        </p>
      </div>
    );
  }

  const runId = runDetail.meta.run_id;
  const reqs = verification?.requirements ?? [];
  const contract = verification?.acceptance_contract ?? null;
  const goalVer = verification?.goal_verification ?? null;

  return (
    <div className="flex flex-col h-full rounded-xl border border-[#293548] bg-[#111827] overflow-hidden">
      {/* Tabs */}
      <div className="flex items-center gap-1 px-2 py-2 border-b border-[#293548] bg-[#172033] overflow-x-auto">
        {(
          [
            ['verification', 'Verifier', ShieldCheck],
            ['replan', 'Plan / Replan', GitBranch],
            ['station', 'Station', History],
            ['artifacts', `Artifacts (${runDetail.artifacts.length})`, FileCode2],
            ['timeline', `Log (${projection.events.length})`, Terminal],
          ] as Array<[InspectorTab, string, React.FC<{ className?: string }>]>
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-md text-xs font-medium whitespace-nowrap transition ${
              tab === id
                ? 'bg-[#0B1020] text-sky-300 border border-sky-500/40'
                : 'text-slate-400 hover:text-slate-200 hover:bg-slate-800/60'
            }`}
          >
            <Icon className="w-3.5 h-3.5" />
            <span>{label}</span>
          </button>
        ))}
      </div>

      {/* Tab Body */}
      <div className="flex-1 overflow-y-auto p-3 space-y-3 text-xs">
        {tab === 'verification' && (
          <>
            {/* Immutable Goal Contract Gate */}
            <div className="rounded-lg border border-[#293548] bg-[#0B1020] p-3">
              <div className="flex items-center justify-between gap-2 mb-2">
                <div className="flex items-center gap-1.5 font-semibold text-slate-200">
                  <Lock className="w-3.5 h-3.5 text-[#34D399]" />
                  <span>Immutable Goal Contract</span>
                </div>
                {goalVer ? (
                  goalVer.verification.passed ? (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 font-mono text-[10px]">
                      <CheckCircle2 className="w-3 h-3" /> PASSED
                    </span>
                  ) : (
                    <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-red-500/20 text-red-300 border border-red-500/40 font-mono text-[10px]">
                      <XCircle className="w-3 h-3" /> FAILED
                    </span>
                  )
                ) : (
                  <span className="px-2 py-0.5 rounded bg-slate-700/60 text-slate-300 font-mono text-[10px]">
                    PENDING GATE
                  </span>
                )}
              </div>

              {contract && (
                <div className="grid grid-cols-2 gap-1.5 font-mono text-[11px] text-slate-300">
                  <div><span className="text-slate-500">kind:</span> {String(contract.kind)}</div>
                  <div><span className="text-slate-500">output:</span> {String(contract.output_json)}</div>
                  <div>
                    <span className="text-slate-500">source:</span>{' '}
                    {String(contract.source_csv ?? contract.source_json ?? '')}
                  </div>
                  <div>
                    <span className="text-slate-500">source_sha:</span>{' '}
                    {contract.source_sha256 ? `${String(contract.source_sha256).slice(0, 12)}...` : 'unbound'}
                  </div>
                </div>
              )}
              {goalVer && (
                <p className="mt-2 text-[11px] text-slate-300 border-t border-[#293548] pt-2">
                  {goalVer.verification.summary}
                </p>
              )}
            </div>

            {/* Per-requirement Verification Evidence + Attempt History */}
            {reqs.map((req) => (
              <div key={req.subtask_id} className="rounded-lg border border-[#293548] bg-[#0B1020] p-3 space-y-2">
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <div className="font-semibold text-slate-100">
                      {req.subtask_id} — {req.title}
                    </div>
                    <div className="font-mono text-[10px] text-slate-500">
                      req_id={req.requirement_id ?? 'n/a'} · attempts={req.attempts}
                      {req.depends_on.length > 0 ? ` · depends_on=[${req.depends_on.join(', ')}]` : ''}
                    </div>
                  </div>
                  <StatusPill status={req.status} />
                </div>

                {/* Attempt-by-attempt verification history (B08) */}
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
                          <span className="text-slate-300">Attempt #{idx + 1} Verification</span>
                          <span className={ev.passed ? 'text-emerald-300' : 'text-red-300'}>
                            {ev.passed ? 'PASS' : 'REJECTED'}
                          </span>
                        </div>
                        <table className="w-full text-[10px] font-mono">
                          <thead>
                            <tr className="text-slate-500 border-b border-slate-800">
                              <th className="text-left py-0.5">Check</th>
                              <th className="text-left py-0.5">Target</th>
                              <th className="text-right py-0.5">Result</th>
                            </tr>
                          </thead>
                          <tbody>
                            {ev.check_results.map((cr, cIdx) => (
                              <tr key={cIdx} className="border-b border-slate-800/50 align-top">
                                <td className="py-1 pr-1 text-slate-300">{cr.check_type}</td>
                                <td className="py-1 pr-1 text-slate-400 break-all">
                                  {cr.target_path}
                                  <div className="text-[9px] text-slate-500 font-sans mt-0.5">{cr.details}</div>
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
                  <p className="text-[11px] text-slate-500 italic">No verification checks recorded yet.</p>
                )}

                {req.attempt_history.length > 0 && (
                  <div className="border-t border-slate-800 pt-1.5 space-y-1">
                    <div className="text-[10px] font-mono uppercase text-slate-500">Executor Tool History</div>
                    {req.attempt_history.map((att, aIdx) => (
                      <div key={aIdx} className="text-[10px] font-mono text-slate-300 bg-[#111827] px-2 py-1 rounded">
                        <span className="text-amber-300">Attempt {aIdx + 1}:</span> claimed_success={String(att.claimed_success)} · tools=[
                        {att.tool_calls.map((t) => `${t.tool_name}(${t.succeeded ? 'ok' : 'err'})`).join(', ') || 'none'}]
                      </div>
                    ))}
                  </div>
                )}
              </div>
            ))}
          </>
        )}

        {tab === 'replan' && (
          <div className="space-y-3">
            <div className="grid grid-cols-3 gap-2">
              <MetricMini label="Plan Version" value={`v${projection.planVersion || runDetail.meta.plan_version}`} accent="text-sky-300" />
              <MetricMini label="Local Retries" value={String(projection.retryCount)} accent="text-amber-300" />
              <MetricMini label="Selective Replans" value={String(projection.replanCount)} accent="text-violet-300" />
            </div>

            <div className="rounded-lg border border-[#293548] bg-[#0B1020] p-3">
              <div className="text-xs font-semibold text-slate-200 mb-1">Retry vs. Selective Replanning</div>
              <p className="text-[11px] text-slate-400 leading-relaxed">
                <span className="text-amber-300 font-medium">Retry</span> repeats the same subtask with verifier feedback while keeping the plan version unchanged.{' '}
                <span className="text-violet-300 font-medium">Selective Replanning</span> increments plan version, preserves verified <code className="text-emerald-300">COMPLETED</code> requirements (and deduplicates by stable <code className="text-emerald-300">requirement_id</code>), and revises only incomplete work.
              </p>
            </div>

            {projection.planHistory.length > 0 ? (
              <div className="space-y-2">
                {projection.planHistory.map((ph) => (
                  <div
                    key={ph.version}
                    className={`rounded-lg border p-3 ${
                      ph.isReplan ? 'border-violet-500/40 bg-violet-500/5' : 'border-sky-500/30 bg-sky-500/5'
                    }`}
                  >
                    <div className="flex items-center justify-between mb-1.5">
                      <span className="font-mono font-semibold text-slate-100">
                        Plan Version {ph.version} {ph.isReplan ? '(Selective Replan)' : '(Initial Plan)'}
                      </span>
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {ph.preservedIds.map((pid) => (
                        <span
                          key={`pres-${pid}`}
                          className="px-2 py-0.5 rounded bg-emerald-500/20 border border-emerald-500/40 text-emerald-300 font-mono text-[10px]"
                        >
                          PRESERVED: {pid}
                        </span>
                      ))}
                      {ph.subtaskIds
                        .filter((sid) => !ph.preservedIds.includes(sid))
                        .map((sid) => (
                          <span
                            key={`sub-${sid}`}
                            className="px-2 py-0.5 rounded bg-slate-800 border border-slate-700 text-slate-200 font-mono text-[10px]"
                          >
                            {ph.isReplan ? 'REVISED: ' : ''}
                            {sid}
                          </span>
                        ))}
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <p className="text-slate-500 italic">No plan history recorded yet.</p>
            )}
          </div>
        )}

        {tab === 'station' && (
          <div className="space-y-3">
            <div className="rounded-lg border border-sky-500/30 bg-[#0B1020] p-3">
              <div className="text-xs font-semibold text-sky-300 mb-1">
                Selected Workstation: {STATION_LABELS[selectedStation]}
              </div>
              <p className="text-[11px] text-slate-400">
                Showing live authoritative events and state owned by <code className="text-slate-200">{selectedStation}</code>.
              </p>
            </div>
            <div className="space-y-1.5">
              {projection.events
                .filter(
                  (e) =>
                    e.component === selectedStation ||
                    (selectedStation === 'recovery' && (e.component === 'policy' || e.event_type.includes('replan') || e.event_type.includes('retry'))) ||
                    selectedStation === 'audit_log' ||
                    selectedStation === 'orchestrator'
                )
                .slice(-12)
                .map((ev) => (
                  <div key={ev.seq} className="rounded border border-[#293548] bg-[#0B1020] p-2 font-mono text-[10px]">
                    <div className="flex justify-between text-slate-300">
                      <span>#{ev.seq} {ev.event_type}</span>
                      <span className="text-slate-500">{ev.subtask_id ?? ev.component}</span>
                    </div>
                    <pre className="mt-1 text-[9px] text-slate-400 overflow-x-auto whitespace-pre-wrap">
                      {JSON.stringify(ev.payload, null, 2).slice(0, 420)}
                    </pre>
                  </div>
                ))}
            </div>
          </div>
        )}

        {tab === 'artifacts' && (
          <div className="space-y-2">
            {runDetail.artifacts.map((art) => (
              <div key={art.artifact_id} className="rounded-lg border border-[#293548] bg-[#0B1020] p-3 space-y-1.5">
                <div className="flex items-center justify-between gap-2">
                  <div className="font-mono font-semibold text-slate-100 break-all">{art.path}</div>
                  {art.verified ? (
                    <span className="px-2 py-0.5 rounded bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 font-mono text-[10px]">
                      VERIFIED
                    </span>
                  ) : art.produced_by_subtask === 'input_dataset' ? (
                    <span className="px-2 py-0.5 rounded bg-sky-500/20 text-sky-300 border border-sky-500/40 font-mono text-[10px]">
                      PINNED INPUT
                    </span>
                  ) : (
                    <span className="px-2 py-0.5 rounded bg-amber-500/20 text-amber-300 border border-amber-500/40 font-mono text-[10px]">
                      UNTRUSTED
                    </span>
                  )}
                </div>
                <div className="font-mono text-[10px] text-slate-400">
                  size={art.size_bytes ?? 0}B · producer={art.produced_by_subtask}
                  {art.is_contract_output ? ' · CONTRACT OUTPUT' : ''}
                </div>
                {art.sha256_hash && (
                  <div className="font-mono text-[9px] text-slate-500 break-all">
                    sha256: {art.sha256_hash}
                  </div>
                )}
                <div className="flex items-center gap-2 pt-1">
                  {art.preview && (
                    <button
                      type="button"
                      onClick={() => setPreviewArtifact(previewArtifact?.artifact_id === art.artifact_id ? null : art)}
                      className="px-2 py-1 rounded bg-[#172033] hover:bg-slate-700 text-slate-200 text-[10px] border border-[#293548]"
                    >
                      {previewArtifact?.artifact_id === art.artifact_id ? 'Hide Preview' : 'Preview'}
                    </button>
                  )}
                  <a
                    href={api.getArtifactDownloadUrl(runId, art.artifact_id)}
                    download
                    className="inline-flex items-center gap-1 px-2 py-1 rounded bg-emerald-600/20 hover:bg-emerald-600/30 text-emerald-300 border border-emerald-500/40 text-[10px]"
                  >
                    <Download className="w-3 h-3" /> Download
                  </a>
                </div>
                {previewArtifact?.artifact_id === art.artifact_id && art.preview && (
                  <pre className="mt-2 p-2 rounded bg-[#070B16] border border-slate-800 text-[10px] font-mono text-emerald-200 overflow-x-auto max-h-48">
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
                      ? 'bg-sky-500/20 border-sky-400 text-sky-300'
                      : 'bg-[#0B1020] border-[#293548] text-slate-400 hover:text-slate-200'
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
                  className="rounded border border-[#293548] bg-[#0B1020] p-2 cursor-pointer hover:border-slate-600"
                  onClick={() => setExpandedSeq(expandedSeq === ev.seq ? null : ev.seq)}
                >
                  <div className="flex items-center justify-between font-mono text-[10px]">
                    <span className="text-slate-200">
                      <span className="text-slate-500 mr-1.5">#{String(ev.seq).padStart(2, '0')}</span>
                      {ev.event_type}
                    </span>
                    <span className="text-slate-500">{ev.subtask_id ?? ev.component}</span>
                  </div>
                  {expandedSeq === ev.seq && (
                    <pre className="mt-1.5 p-1.5 rounded bg-[#070B16] text-[9px] font-mono text-slate-300 overflow-x-auto">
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

const StatusPill: React.FC<{ status: string }> = ({ status }) => {
  const styles: Record<string, string> = {
    completed: 'bg-emerald-500/20 text-emerald-300 border-emerald-500/40',
    untrusted: 'bg-amber-500/20 text-amber-300 border-amber-500/40',
    blocked: 'bg-red-500/20 text-red-300 border-red-500/40',
    pending: 'bg-slate-700/50 text-slate-300 border-slate-600',
  };
  return (
    <span className={`px-2 py-0.5 rounded border font-mono text-[10px] uppercase ${styles[status] ?? styles.pending}`}>
      {status}
    </span>
  );
};

const MetricMini: React.FC<{ label: string; value: string; accent: string }> = ({ label, value, accent }) => (
  <div className="rounded-lg border border-[#293548] bg-[#0B1020] p-2 text-center">
    <div className="text-[10px] text-slate-500">{label}</div>
    <div className={`text-sm font-mono font-bold mt-0.5 ${accent}`}>{value}</div>
  </div>
);
