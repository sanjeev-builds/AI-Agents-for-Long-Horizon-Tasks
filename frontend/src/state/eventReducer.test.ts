import { describe, expect, it } from 'vitest';
import { INITIAL_PROJECTION, mapEventToAnimationStep, reduceRunEvents } from './eventReducer';
import type { LogEntryEvent } from '../types';

function mkEv(seq: number, event_type: string, payload: Record<string, unknown> = {}, extra: Partial<LogEntryEvent> = {}): LogEntryEvent {
  return {
    schema_version: '1.0',
    run_id: 'run_test',
    seq,
    timestamp: '2026-12-04T06:00:00Z',
    task_id: 'run_test',
    event_type,
    component: 'orchestrator',
    payload,
    ...extra,
  };
}

describe('eventReducer (authoritative backend projection)', () => {
  it('deduplicates replayed events and sorts out-of-order arrivals by seq', () => {
    const e1 = mkEv(1, 'task_initialized');
    const e2 = mkEv(2, 'plan_created', { plan_version: 1, subtask_ids: ['subtask_1', 'subtask_2'] });
    const e3 = mkEv(3, 'subtask_started', { attempt: 1 }, { subtask_id: 'subtask_1' });

    const s1 = reduceRunEvents(INITIAL_PROJECTION, [e3, e1]);
    const s2 = reduceRunEvents(s1, [e1, e2, e3]); // duplicate e1, e3 + missing e2

    expect(s2.events.map((e) => e.seq)).toEqual([1, 2, 3]);
    expect(s2.lastSeq).toBe(3);
    expect(s2.planVersion).toBe(1);
    expect(s2.planHistory).toHaveLength(1);
  });

  it('clearly distinguishes retry from selective replanning and preserves verified progress', () => {
    const events: LogEntryEvent[] = [
      mkEv(1, 'plan_created', { plan_version: 1, subtask_ids: ['subtask_1', 'subtask_2'] }),
      mkEv(2, 'verification_completed', { passed: false, summary: 'Mismatch' }, { subtask_id: 'subtask_2' }),
      mkEv(3, 'subtask_queued_for_retry', { attempts_so_far: 1 }, { subtask_id: 'subtask_2' }),
      mkEv(4, 'replanning_started', { current_plan_version: 1 }, { subtask_id: 'subtask_2' }),
      mkEv(5, 'verified_progress_preserved', { preserved_subtask_ids: ['subtask_1'], plan_version: 2 }),
      mkEv(6, 'replan_applied', { plan_version: 2, replan_count: 1, subtask_ids: ['subtask_1', 'subtask_2_v2'], preserved_subtask_ids: ['subtask_1'] }),
      mkEv(7, 'task_completed', { overall_status: 'completed' }),
    ];

    const state = reduceRunEvents(INITIAL_PROJECTION, events);
    expect(state.retryCount).toBe(1);
    expect(state.replanCount).toBe(1);
    expect(state.planVersion).toBe(2);
    expect(state.preservedSubtasks).toEqual(['subtask_1']);
    expect(state.terminalStatus).toBe('completed');
    expect(state.planHistory).toHaveLength(2);
    expect(state.planHistory[1].isReplan).toBe(true);
    expect(state.planHistory[1].preservedIds).toEqual(['subtask_1']);

    const retryStep = state.animationSteps.find((s) => s.eventType === 'subtask_queued_for_retry')!;
    const replanStep = state.animationSteps.find((s) => s.eventType === 'replan_applied')!;
    expect(retryStep.isRetry).toBe(true);
    expect(retryStep.isReplan).toBe(false);
    expect(replanStep.isReplan).toBe(true);
    expect(replanStep.isRetry).toBe(false);
  });

  it('handles terminal blocked/budget_exceeded and unknown events safely without crashing', () => {
    const blocked = reduceRunEvents(INITIAL_PROJECTION, [mkEv(1, 'task_blocked', { reason: 'Exhausted' })]);
    expect(blocked.terminalStatus).toBe('blocked');

    const budget = reduceRunEvents(INITIAL_PROJECTION, [mkEv(1, 'budget_exceeded', { reason: 'Max rounds' })]);
    expect(budget.terminalStatus).toBe('budget_exceeded');

    const unknownStep = mapEventToAnimationStep(mkEv(9, 'custom_future_event'));
    expect(unknownStep.toStation).toBe('audit_log');
    expect(unknownStep.eventType).toBe('custom_future_event');
  });

  it('maps Phase II hierarchical, checkpoint resume, parallel, and HITL events cleanly', () => {
    const mStep = mapEventToAnimationStep(mkEv(1, 'milestone_plan_created', { milestone_ids: ['m1', 'm2'] }));
    expect(mStep.fromStation).toBe('planner');
    expect(mStep.toStation).toBe('orchestrator');

    const resStep = mapEventToAnimationStep(mkEv(2, 'task_resuming', { restored_from_checkpoint: true }));
    expect(resStep.packageKind).toBe('preserved_archive');

    const hitlStep = mapEventToAnimationStep(mkEv(3, 'human_intervention_requested', { prompt: 'Approve?' }));
    expect(hitlStep.statusTone).toBe('warning');
    expect(hitlStep.packageLabel).toBe('AWAITING HUMAN');
  });
});
