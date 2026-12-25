import type { LogEntryEvent, WorkstationId } from '../types';

export type PackageVisualKind =
  | 'plan_doc'
  | 'dataset_crate'
  | 'untrusted_folder'
  | 'verified_seal'
  | 'rejected_folder'
  | 'revised_blueprint'
  | 'evidence_file'
  | 'preserved_archive';

export interface AnimationStep {
  seq: number;
  eventType: string;
  fromStation: WorkstationId;
  toStation: WorkstationId;
  activeStation: WorkstationId;
  packageKind: PackageVisualKind;
  packageLabel: string;
  statusTone: 'info' | 'warning' | 'success' | 'error' | 'replan';
  caption: string;
  isRetry: boolean;
  isReplan: boolean;
  subtaskId?: string | null;
  planVersion?: number | null;
  attempt?: number | null;
}

export interface DerivedRunProjection {
  events: LogEntryEvent[];
  lastSeq: number;
  activeStation: WorkstationId;
  terminalStatus: 'running' | 'completed' | 'blocked' | 'budget_exceeded' | 'failed';
  planVersion: number;
  retryCount: number;
  replanCount: number;
  preservedSubtasks: string[];
  planHistory: Array<{
    version: number;
    subtaskIds: string[];
    preservedIds: string[];
    isReplan: boolean;
  }>;
  animationSteps: AnimationStep[];
}

export const INITIAL_PROJECTION: DerivedRunProjection = {
  events: [],
  lastSeq: 0,
  activeStation: 'orchestrator',
  terminalStatus: 'running',
  planVersion: 0,
  retryCount: 0,
  replanCount: 0,
  preservedSubtasks: [],
  planHistory: [],
  animationSteps: [],
};

/**
 * Pure, deterministic mapping from an authoritative backend `LogEntryEvent`
 * to a visual Agent World transfer step. Presentation-only; never mutates backend authority.
 */
