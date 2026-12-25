import { describe, it, expect } from 'vitest';
import type { LogEntryEvent, HierarchyResponse } from '../types';
import { indexPlayback, atEvent } from './playback';
import { INITIAL_PROJECTION, reduceRunEvents } from './eventReducer';
import { buildTrace, previousAt, discrepancy, nextMark } from './evidence';
import { layout } from './graph';
const fixture = (n: number): LogEntryEvent[] =>
  Array.from({ length: n }, (_, i) => ({
    seq: i + 1,
    timestamp: new Date(1700090000000 + i * 20).toISOString(),
    task_id: 'benchmark',
    subtask_id: 'job' + (Math.floor(i / 4) % 24),
    event_type: ['subtask_started', 'execution_reported', 'verification_started', 'verification_completed'][
      i % 4
    ],
    payload: { passed: i % 4 === 3 ? i % 32 !== 3 : undefined },
  }));
describe('Long runs', () => {
  it('projects sorted append batches identically to reconnection and duplicate recovery', () => {
    const data = fixture(410);
    data[62].event_type = 'replanning_started';
    data[63].event_type = 'verified_progress_preserved';
    data[64].event_type = 'replan_applied';
    const one = reduceRunEvents(INITIAL_PROJECTION, data);
    const a = reduceRunEvents(INITIAL_PROJECTION, data.slice(0, 64));
    const b = reduceRunEvents(a, data.slice(64));
    expect(a.replanCount).toBe(0);
    expect(b).toEqual(one);
    expect(reduceRunEvents(b, [data[40]])).toBe(b);
    expect(reduceRunEvents(reduceRunEvents(INITIAL_PROJECTION, data.slice(240)), data.slice(0, 240))).toEqual(
      one,
    );
  });
  it('keeps seek results stable across block boundaries and rewinds', () => {
    const data = fixture(1200);
    data[128].event_type = 'plan_created';
    data[128].payload = { plan_version: 2, subtask_ids: ['job1', 'job2'] };
    data[550].event_type = 'subtask_queued_for_retry';
    data[1024].event_type = 'task_cancelled';
    const read = indexPlayback(data);
    for (const n of [0, 1, 127, 128, 129, 450, 551, 1024, 1025, 130, 510, 129, 0]) {
      const current = read(n),
        expected = atEvent(data, n);
      expect(current.tasks).toEqual(expected.tasks);
      expect(current.state.retryCount).toBe(expected.state.retryCount);
      expect(current.state.terminalStatus).toBe(expected.state.terminalStatus);
      expect(current.state.animationSteps.at(-1)).toEqual(expected.state.animationSteps.at(-1));
    }
  });
  it('retains correct failure and verification positions across cursor jumps', () => {
    const items = fixture(400);
    const trace = buildTrace(items, []);
    expect(nextMark(trace.marks.Failure, 4)).toBe(36);
    expect(previousAt(trace.marks.Verification, 3)).toBe(0);
    expect(previousAt(trace.marks.Verification, 6)).toBe(4);
    expect(nextMark(trace.marks.Failure, 400)).toBe(4);
  });
  it('derives exact differences only from recorded values of the same field', () => {
    const e = fixture(4)[3];
    e.payload.summary =
      "observed total_revenue=11111.0 does not match source CSV 'sales.csv' ground-truth total_revenue=18250.75.";
    expect(discrepancy(e)?.difference).toBe('7139.75');
    e.payload.summary = 'observed value=0.30 ground-truth value=0.10.';
    expect(discrepancy(e)?.difference).toBe('0.20');
    e.payload.summary = 'observed value=0.3 ground-truth other=0.1.';
    expect(discrepancy(e)).toBeUndefined();
  });
  it('indexes a synthetic 50000-event recording and performs 1000 deterministic random seeks', () => {
    const events = fixture(50000);
    const start = performance.now();
    const read = indexPlayback(events);
    expect(read(50000).state.lastSeq).toBe(50000);
    const indexed = performance.now();
    let check = 0;
    for (let i = 1; i <= 1000; i++) {
      const pos = 1 + ((i * 1399) % 50000);
      check += read(pos).state.lastSeq - pos;
    }
    expect(check).toBe(0);
    console.log(
      '50k index ms',
      Math.round(indexed - start),
      '1000 seeks ms',
      Math.round(performance.now() - indexed),
    );
  }, 15000);
  it('places a 10000-task chain without recursion or dropped dependencies', () => {
    const tasks: HierarchyResponse['requirements'] = Array.from({ length: 10000 }, (_, i) => ({
      subtask_id: 't' + i,
      title: 'Task ' + i,
      status: 'pending',
      attempts: 0,
      required: true,
      depends_on: i ? ['t' + (i - 1)] : [],
      artifact_dependencies: [],
    }));
    const start = performance.now();
    const graph = layout('test', tasks, [], [], false);
    console.log('10k layout ms', Math.round(performance.now() - start));
    expect(graph.nodes.length).toBe(10001);
    expect(graph.map.get('t9999')!.x).toBe(322 * 10000 + 20);
  });
});
it('reuses immutable replay blocks on append and discards them for a reordered prefix', () => {
  const data = fixture(300),
    start = indexPlayback(data.slice(0, 150));
  start(149);
  const next = indexPlayback(data, start);
  expect(next.blocks.get(128)).toBe(start.blocks.get(128));
  expect(next(287).state.lastSeq).toBe(287);
  const edited = [...data];
  edited[45] = { ...data[45], event_type: 'subtask_queued_for_retry' };
  const revision = indexPlayback(edited, next);
  expect(revision(200).state.retryCount).toBe(1);
  expect(start(149).state.retryCount).toBe(0);
});
it('keeps a trailing save separate from the last recorded event', () => {
  const events = fixture(5);
  const trailing = { created_at: '2031-01-01T00:00:00Z' } as Parameters<typeof buildTrace>[1][number];
  const trace = buildTrace(events, [trailing]);
  expect(trace.marks.Checkpoint).toEqual([]);
  expect(trace.afterEnd).toEqual([trailing]);
});
