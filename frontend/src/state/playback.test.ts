import { it, expect, describe } from 'vitest';
import { atEvent } from './playback';
import type { LogEntryEvent } from '../types';
const event = (
  seq: number,
  event_type: string,
  payload: Record<string, unknown> = {},
  subtask_id: string | null = 'work',
): LogEntryEvent => ({
  seq,
  event_type,
  payload,
  subtask_id,
  task_id: 'task',
  timestamp: '2026-12-24T05:35:05Z',
});
describe('cursor-local evidence', () => {
  const events = [
    event(1, 'plan_created', { plan_version: 1, subtask_ids: ['work'] }),
    event(2, 'subtask_started', { attempt: 1 }),
    event(3, 'artifact_created', { path: 'out.json' }),
    event(4, 'execution_reported', { claimed_success: true }),
    event(5, 'verification_started'),
    event(6, 'verification_completed', { passed: false }),
    event(7, 'subtask_started', { attempt: 2 }),
    event(8, 'verification_completed', { passed: true }),
    event(9, 'task_completed'),
  ];
  it('keeps later results out of early events and rewinds failures', () => {
    expect(atEvent(events, 9).state.terminalStatus).toBe('completed');
    expect(atEvent(events, 5).tasks.get('work')?.status).toBe('checking');
    expect(atEvent(events, 4).tasks.get('work')?.status).toBe('untrusted');
    expect(atEvent(events, 5).state.terminalStatus).toBe('running');
    expect(atEvent(events, 6).state.animationSteps.at(-1)?.toStation).toBe('recovery');
    expect(atEvent(events, 8).tasks.get('work')?.status).toBe('verified');
  });
  it('carries the same recorded file through verification but never across retries', () => {
    expect(atEvent(events, 2).file).toBeUndefined();
    expect(atEvent(events, 6).file).toBe(events[2]);
    expect(atEvent(events, 8).file).toBeUndefined();
  });
  it('preserves only current task IDs across a revised plan', () => {
    const p = atEvent(
      [
        ...events.slice(0, 8),
        event(9, 'replan_applied', {
          plan_version: 2,
          subtask_ids: ['work', 'revised'],
          preserved_subtask_ids: ['work'],
        }),
      ],
      9,
    );
    expect(p.tasks.get('work')?.status).toBe('verified');
    expect(p.tasks.get('revised')?.status).toBe('pending');
    expect(p.state.planVersion).toBe(2);
  });
  it('handles parallel batches, human intervention and cancellation', () => {
    const s = [
      event(1, 'parallel_batch_started', { subtask_ids: ['a', 'b'] }),
      event(2, 'parallel_batch_completed'),
      event(3, 'human_intervention_requested'),
      event(4, 'task_cancelled'),
    ];
    expect(atEvent(s, 1).batch).toEqual(['a', 'b']);
    expect(atEvent(s, 2).batch).toEqual([]);
    expect(atEvent(s, 3).state.terminalStatus).toBe('awaiting_input');
    expect(atEvent(s, 4).state.terminalStatus).toBe('cancelled');
  });
  it('routes checkpoint restores back to execution and saves to storage', () => {
    const steps = atEvent([event(1, 'checkpoint_saved'), event(2, 'checkpoint_restored')], 2).state
      .animationSteps;
    expect(steps.map((s) => s.toStation)).toEqual(['state_store', 'executor']);
  });
});
