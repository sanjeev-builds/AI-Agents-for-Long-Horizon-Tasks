import { usePages } from './Pager';
import { Restore } from './Lineage';
import {
  Activity,
  AlertTriangle,
  ArchiveRestore,
  Database,
  GitBranch,
  Play,
  ShieldCheck,
  Undo2,
} from 'lucide-react';
import { useState } from 'react';
import type { DerivedRunProjection } from '../state/eventReducer';
import type { CheckpointsSnapshotResponse, RecoveryAndRoutingResponse, RunDetailResponse } from '../types';
import { CopyId, date, Empty, human, Raw, Status } from './common';

interface Props {
  replay: (n: number) => void;
  runDetail: RunDetailResponse | null;
  checkpoints: CheckpointsSnapshotResponse | null;
  recovery: RecoveryAndRoutingResponse | null;
  projection: DerivedRunProjection;
  onRequestResume: () => void;
  onRequestCancel: () => void;
  onSubmitIntervention: (payload: {
    intervention_id: string;
    decision: 'approve' | 'reject' | 'clarify' | 'cancel';
    response_text?: string;
  }) => void;
  onNewTask: () => void;
  alternative?: import('../types').RunSummary;
  onSwitch: (id: string) => void;
}
export function RecoveryCentreView({
  replay,
  runDetail,
  checkpoints,
  recovery,
  projection,
  onRequestResume,
  onRequestCancel,
  onSubmitIntervention,
  onNewTask,
  alternative,
  onSwitch,
}: Props) {
  const [index, pick] = useState(-1),
    [text, set] = useState('');

  const r = runDetail?.meta,
    cp = checkpoints?.checkpoints ?? [],
    journal = checkpoints?.journal ?? [],
    request = recovery?.pending_intervention;
  const current = index < 0 ? cp.length - 1 : index,
    point = cp[current];
  const resume = r?.domain === 'repository_maintenance_v1' ? r.run_status==='interrupted' && !!point :
    !!r &&
    !!point &&
    !!recovery &&
    ['paused', 'failed', 'blocked'].includes(r.run_status) &&
    request?.status !== 'pending' &&
    !!(runDetail?.state?.acceptance_contract as { source_sha256?: string })?.source_sha256 &&
    !journal.some((j) => ['started', 'intended', 'unknown_outcome', 'executed'].includes(j.status));
  const events = projection.events.filter(
    (e) =>
      /^(task_|verification_completed|goal_verification_completed|verified_progress_preserved|subtask_queued|replan_applied|checkpoint_|budget_exceeded|journal_|adaptive_|memory_invalidated|human_)/.test(
        e.event_type,
      ) ||
      (e.event_type === 'policy_decision' && !String(e.payload.action).startsWith('proceed')),
  );
  const recordedSaves = new Set(
    events.filter((e) => e.event_type === 'checkpoint_saved').map((e) => e.payload.checkpoint_id),
  );
  const timeline = [
    ...events.map((event) => ({ event, stamp: Date.parse(event.timestamp) })),
    ...cp
      .filter((c) => !recordedSaves.has(c.checkpoint_id))
      .map((checkpoint) => ({ checkpoint, stamp: Date.parse(checkpoint.created_at) })),
  ].sort((a, b) => a.stamp - b.stamp);
  const pages = usePages(timeline.length, 75, r?.run_id ?? '');
  const entries = usePages(journal.length, 40, r?.run_id ?? '');
  if (!runDetail || !r) return <Empty onNewTask={onNewTask} />;
  const restore = events
    .filter((e) => e.event_type === 'task_resuming' || e.event_type === 'checkpoint_restored')
    .at(-1);
  return (
    <div className="stack">
      {request?.status === 'pending' && (
        <div className="panel stack">
          <h2>Decision required</h2>
          {request.prompt}
          <p>{request.proposed_action}</p>
          <input
            className="field"
            placeholder="Response to the agent"
            value={text}
            onChange={(e) => set(e.target.value)}
          />
          <div className="line">
            {(['approve', 'reject', 'clarify', 'cancel'] as const).map((decision) => (
              <button
                className="btn"
                key={decision}
                disabled={decision === 'clarify' && !text.trim()}
                onClick={() =>
                  onSubmitIntervention({
                    intervention_id: request.intervention_id,
                    decision,
                    response_text: text,
                  })
                }
              >
                {human(decision)}
              </button>
            ))}
          </div>
        </div>
      )}
      <div className="panel figures">
        {[
          ['Workflow', <Status value={r.run_status} />],
          ['Local retries', projection.retryCount],
          ['Replans', r.replan_count],
          [
            'Preserved tasks',
            new Set(
              events.flatMap((e) =>
                Array.isArray(e.payload.preserved_subtask_ids) ? e.payload.preserved_subtask_ids : [],
              ),
            ).size,
          ],
          ['Checkpoints', checkpoints ? cp.length : '—'],
        ].map(([label, v]) => (
          <div key={String(label)}>
            <small>{label}</small>
            <strong>{v}</strong>
          </div>
        ))}
      </div>
      <div className="split equal">
        <section className="panel stack">
          <h2>Execution timeline</h2>
          <div className="lineage">
            {pages.controls}
            {timeline.slice(pages.offset, pages.offset + 75).map((item) => {
              if ('checkpoint' in item) {
                const c = item.checkpoint;
                return (
                  <div key={c.checkpoint_id} style={{ color: 'var(--teal)' }}>
                    <button className="line" onClick={() => pick(cp.indexOf(c))}>
                      <Database />
                      Checkpoint {c.seq} saved <small>Plan v{c.plan_version}</small>
                    </button>
                  </div>
                );
              }
              const e = item.event;
              const p = e.payload,
                t = e.event_type,
                decision = recovery?.recovery_decisions.find((d) => d.seq === e.seq);
              const bad = p.passed === false || /failed|invalidated|exceeded/.test(t);
              const label =
                t === 'policy_decision'
                  ? human(String(p.action))
                  : t === 'verification_completed'
                    ? p.passed
                      ? 'Verification passed'
                      : 'Verification failed'
                    : t === 'task_resuming'
                      ? p.restored_from_checkpoint
                        ? 'Restored checkpoint'
                        : 'Resumed saved state'
                      : human(t);
              const Icon = bad
                ? AlertTriangle
                : t.includes('replan')
                  ? GitBranch
                  : t.includes('retry')
                    ? Undo2
                    : t.includes('restor')
                      ? ArchiveRestore
                      : p.passed
                        ? ShieldCheck
                        : Activity;
              return (
                <div
                  key={e.seq}
                  className={
                    bad
                      ? 'bad'
                      : p.passed || t.includes('preserved')
                        ? 'good'
                        : /retry|replan|policy|block/.test(t)
                          ? 'warn'
                          : 'blue'
                  }
                >
                  <details>
                    <summary>
                      <span className="line">
                        <Icon />
                        <b>{label}</b>
                        {decision?.failure_record && (
                          <small>
                            {human(decision.failure_record.category)} · {decision.failure_record.severity}
                          </small>
                        )}
                        <small>
                          #{e.seq} {e.subtask_id}
                        </small>
                      </span>
                    </summary>

                    <p>{String(p.reason ?? p.summary ?? decision?.reason ?? date(e.timestamp))}</p>
                    <Raw value={decision ?? p} />
                  </details>
                </div>
              );
            })}
          </div>
        </section>
        <div className="stack">
          <section className="panel stack">
            <div className="row">
              <h2>Checkpoint history</h2>
              <Database />
            </div>
            {point ? (
              <>
                <div className="checkpoint">
                  {cp.map((c, i) => (
                    <button
                      key={c.checkpoint_id}
                      title={date(c.created_at)}
                      aria-pressed={i === current}
                      onClick={() => pick(i)}
                    >
                      {c.seq}
                    </button>
                  ))}
                </div>
                <Restore points={cp} index={current} events={projection.events} replay={replay} />
                <small>
                  {date(point.created_at)} · {point.active_subtask_id || 'No active task'}
                </small>
                <details>
                  <summary>State digest and artifact hashes</summary>
                  <CopyId value={point.state_sha256} />
                  <Raw label="Checkpoint metadata" value={point} />
                </details>
                <p>
                  Usage is recorded at save time. Remaining limits and integrity checks are unavailable in
                  this snapshot.
                </p>
              </>
            ) : (
              <>
                <p>
                  {!checkpoints
                    ? 'Checkpoint service unavailable.'
                    : 'No durable checkpoints recorded. Older Phase I runs may lack recovery data.'}
                </p>
                <div className="line">
                  {alternative && alternative.run_id !== r.run_id && (
                    <button className="btn" onClick={() => onSwitch(alternative.run_id)}>
                      Open Phase II run
                    </button>
                  )}
                  <button className="btn primary" onClick={onNewTask}>
                    New Workflow
                  </button>
                </div>
              </>
            )}
            {restore && (
              <div className="stack">
                <h3>
                  Last resume ·{' '}
                  {restore.event_type === 'checkpoint_restored' || restore.payload.restored_from_checkpoint
                    ? 'Checkpoint'
                    : 'Saved state'}
                </h3>
                <p>
                  Completed at resume ·{' '}
                  {Array.isArray(restore.payload.completed_subtasks)
                    ? restore.payload.completed_subtasks.join(', ') || 'None'
                    : 'Unavailable'}
                </p>
                <p>
                  Current verified requirements · {r.verified_requirements} / {r.total_requirements}
                </p>
                <Raw value={restore} />
              </div>
            )}
            <div className="line">
              <button disabled={!resume} onClick={onRequestResume} className="btn">
                <Play />
                Resume latest
              </button>
              {['running', 'queued'].includes(r.run_status) && (
                <button className="btn" onClick={onRequestCancel}>
                  Cancel workflow
                </button>
              )}
              <small>
                {resume ? 'Subject to backend validation' : 'Unavailable · ' + human(r.run_status)}
              </small>
            </div>
          </section>
          <section className="panel stack">
            <h2>Execution journal</h2>
            {!journal.length && <p>No journal entries recorded.</p>}
            {entries.controls}
            {journal.slice(entries.offset, entries.offset + 40).map((j) => (
              <details key={j.journal_id}>
                <summary>
                  <span className="row">
                    <b>
                      {human(j.subtask_id)} · Attempt {j.attempt}
                    </b>
                    <Status value={j.status} />
                  </span>
                  {human(j.side_effect_kind)} · {date(j.updated_at)}
                </summary>
                Idempotency key <CopyId value={j.idempotency_key} />
              </details>
            ))}
            <Raw label="Policy decisions and routing" value={recovery} />
          </section>
        </div>
      </div>
    </div>
  );
}
