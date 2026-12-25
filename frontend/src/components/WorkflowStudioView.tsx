import { usePages } from './Pager';
import {
  FileCheck,
  Focus,
  FolderTree,
  LocateFixed,
  Lock,
  Scan,
  Search,
  Target,
  ZoomIn,
  ZoomOut,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import type { DerivedRunProjection } from '../state/eventReducer';
import { atEvent } from '../state/playback';
import type { HierarchyResponse, RunDetailResponse, VerificationReportResponse } from '../types';
import { CopyId, Empty, Full, Raw, Status } from './common';

interface Props {
  runDetail: RunDetailResponse | null;
  hierarchy: HierarchyResponse | null;
  verification: VerificationReportResponse | null;
  projection: DerivedRunProjection;
  onNewTask: () => void;
}
import { layout, type Node } from '../state/graph';
import { useMemo } from 'react';

function useGraph(
  goal: string,
  tasks: Parameters<typeof layout>[1],
  groups: Parameters<typeof layout>[2],
  folded: string[],
  vertical: boolean,
) {
  const input = useMemo(
    () => [goal, tasks, groups, folded, vertical] as Parameters<typeof layout>,
    [goal, tasks, groups, folded, vertical],
  );
  const [asyncLayout, save] = useState<{ input: typeof input; graph: ReturnType<typeof layout> }>();
  const sync = useMemo(
    () => (tasks.length < 150 || typeof Worker === 'undefined' ? layout(...input) : undefined),
    [input],
  );
  useEffect(() => {
    if (sync) return;
    const worker = new Worker(new URL('../state/layout.worker.ts', import.meta.url), { type: 'module' });
    worker.onmessage = ({ data }) => save({ input, graph: data });
    worker.onerror = () => save({ input, graph: layout(...input) });
    worker.postMessage(input);
    return () => worker.terminate();
  }, [input, sync]);
  return sync ?? (asyncLayout?.input === input ? asyncLayout.graph : null);
}
const empty: HierarchyResponse['milestones'] = [];
export function WorkflowStudioView({ runDetail, hierarchy, verification, projection, onNewTask }: Props) {
  const [id, pick] = useState('root'),
    [folded, fold] = useState<string[]>([]),
    [search, set] = useState(''),
    [version, change] = useState(-1);
  const [pan, move] = useState({ x: 0, y: 0 }),
    [z, zoom] = useState(1),
    [size, resize] = useState([0, 0]);
  const drag = useRef<number[]>(),
    area = useRef<HTMLDivElement>(null),
    root = useRef<HTMLDivElement>(null);
  const tasks = useMemo(
    () =>
      hierarchy?.requirements ??
      verification?.requirements.map((t) => ({ ...t, required: true, artifact_dependencies: [] })) ??
      [],
    [hierarchy, verification],
  );
  const vertical = size[0] < 640;
  const goal = projection.events.find((e) => e.event_type === 'plan_created')?.payload.goal_summary;
  const graph = useGraph(
    String(goal || runDetail?.meta.user_goal || 'Objective'),
    tasks,
    hierarchy?.milestones ?? empty,
    folded,
    vertical,
  );
  const { nodes, map, width, height } = graph ?? layout('', [], [], [], false);
  const reset = () => {
    move({ x: 0, y: 0 });
    zoom(1);
  };
  useEffect(() => {
    if (!area.current) return;
    const ob = new ResizeObserver(([e]) => resize([e.contentRect.width, e.contentRect.height]));
    ob.observe(area.current);
    return () => ob.disconnect();
  }, [!!runDetail]);
  const scale = Math.min(1.2, size[0] / width, size[1] / height) * z;
  const base = useMemo(() => atEvent(projection.events, projection.events.length), [projection]);
  const verified = useMemo(
    () =>
      new Set(
        verification?.requirements.filter((t) => t.verification_evidence?.passed).map((t) => t.subtask_id),
      ),
    [verification],
  );
  const centerX = width / 2 - pan.x / scale,
    centerY = height / 2 - pan.y / scale;
  const visible =
    nodes.length < 150
      ? nodes
      : nodes.filter(
          (n) =>
            Math.abs(n.x + 128 - centerX) < size[0] / scale / 2 + 322 &&
            Math.abs(n.y + 71 - centerY) < size[1] / scale / 2 + 174,
        );
  const overview = nodes.length >= 150 && scale < 0.38;
  const active = Array.from(base.tasks).find(([, v]) => ['running', 'checking'].includes(v.status))?.[0];
  function focus(n?: Node) {
    if (!n) return;
    pick(n.id);
    const fit = scale / z;
    if (!fit) return;
    zoom(Math.max(1, 1 / fit));
    move({ x: (width / 2 - n.x - 128) * Math.max(1, fit), y: (height / 2 - n.y - 71) * Math.max(1, fit) });
  }
  const selected = map.get(id) ?? nodes[0];
  const req = verification?.requirements.find((t) => t.subtask_id === selected.id);
  const group = hierarchy?.milestones.find((t) => t.milestone_id === selected.id);
  const history = projection.planHistory;
  const index = version < 1 || version >= history.length ? history.length - 1 : version,
    after = history[index],
    before = history[index - 1];
  const { changes, locked } = useMemo(() => {
    const current = new Map(tasks.map((t) => [t.subtask_id, t]));
    function unpack(v: typeof after) {
      const e = projection.events.find(
        (e) =>
          ['plan_created', 'replan_applied'].includes(e.event_type) &&
          Number(e.payload.plan_version ?? e.plan_version) === v.version,
      );
      const details = new Map<string, HierarchyResponse['requirements'][number]>(
        Array.isArray(e?.payload.subtasks) ? e.payload.subtasks.map((t) => [t.subtask_id, t]) : [],
      );
      const starts = new Map<string, number>();
      let inPlan = false;
      for (const event of projection.events) {
        if (event === e) inPlan = true;
        else if (inPlan && ['plan_created', 'replan_applied'].includes(event.event_type)) break;
        if (inPlan && event.event_type === 'subtask_started' && event.subtask_id)
          starts.set(event.subtask_id, 1 + (starts.get(event.subtask_id) ?? 0));
      }
      return v.subtaskIds.map((id) => {
        const task =
          details.get(id) ?? (v.version === runDetail?.meta.plan_version ? current.get(id) : undefined);
        return {
          id,
          title: task?.title ?? id,
          requirement: task?.requirement_id,
          depends: task?.depends_on,
          required: task?.required,
          starts: starts.get(id) ?? 0,
        };
      });
    }
    const prior = before ? unpack(before) : [];
    const latest = before && after ? unpack(after) : [];
    const ids = new Map(latest.map((t) => [t.id, t]));
    const requirements = new Map(latest.filter((t) => t.requirement).map((t) => [t.requirement, t]));
    const used = new Set<string>();
    type Item = (typeof latest)[number];
    const pairs: { a?: Item; b?: Item }[] = prior.map((a) => {
      const b = ids.get(a.id) ?? (a.requirement ? requirements.get(a.requirement) : undefined);
      if (b && !used.has(b.id)) {
        used.add(b.id);
        return { a, b };
      }
      return { a };
    });
    for (const b of latest) if (!used.has(b.id)) pairs.push({ b });
    return { changes: pairs, locked: new Set(after?.preservedIds) };
  }, [projection.events, before, after, tasks, runDetail?.meta.plan_version]);
  const revisions = usePages(changes.length, 32, String(index));
  const obligations = usePages(tasks.length, 32, String(runDetail?.meta.run_id));
  const matches = (n: Node) =>
    [n.id, n.title, n.task?.requirement_id, n.status].join(' ').toLowerCase().includes(search.toLowerCase());
  if (!runDetail) return <Empty onNewTask={onNewTask} />;
  return (
    <div className="stack">
      <div ref={root} className="graphSpace">
        <div className="line tools">
          <input
            className="field grow"
            placeholder="Find a task, status or requirement"
            value={search}
            onChange={(e) => {
              set(e.target.value);
              if (!e.target.value) reset();
            }}
            onKeyDown={(e) => {
              if (e.key === 'Enter') focus(nodes.find(matches));
            }}
          />
          <button
            className="btn"
            title="Focus search result"
            disabled={!nodes.some(matches)}
            onClick={() => focus(nodes.find(matches))}
          >
            <Search />
          </button>
          <button
            className="btn"
            disabled={!active || !map.has(active)}
            onClick={() => focus(map.get(active!))}
          >
            <LocateFixed />
            Active task
          </button>
          <button className="btn" title="Zoom out" onClick={() => zoom(Math.max(0.4, z * 0.8))}>
            <ZoomOut />
          </button>
          <button className="btn" title="Fit graph" onClick={reset}>
            <Scan />
          </button>
          <button
            className="btn"
            title="Zoom in"
            onClick={() => zoom(Math.min(Math.max(6, (z / scale) * 2), z * 1.25))}
          >
            <ZoomIn />
          </button>
          <Full target={root} />
        </div>
        <div
          className="graphArea"
          ref={area}
          onPointerDown={(e) => {
            if (!(e.target as HTMLElement).closest('button')) {
              drag.current = [e.clientX - pan.x, e.clientY - pan.y];
              e.currentTarget.setPointerCapture(e.pointerId);
            }
          }}
          onPointerMove={(e) => {
            const p = drag.current;
            if (p && e.buttons) move({ x: e.clientX - p[0], y: e.clientY - p[1] });
          }}
          onPointerUp={() => (drag.current = undefined)}
        >
          {!graph && <span>Arranging dependencies…</span>}
          {overview && (
            <button className="btn overviewFocus" onClick={() => focus(selected)}>
              Explore {nodes.length} nodes
            </button>
          )}
          <div
            className="map"
            style={{
              width,
              height,
              left: (size[0] - width) / 2 + pan.x,
              top: (size[1] - height) / 2 + pan.y,
              transform: 'scale(' + scale + ')',
            }}
          >
            <svg width={width} height={height} className="edges">
              {!overview &&
                visible.flatMap((n) =>
                  n.parents.map((key) => {
                    const a = map.get(key);
                    if (!a) return null;
                    const start = a.x + 256,
                      end = n.x,
                      y = a.y + 71,
                      b = n.y + 71;
                    return (
                      <g
                        key={n.id + key}
                        stroke={id === key || id === n.id ? '#ff9966' : '#70809b'}
                        strokeWidth="2"
                        fill="none"
                      >
                        <path
                          d={
                            vertical
                              ? `M${a.x + 128} ${a.y + 142} C${a.x + 128} ${a.y + 170} ${n.x + 128} ${n.y - 28} ${n.x + 128} ${n.y}m-5 -7 5 7 5 -7`
                              : `M${start} ${y} C${start + 38} ${y} ${end - 38} ${b} ${end} ${b}m-8 -5 7 5 -7 5`
                          }
                        />
                      </g>
                    );
                  }),
                )}
              {overview && (
                <path
                  fill="#69a5ed"
                  d={nodes.map((n) => 'M' + n.x + ' ' + n.y + 'h256v142h-256z').join('')}
                />
              )}
            </svg>
            {!overview &&
              visible.map((n) => {
                const locked = n.status === 'completed' && verified.has(n.id);
                const Icon =
                  n.kind === 'goal' ? Target : n.kind === 'group' ? FolderTree : locked ? Lock : FileCheck;
                return (
                  <button
                    key={n.id}
                    title={n.title}
                    className={'node ' + (n.id === id ? 'chosen ' : '') + (active === n.id ? 'running' : '')}
                    style={{ left: n.x, top: n.y, opacity: matches(n) ? 1 : 0.32 }}
                    onClick={() => pick(n.id)}
                    onDoubleClick={() => focus(n)}
                  >
                    <div className="row">
                      <Icon className={locked ? 'good' : 'blue'} />
                      <Status value={n.status} />
                    </div>
                    <b>{n.title}</b>
                    <small>
                      {n.task
                        ? (n.task.required ? 'Required' : 'Optional') +
                          ' · ' +
                          n.task.attempts +
                          (n.task.attempts === 1 ? ' attempt' : ' attempts')
                        : n.kind === 'goal'
                          ? 'Plan v' + runDetail.meta.plan_version
                          : 'Milestone'}
                    </small>
                  </button>
                );
              })}
          </div>
          {nodes.length > 5 && nodes.length < 150 && (
            <div className="mini">
              {nodes.map((n) => (
                <button
                  key={n.id}
                  title={n.title}
                  onClick={() => focus(n)}
                  style={{
                    left: (n.x / width) * 100 + '%',
                    top: (n.y / height) * 100 + '%',
                    width: (256 / width) * 100 + '%',
                    height: (142 / height) * 100 + '%',
                    background: n.id === id ? '#ff935e' : '#8395ad',
                  }}
                />
              ))}
            </div>
          )}
        </div>
        <div className="nodeDetail">
          <div className="row">
            <h3>{selected.kind === 'goal' ? runDetail.meta.user_goal : selected.title}</h3>
            <div className="line">
              <button className="btn" onClick={() => focus(selected)}>
                <Focus />
                Focus
              </button>
              {group && (
                <button
                  className="btn"
                  onClick={() => {
                    fold(folded.includes(id) ? folded.filter((k) => k !== id) : [...folded, id]);
                    reset();
                  }}
                >
                  {folded.includes(id) ? 'Expand' : 'Collapse'}
                </button>
              )}
            </div>
          </div>
          {req && (
            <>
              <p>
                {req.description} {req.blocker_reason}
              </p>
              <div className="line">
                {req.requirement_id && <CopyId value={req.requirement_id} />}
                {req.depends_on.map((d) => (
                  <button key={d} className="link" onClick={() => focus(map.get(d))}>
                    Needs {d} <Status value={map.get(d)?.status ?? 'unknown'} />
                  </button>
                ))}
                {selected.task?.artifact_dependencies.map((a) => <span key={a}>Input · {a}</span>)}
                {verification?.artifacts
                  .filter((a) => a.produced_by_subtask === id)
                  .map((a) => <span key={a.path}>Output · {a.path}</span>)}
              </div>
            </>
          )}
          <Raw
            label={req ? 'Attempts and verification' : group ? 'Milestone details' : 'Acceptance contract'}
            value={req ?? group ?? verification?.acceptance_contract}
          />
        </div>
      </div>
      {before && after && (
        <section className="panel stack">
          <div className="row">
            <h2>Plan revisions</h2>
            <select
              aria-label="Revision"
              className="field"
              value={index}
              onChange={(e) => change(+e.target.value)}
            >
              {history.map(
                (v, i) =>
                  i > 0 && (
                    <option key={i} value={i}>
                      Version {history[i - 1].version} → {v.version}
                    </option>
                  ),
              )}
            </select>
          </div>
          <div className="revisionFlow" key={after.version}>
            <div className="row">
              <b>
                v{before.version} · {before.subtaskIds.length} tasks
              </b>
              <span className="good">
                <Lock /> {after.preservedIds.length} preserved
              </span>
              <b>
                v{after.version} · {after.subtaskIds.length} tasks
              </b>
            </div>
            <div className="diff">
              <span>Before · v{before.version}</span>
              <span>Change</span>
              <span>After · v{after.version}</span>
            </div>
            {revisions.controls}
            {changes.slice(revisions.offset, revisions.offset + 32).map(({ a, b }) => {
              const label = !a
                ? 'Added'
                : !b
                  ? a.required === false
                    ? 'Optional removed'
                    : 'Removed'
                  : locked.has(b.id)
                    ? 'Preserved'
                    : a.id !== b.id || a.title !== b.title || String(a.depends) !== String(b.depends)
                      ? 'Revised'
                      : 'Retained';
              return (
                <button
                  key={a ? 'prior-' + a.id : 'new-' + b?.id}
                  className="diff revision"
                  data-change={label}
                  disabled={!b || !map.has(b.id)}
                  onClick={() => {
                    if (b) {
                      focus(map.get(b.id));
                      root.current?.scrollIntoView({ block: 'nearest' });
                    }
                  }}
                >
                  <span>
                    {a?.title || '—'}
                    {a && (
                      <small>
                        {a.starts} recorded {a.starts === 1 ? 'start' : 'starts'}
                      </small>
                    )}
                    {a?.depends?.length ? <small>After {a.depends.join(', ')}</small> : null}
                  </span>
                  <strong className={label === 'Preserved' ? 'good' : 'warn'}>{label}</strong>
                  <span>
                    {b?.title || '—'}
                    {b && (
                      <small>
                        {b.starts} recorded {b.starts === 1 ? 'start' : 'starts'}
                      </small>
                    )}
                  </span>
                </button>
              );
            })}
          </div>
          <details>
            <summary>Current obligations and invalidations</summary>
            {obligations.controls}
            {tasks.slice(obligations.offset, obligations.offset + 32).map((t) => (
              <div key={t.subtask_id} className="row">
                {t.title}
                <span>
                  {t.required ? 'Required' : 'Optional'} · {t.status}
                </span>
              </div>
            ))}
            {projection.events
              .filter((e) => e.event_type.includes('invalidat') || e.payload.invalidated_subtask_ids)
              .map((e) => (
                <Raw key={e.seq} value={e.payload} label={'Event ' + e.seq} />
              ))}
          </details>
        </section>
      )}
    </div>
  );
}