export function mapEventToAnimationStep(ev: LogEntryEvent): AnimationStep {
  const p = ev.payload || {};
  const sub = ev.subtask_id ?? '';
  const pv = ev.plan_version ?? null;
  const att = ev.attempt ?? null;

  switch (ev.event_type) {
    case 'task_initialized':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'orchestrator',
        toStation: 'state_store',
        activeStation: 'orchestrator',
        packageKind: 'dataset_crate',
        packageLabel: 'Contract + Input',
        statusTone: 'info',
        caption: 'Contract bound & pinned source SHA-256 stored',
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    case 'planning_started':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'orchestrator',
        toStation: 'planner',
        activeStation: 'planner',
        packageKind: 'dataset_crate',
        packageLabel: 'Goal + Schema',
        statusTone: 'info',
        caption: 'Planner decomposing goal into verifiable subtasks',
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    case 'plan_created':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'planner',
        toStation: 'orchestrator',
        activeStation: 'planner',
        packageKind: 'plan_doc',
        packageLabel: `Plan v${String(p.plan_version ?? pv ?? 1)}`,
        statusTone: 'info',
        caption: `Validated Plan v${String(p.plan_version ?? 1)} (${Array.isArray(p.subtask_ids) ? p.subtask_ids.length : '?'} subtasks)`,
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: Number(p.plan_version ?? pv ?? 1),
        attempt: att,
      };
    case 'subtask_started':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'orchestrator',
        toStation: 'executor',
        activeStation: 'executor',
        packageKind: 'plan_doc',
        packageLabel: `${sub || 'subtask'} #${String(p.attempt ?? att ?? 1)}`,
        statusTone: 'info',
        caption: `Executor starting ${sub} (Attempt ${String(p.attempt ?? att ?? 1)})`,
        isRetry: Number(p.attempt ?? att ?? 1) > 1,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: Number(p.attempt ?? att ?? 1),
      };
    case 'tool_call_started':
    case 'tool_call_completed': {
      const ok = p.succeeded !== false;
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'executor',
        toStation: 'executor',
        activeStation: 'executor',
        packageKind: ok ? 'dataset_crate' : 'rejected_folder',
        packageLabel: String(p.tool_name ?? 'tool'),
        statusTone: ok ? 'info' : 'warning',
        caption:
          ev.event_type === 'tool_call_started'
            ? `Running sandboxed tool: ${String(p.tool_name ?? '')}`
            : `Tool ${String(p.tool_name ?? '')}: ${ok ? 'OK' : 'BLOCKED/ERROR'}`,
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    }
    case 'artifact_created':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'executor',
        toStation: 'state_store',
        activeStation: 'executor',
        packageKind: 'untrusted_folder',
        packageLabel: String(p.path ?? 'artifact'),
        statusTone: 'warning',
        caption: `Untrusted output created: ${String(p.path ?? '')}`,
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    case 'execution_reported':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'executor',
        toStation: 'state_store',
        activeStation: 'state_store',
        packageKind: 'untrusted_folder',
        packageLabel: `${sub} [UNTRUSTED]`,
        statusTone: 'warning',
        caption: `Executor claimed_success=${String(p.claimed_success)} -> recorded UNTRUSTED`,
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    case 'verification_started':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'state_store',
        toStation: 'verifier',
        activeStation: 'verifier',
        packageKind: 'untrusted_folder',
        packageLabel: `Inspect ${sub}`,
        statusTone: 'info',
        caption: `Independent Verifier running deterministic checks on ${sub}`,
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    case 'verification_completed': {
      const passed = p.passed === true;
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'verifier',
        toStation: passed ? 'state_store' : 'recovery',
        activeStation: 'verifier',
        packageKind: passed ? 'verified_seal' : 'rejected_folder',
        packageLabel: passed ? `${sub} VERIFIED` : `${sub} REJECTED`,
        statusTone: passed ? 'success' : 'error',
        caption: String(p.summary ?? (passed ? 'Verification PASSED' : 'Verification FAILED')),
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    }
    case 'policy_decision': {
      const action = String(p.action ?? '');
      const isReplan = action === 'replan';
      const isRetry = action === 'retry_subtask';
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'verifier',
        toStation: isRetry || isReplan || action === 'abort_blocked' ? 'recovery' : 'orchestrator',
        activeStation: 'recovery',
        packageKind: isReplan ? 'revised_blueprint' : isRetry ? 'rejected_folder' : 'evidence_file',
        packageLabel: action.toUpperCase(),
        statusTone: isReplan ? 'replan' : isRetry ? 'warning' : action === 'abort_blocked' ? 'error' : 'info',
        caption: String(p.reason ?? `Policy decision: ${action}`),
        isRetry,
        isReplan,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    }
    case 'subtask_queued_for_retry':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'recovery',
        toStation: 'executor',
        activeStation: 'recovery',
        packageKind: 'rejected_folder',
        packageLabel: `RETRY ${sub}`,
        statusTone: 'warning',
        caption: `Retry scheduled for ${sub} (Plan version unchanged; verifier feedback attached)`,
        isRetry: true,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    case 'replanning_started':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'recovery',
        toStation: 'planner',
        activeStation: 'recovery',
        packageKind: 'revised_blueprint',
        packageLabel: 'REPLAN REQ',
        statusTone: 'replan',
        caption: `Selective replanning triggered — escalating from Plan v${String(p.current_plan_version ?? pv ?? 1)}`,
        isRetry: false,
        isReplan: true,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    case 'verified_progress_preserved':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'state_store',
        toStation: 'state_store',
        activeStation: 'state_store',
        packageKind: 'preserved_archive',
        packageLabel: `Preserved (${Array.isArray(p.preserved_subtask_ids) ? p.preserved_subtask_ids.length : 0})`,
        statusTone: 'success',
        caption: `Verified work locked & preserved: ${Array.isArray(p.preserved_subtask_ids) ? p.preserved_subtask_ids.join(', ') : ''}`,
        isRetry: false,
        isReplan: true,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    case 'replan_applied':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'planner',
        toStation: 'orchestrator',
        activeStation: 'recovery',
        packageKind: 'revised_blueprint',
        packageLabel: `Plan v${String(p.plan_version ?? pv ?? 2)}`,
        statusTone: 'replan',
        caption: `Selective replan v${String(p.plan_version ?? 2)} applied (replan #${String(p.replan_count ?? 1)})`,
        isRetry: false,
        isReplan: true,
        subtaskId: sub,
        planVersion: Number(p.plan_version ?? pv ?? 2),
        attempt: att,
      };
    case 'goal_verification_started':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'orchestrator',
        toStation: 'verifier',
        activeStation: 'verifier',
        packageKind: 'evidence_file',
        packageLabel: 'Goal Contract',
        statusTone: 'info',
        caption: `Final immutable goal contract check (${String(p.contract_kind ?? 'revenue_v1')})`,
        isRetry: false,
        isReplan: false,
        subtaskId: '__goal_contract__',
        planVersion: pv,
        attempt: att,
      };
    case 'goal_verification_completed': {
      const passed = p.passed === true;
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'verifier',
        toStation: passed ? 'state_store' : 'recovery',
        activeStation: 'verifier',
        packageKind: passed ? 'verified_seal' : 'rejected_folder',
        packageLabel: passed ? 'CONTRACT PASS' : 'CONTRACT FAIL',
        statusTone: passed ? 'success' : 'error',
        caption: String(p.summary ?? (passed ? 'Goal contract passed' : 'Goal contract failed')),
        isRetry: false,
        isReplan: false,
        subtaskId: '__goal_contract__',
        planVersion: pv,
        attempt: att,
      };
    }
    case 'task_completed':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'state_store',
        toStation: 'orchestrator',
        activeStation: 'orchestrator',
        packageKind: 'verified_seal',
        packageLabel: 'COMPLETED',
        statusTone: 'success',
        caption: 'All requirements & original immutable contract verified — COMPLETED',
        isRetry: false,
        isReplan: false,
        subtaskId: null,
        planVersion: pv,
        attempt: att,
      };
    case 'budget_exceeded':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'budget',
        toStation: 'orchestrator',
        activeStation: 'budget',
        packageKind: 'rejected_folder',
        packageLabel: 'BUDGET LIMIT',
        statusTone: 'error',
        caption: String(p.reason ?? 'Execution budget exceeded'),
        isRetry: false,
        isReplan: false,
        subtaskId: null,
        planVersion: pv,
        attempt: att,
      };
    case 'task_blocked':
    case 'task_failed':
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'recovery',
        toStation: 'orchestrator',
        activeStation: 'recovery',
        packageKind: 'rejected_folder',
        packageLabel: ev.event_type === 'task_failed' ? 'FAILED' : 'BLOCKED',
        statusTone: 'error',
        caption: String(p.reason ?? 'Task terminated without false completion'),
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
    default:
      return {
        seq: ev.seq,
        eventType: ev.event_type,
        fromStation: 'orchestrator',
        toStation: 'audit_log',
        activeStation: 'audit_log',
        packageKind: 'evidence_file',
        packageLabel: ev.event_type,
        statusTone: 'info',
        caption: `Event: ${ev.event_type}`,
        isRetry: false,
        isReplan: false,
        subtaskId: sub,
        planVersion: pv,
        attempt: att,
      };
  }
}

