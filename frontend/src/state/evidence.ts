import type { LogEntryEvent, WorkstationId, CheckpointsSnapshotResponse } from '../types';
import { mapEventToAnimationStep } from './eventReducer';
export const categories = ['Failure', 'Verification', 'Retry', 'Replan', 'Checkpoint', 'Bookmark'] as const;
export type Category = (typeof categories)[number];
export function discrepancy(e?: LogEntryEvent) {
  if (e?.event_type !== 'verification_completed' || e.payload.passed !== false) return;
  const m = /observed ([\w.]+)=(-?\d+(?:\.\d+)?)\b.*ground-truth \1=(-?\d+(?:\.\d+)?)(?:\.|\s|$)/.exec(
    String(e.payload.summary ?? ''),
  );
  if (!m) return;
  const digits = Math.max(...[m[2], m[3]].map((x) => x.split('.')[1]?.length || 0));
  const fixed = (s: string) => {
    const [unit, frac = ''] = s.split('.');
    return BigInt(unit + frac.padEnd(digits, '0'));
  };
  const diff = String(fixed(m[3]) - fixed(m[2]))
    .replace('-', '')
    .padStart(digits + 1, '0');
  return {
    metric: m[1],
    observed: m[2],
    expected: m[3],
    difference: digits ? diff.slice(0, -digits) + '.' + diff.slice(-digits) : diff,
  };
}
export type Checkpoint = CheckpointsSnapshotResponse['checkpoints'][number];
export function buildTrace(events: LogEntryEvent[], checkpoints: Checkpoint[]) {
  const marks: Record<Category, number[]> = {
    Failure: [],
    Verification: [],
    Retry: [],
    Replan: [],
    Checkpoint: [],
    Bookmark: [],
  };
  const agents = new Map<WorkstationId, number[]>();
  const saves = new Map<number, Checkpoint[]>();
  const colors: string[] = [];
  let next = 0;
  const snapshots = [...checkpoints].sort((a, b) => Date.parse(a.created_at) - Date.parse(b.created_at));
  events.forEach((e, i) => {
    const n = i + 1,
      t = e.event_type,
      s = mapEventToAnimationStep(e);
    for (const key of new Set([s.fromStation, s.toStation, s.activeStation, 'audit_log' as const])) {
      if (!agents.has(key)) agents.set(key, []);
      agents.get(key)!.push(n);
    }
    const failure =
      e.payload.passed === false ||
      e.payload.succeeded === false ||
      ['task_failed', 'task_blocked', 'budget_exceeded'].includes(t);
    if (failure) marks.Failure.push(n);
    if (t.endsWith('verification_completed') || t==='repository_check') marks.Verification.push(n);
    if (t === 'subtask_queued_for_retry') marks.Retry.push(n);
    if (t === 'replan_applied') marks.Replan.push(n);
    while (next < snapshots.length && Date.parse(snapshots[next].created_at) <= Date.parse(e.timestamp)) {
      saves.set(n, [...(saves.get(n) ?? []), snapshots[next++]]);
    }
    if (saves.has(n) || t.startsWith('checkpoint_')) marks.Checkpoint.push(n);
    colors.push(failure ? 'failure' : s.activeStation);
  });
  return { marks, agents, saves, colors, afterEnd: snapshots.slice(next) };
}
export function previousAt(list: number[] | undefined, n: number) {
  if (!list) return 0;
  let l = 0,
    r = list.length;
  while (l < r) {
    const mid = (l + r) >>> 1;
    if (list[mid] <= n) l = mid + 1;
    else r = mid;
  }
  return list[l - 1] ?? 0;
}
export function nextMark(list: number[], n: number) {
  const idx = list.findIndex((k) => k > n);
  return list[idx] ?? list[0];
}
export function story(e: LogEntryEvent) {
  const p = e.payload;
  if (e.event_type === 'repository_index') return 'The explorer mapped local imports and ranked public tests.';
  if (e.event_type === 'candidate_published') return 'Candidate saved for independent review in ' + String(p.changed);
  if (e.event_type === 'repair_revision') return 'The planner revised its proposed change after rejection.';
  if (e.event_type === 'repository_check') return String(p.phase) + ' / ' + String(p.outcome);
  if (e.event_type === 'task_initialized') return 'The goal and acceptance contract are recorded.';
  if (e.event_type === 'execution_reported')
    return p.claimed_success
      ? 'The executor reports success. Independent checks are still pending.'
      : 'The executor reports an incomplete attempt.';
  if (e.event_type.endsWith('verification_completed'))
    return p.passed ? 'Independent checks passed.' : 'The verifier rejected this result.';
  if (e.event_type === 'verified_progress_preserved') return 'Verified work stays locked during replanning.';
  if (e.event_type === 'replan_applied') return 'The revised plan replaces the earlier task list.';
  if (e.event_type === 'subtask_queued_for_retry')
    return 'The failed task returns to the executor with feedback.';
  if (e.event_type === 'task_resuming')
    return p.restored_from_checkpoint
      ? 'A checkpoint restored execution.'
      : 'Execution resumed from saved state.';
  if (e.event_type === 'task_completed') return 'The workflow reached its recorded completion.';
  return mapEventToAnimationStep(e).caption;
}
