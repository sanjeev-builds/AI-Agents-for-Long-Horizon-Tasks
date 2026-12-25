import {
  Bookmark,
  BookmarkCheck,
  CheckCircle,
  AlertTriangle,
  GitBranch,
  RotateCcw,
  Database,
  ChevronRight,
} from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { buildTrace, categories, discrepancy, nextMark, previousAt, story } from '../state/evidence';
import { STATIONS } from '../game/stations';
import { human, Raw } from './common';
import type { LogEntryEvent, WorkstationId } from '../types';
type Trace = ReturnType<typeof buildTrace>;
type Context = { trace: Trace; events: LogEntryEvent[]; count: number; seek: (n: number) => void };
const icons = [AlertTriangle, CheckCircle, RotateCcw, GitBranch, Database, Bookmark];
export function Timeline({ trace, count, events, seek, runId }: Context & { runId: string }) {
  const key = 'aaflht:bookmarks:' + runId;
  const [bookmarks, mark] = useState<number[]>(() => {
    try {
      const a = JSON.parse(localStorage.getItem(key) || '[]');
      return Array.isArray(a) ? a : [];
    } catch {
      return [];
    }
  });
  const current = events[count - 1]?.seq;
  const active = bookmarks.includes(current);
  const positions = useMemo(() => {
    const ids = new Set(bookmarks);
    return events.flatMap((e, i) => (ids.has(e.seq) ? [i + 1] : []));
  }, [bookmarks, events]);
  const marks = { ...trace.marks, Bookmark: positions };
  const buckets = useMemo(() => {
    const blocks = [];
    const size = Math.max(1, Math.ceil(events.length / 170));
    for (let i = 0; i < events.length; i += size) {
      const colors = trace.colors.slice(i, i + size);
      const id = colors.includes('failure') ? 'failure' : colors[0];
      blocks.push({
        index: i + 1,
        color: id === 'failure' ? '#ff7986' : STATIONS[id as WorkstationId].color,
      });
    }
    return blocks;
  }, [trace, events]);
  function toggle() {
    const a = active ? bookmarks.filter((n) => n !== current) : bookmarks.concat(current);
    mark(a);
    try {
      localStorage.setItem(key, JSON.stringify(a));
    } catch {
      /* session bookmarks remain available */
    }
  }
  return (
    <div className="timeRack">
      <div className="railMarks">
        {categories.map((category, i) => {
          const Icon = icons[i],
            positions = marks[category],
            next = nextMark(positions, count);
          const desc =
            category === 'Checkpoint'
              ? 'Checkpoint positions by event or save time. ' +
                trace.afterEnd.length +
                ' saves after the last event.'
              : next
                ? 'Jump to ' + category.toLowerCase() + ' · Event ' + next
                : 'No recorded ' + category.toLowerCase();
          return (
            <button
              key={category}
              title={desc}
              className={'jump jump' + i}
              disabled={!positions.length}
              onClick={() => seek(next)}
            >
              <Icon />
              {category === 'Checkpoint' ? 'Save points' : category} <b>{positions.length}</b>
            </button>
          );
        })}
        <button
          className="jump"
          title={active ? 'Remove bookmark' : 'Bookmark current event'}
          onClick={toggle}
        >
          {active ? <BookmarkCheck /> : <Bookmark />}
          {active ? 'Saved' : 'Save'}
        </button>
      </div>
      <div className="eventTrack">
        {buckets.map((b) => (
          <span key={b.index} style={{ background: b.color, opacity: b.index <= count ? 1 : 0.45 }} />
        ))}
        <input
          aria-label="Event position"
          aria-valuetext={'Event ' + count + ' of ' + events.length}
          type="range"
          min={1}
          max={events.length}
          value={count}
          onChange={(e) => seek(+e.target.value)}
        />
        <div
          className="needle"
          style={{ left: ((count - 1) / Math.max(1, events.length - 1)) * 100 + '%' }}
        />
      </div>
    </div>
  );
}
export function Comparison({ event }: { event: LogEntryEvent }) {
  const d = discrepancy(event);
  if (!d) return null;
  return (
    <div className="delta">
      <div>
        <small>Expected</small>
        <b>{d.expected}</b>
      </div>
      <div>
        <small>Produced</small>
        <b className="bad">{d.observed}</b>
      </div>
      <div>
        <small>Difference</small>
        <b>{d.difference}</b>
      </div>
    </div>
  );
}
export function StationEvidence({ events, count, trace, id, seek }: Context & { id: WorkstationId }) {
  const index = previousAt(trace.agents.get(id), count);
  const event = events[index - 1];
  if (!event) return <p>No recorded activity here yet.</p>;
  const payload = event.payload;
  const checks = Array.isArray(payload.checks) ? payload.checks : [];
  const detail = [
    'tool_name',
    'title',
    'path',
    'action',
    'produced_artifacts',
    'preserved_subtask_ids',
    'checkpoint_id',
    'total_tokens',
    'duration_ms',
    'model',
    'backoff_seconds',
    'reason',
  ].filter((k) => payload[k] != null);
  return (
    <div className="stationEvidence">
      <button className="link" onClick={() => seek(index)}>
        Last activity · Event {index}
        <ChevronRight />
      </button>
      <h3>{human(event.event_type)}</h3>
      {event.subtask_id && (
        <small>
          {human(event.subtask_id)} {event.attempt ? ' · Attempt ' + event.attempt : ''}
        </small>
      )}
      <Comparison event={event} />
      {checks.map((c, i) => (
        <details key={i}>
          <summary className={c.passed ? 'good' : 'bad'}>
            {c.passed ? '✓' : '×'} {human(c.check_type)}
          </summary>
          {c.details}
        </details>
      ))}
      {detail.map((k) => (
        <div key={k}>
          <small>{human(k)}</small>
          {String(payload[k])}
        </div>
      ))}
      {payload.arguments != null && <Raw label="Tool inputs" value={payload.arguments} />}
      {payload.output_preview != null && <Raw label="Tool output" value={payload.output_preview} />}
      {trace.saves
        .get(index)
        ?.map((c) => (
          <Raw key={c.checkpoint_id} label={'Checkpoint ' + c.seq + ' · by save time'} value={c} />
        ))}
      {index !== count && <Raw label="Station event" value={event} />}
    </div>
  );
}
export function EventList({ events, seek, count, trace }: Context) {
  const [q, filter] = useState(''),
    [scroll, set] = useState(0);
  const box = useRef<HTMLDivElement>(null);
  const list = useMemo(
    () =>
      events.flatMap((e, i) =>
        [e.event_type, human(e.event_type), e.subtask_id, e.component, e.seq]
          .join(' ')
          .toLowerCase()
          .includes(q.toLowerCase())
          ? [i]
          : [],
      ),
    [q, events],
  );
  const start = Math.max(0, Math.floor(scroll / 56) - 3);
  useEffect(() => {
    if (box.current) box.current.scrollTop = Math.max(0, list.indexOf(count - 1) * 56 - 84);
  }, [count, q]);
  return (
    <div className="eventList">
      <input
        aria-label="Search event history"
        placeholder="Find an event, task or number"
        className="field"
        value={q}
        onChange={(e) => filter(e.target.value)}
      />
      <small>{list.length} matches · full recorded timeline</small>
      {trace.afterEnd.map((c) => (
        <Raw key={c.checkpoint_id} label={'Checkpoint ' + c.seq + ' · saved after last event'} value={c} />
      ))}
      <div
        className="virtual"
        ref={box}
        onScroll={(e) => set(e.currentTarget.scrollTop)}
        tabIndex={0}
        aria-label="Recorded events"
        role="region"
      >
        <div style={{ height: list.length * 56, position: 'relative' }}>
          {list.slice(start, start + 22).map((i, k) => (
            <button
              key={events[i].seq}
              aria-current={i + 1 === count ? 'step' : undefined}
              style={{ top: (k + start) * 56 }}
              onClick={() => seek(i + 1)}
            >
              #{events[i].seq} · {human(events[i].event_type)}
              <small>{events[i].subtask_id || human(events[i].component)}</small>
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}
export function Guide({ events, count, trace, seek }: Context) {
  const e = events[count - 1];
  const milestones = useMemo(
    () =>
      Array.from(
        new Set([
          1,
          ...trace.marks.Failure,
          ...trace.marks.Retry,
          ...trace.marks.Replan,
          ...trace.marks.Verification,
          events.length,
        ]),
      ).sort((a, b) => a - b),
    [trace, events.length],
  );
  if (!e) return null;
  const next = nextMark(milestones, count);
  return (
    <div className="guide" aria-live="polite">
      <div>
        <small>
          {count === events.length ? 'End of recording' : 'Event ' + count + ' · ' + human(e.event_type)}
        </small>
        <h2>{story(e)}</h2>
      </div>
      <Comparison event={e} />
      {e.event_type === 'replan_applied' && Array.isArray(e.payload.preserved_subtask_ids) && (
        <b className="good">Preserved · {e.payload.preserved_subtask_ids.join(', ') || 'None'}</b>
      )}
      <button className="btn" onClick={() => seek(next)}>
        {next === 1 ? 'Restart' : 'Next milestone'}
        <ChevronRight />
      </button>
    </div>
  );
}