/**
 * Deduplicating, sequence-ordered reducer for backend execution events.
 * Handles duplicates, reconnection replays, and out-of-order arrivals safely.
 */
export function reduceRunEvents(
  prev: DerivedRunProjection,
  incoming: LogEntryEvent[]
): DerivedRunProjection {
  if (!incoming.length) return prev;
  const bySeq = new Map<number, LogEntryEvent>();
  for (const e of prev.events) bySeq.set(e.seq, e);
  let changed = false;
  for (const e of incoming) {
    if (typeof e.seq !== 'number' || e.seq < 1) continue;
    if (!bySeq.has(e.seq)) {
      bySeq.set(e.seq, e);
      changed = true;
    }
  }
  if (!changed) return prev;

  const sorted = Array.from(bySeq.values()).sort((a, b) => a.seq - b.seq);
  let planVersion = 0;
  let retryCount = 0;
  let replanCount = 0;
  let preservedSubtasks: string[] = [];
  let terminalStatus: DerivedRunProjection['terminalStatus'] = 'running';
  const planHistory: DerivedRunProjection['planHistory'] = [];
  const animationSteps: AnimationStep[] = [];

  for (const ev of sorted) {
    const step = mapEventToAnimationStep(ev);
    animationSteps.push(step);
    const p = ev.payload || {};

    if (ev.event_type === 'plan_created') {
      const v = Number(p.plan_version ?? ev.plan_version ?? 1);
      planVersion = Math.max(planVersion, v);
      planHistory.push({
        version: v,
        subtaskIds: Array.isArray(p.subtask_ids) ? (p.subtask_ids as string[]) : [],
        preservedIds: [],
        isReplan: false,
      });
    } else if (ev.event_type === 'subtask_queued_for_retry') {
      retryCount += 1;
    } else if (ev.event_type === 'verified_progress_preserved') {
      if (Array.isArray(p.preserved_subtask_ids)) {
        preservedSubtasks = p.preserved_subtask_ids as string[];
      }
    } else if (ev.event_type === 'replan_applied') {
      const v = Number(p.plan_version ?? ev.plan_version ?? planVersion + 1);
      planVersion = Math.max(planVersion, v);
      replanCount = Math.max(replanCount + 1, Number(p.replan_count ?? replanCount + 1));
      const pres = Array.isArray(p.preserved_subtask_ids) ? (p.preserved_subtask_ids as string[]) : preservedSubtasks;
      preservedSubtasks = pres;
      planHistory.push({
        version: v,
        subtaskIds: Array.isArray(p.subtask_ids) ? (p.subtask_ids as string[]) : [],
        preservedIds: pres,
        isReplan: true,
      });
    } else if (ev.event_type === 'task_completed') {
      terminalStatus = 'completed';
    } else if (ev.event_type === 'task_blocked') {
      terminalStatus = 'blocked';
    } else if (ev.event_type === 'budget_exceeded') {
      terminalStatus = 'budget_exceeded';
    } else if (ev.event_type === 'task_failed') {
      terminalStatus = 'failed';
    }
  }

  const lastStep = animationSteps[animationSteps.length - 1];
  return {
    events: sorted,
    lastSeq: sorted[sorted.length - 1].seq,
    activeStation: lastStep ? lastStep.activeStation : 'orchestrator',
    terminalStatus,
    planVersion,
    retryCount,
    replanCount,
    preservedSubtasks,
    planHistory,
    animationSteps,
  };
}
