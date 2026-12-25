import type { LogEntryEvent } from '../types';
import { reduceRunEvents, INITIAL_PROJECTION, type DerivedRunProjection } from './eventReducer';

type Task = { title: string; status: string; attempt?: number | null };
function frame() {
  return { tasks: new Map<string, Task>(), files: new Map<string, LogEntryEvent>(), batch: [] as string[] };
}
type Frame = ReturnType<typeof frame>;
function advance(f: Frame, e: LogEntryEvent) {
  const { tasks, files } = f;
  const id = e.subtask_id,
    p = e.payload;
  if (e.event_type === 'parallel_batch_started') f.batch = Array.isArray(p.subtask_ids) ? p.subtask_ids : [];
  if (e.event_type === 'parallel_batch_completed') f.batch = [];
  if (e.event_type === 'plan_created' || e.event_type === 'replan_applied') {
    if (Array.isArray(p.subtask_ids)) {
      const remaining = new Set(p.subtask_ids);
      for (const key of tasks.keys())
        if (!remaining.has(key)) {
          tasks.delete(key);
          files.delete(key);
        }
      const titles = new Map<string, string>(
        Array.isArray(p.subtasks) ? p.subtasks.map((t) => [t.subtask_id, t.title]) : [],
      );
      const retained = Array.isArray(p.preserved_subtask_ids) ? new Set(p.preserved_subtask_ids) : null;
      for (const key of p.subtask_ids) {
        if (e.event_type === 'replan_applied' && retained && !retained.has(key)) {
          tasks.delete(key);
          files.delete(key);
        }
        if (!tasks.has(key))
          tasks.set(key, {
            title: titles.get(key) || key,
            status: 'pending',
          });
      }
    }
  }
  if (Array.isArray(p.invalidated_subtask_ids))
    for (const key of p.invalidated_subtask_ids) {
      const t = tasks.get(key);
      if (t) tasks.set(key, { ...t, status: 'invalidated' });
      files.delete(key);
    }
  if (!id) return;
  if (e.event_type === 'subtask_started') files.delete(id);
  if (e.event_type === 'artifact_created') files.set(id, e);
  const status: Record<string, string> = {
    subtask_started: 'running',
    execution_reported: 'untrusted',
    verification_started: 'checking',
    verification_completed: p.passed === true ? 'verified' : p.passed === false ? 'failed' : 'unknown',
    subtask_queued_for_retry: 'retry',
  };
  if (status[e.event_type])
    tasks.set(id, {
      title: String(p.title || tasks.get(id)?.title || id),
      status: status[e.event_type],
      attempt: e.attempt ?? Number(p.attempt ?? tasks.get(id)?.attempt ?? 0),
    });
}
function result(f: Frame, state: DerivedRunProjection) {
  const { tasks, files, batch } = f;
  const current = state.events.at(-1);

  const file = current?.subtask_id ? files.get(current.subtask_id) : undefined;
  return {
    state,
    tasks,
    batch: state.terminalStatus === 'running' ? batch : [],
    file:
      current &&
      file &&
      (current.attempt == null || file.attempt === current.attempt) &&
      /artifact|execution_reported|verification/.test(current.event_type)
        ? file
        : undefined,
  };
}

// The public reducer returns the full prefix. The viewer only needs the
// current event and counters, so cached blocks never retain prefix arrays.
export function atEvent(events: LogEntryEvent[], count: number) {
  const state = reduceRunEvents(INITIAL_PROJECTION, events.slice(0, Math.max(0, count)));
  const f = frame();
  for (const e of state.events) advance(f, e);
  return result(f, state);
}
type Saved = { f: Frame; state: DerivedRunProjection };
type Index = { events: LogEntryEvent[]; blocks: Map<number, Saved> };
export function indexPlayback(events: LogEntryEvent[], previous?: Index) {
  // Reuse immutable full blocks only when every event in the old prefix is unchanged.
  const append =
    previous && previous.events.length <= events.length && previous.events.every((e, i) => events[i] === e);
  const blocks = append ? new Map(previous.blocks) : new Map<number, Saved>();
  const stride = 128;
  if (!blocks.size) blocks.set(0, { f: frame(), state: INITIAL_PROJECTION });
  let built = (blocks.size - 1) * stride;
  function read(start: number, end: number) {
    const saved = blocks.get(start)!;
    const f = { tasks: new Map(saved.f.tasks), files: new Map(saved.f.files), batch: saved.f.batch };
    const chunk = events.slice(start, end);
    for (const e of chunk) advance(f, e);
    const state = reduceRunEvents(saved.state, chunk);
    return {
      f,
      state: { ...state, animationSteps: state.animationSteps.slice(-1), events: state.events.slice(-1) },
    };
  }
  const project = (n: number) => {
    const count = Math.max(0, Math.min(events.length, n));
    const base = Math.floor(count / stride) * stride;
    while (built < base) {
      const block = read(built, built + stride);
      built += stride;
      blocks.set(built, block);
    }
    const { state, f } = read(base, count);
    return result(f, state);
  };
  return Object.assign(project, { events, blocks });
}
