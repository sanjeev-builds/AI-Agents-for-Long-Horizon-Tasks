import { useState } from 'react';
import { Archive, Database, FileCheck, FileText, Layers, ArrowRight } from 'lucide-react';
import type {
  MemorySnapshotResponse,
  CheckpointsSnapshotResponse,
  VerificationReportResponse,
  LogEntryEvent,
} from '../types';
import { CopyId, Raw, human, Status } from './common';
import { atEvent } from '../state/playback';
type RecordItem = MemorySnapshotResponse['records'][number];
type Save = CheckpointsSnapshotResponse['checkpoints'][number];
export function Atlas({
  record,
  records,
  checkpoints,
  verification,
  select,
}: {
  record: RecordItem;
  records: RecordItem[];
  checkpoints: Save[];
  verification: VerificationReportResponse | null;
  select: (id: string) => void;
}) {
  const [choice, pick] = useState('');
  const paths = Object.keys(record.artifact_hashes ?? {});
  const file = paths.includes(choice) ? choice : paths[0];
  const hash = record.artifact_hashes?.[file];
  const artifact = verification?.artifacts.find((a) => a.path === file);
  const goalMatch =
    hash &&
    (hash === verification?.goal_verification?.source_sha256 ||
      hash === verification?.goal_verification?.output_sha256);
  const related = records.filter(
    (m) =>
      m !== record &&
      ((hash && m.artifact_hashes?.[file] === hash) ||
        (record.requirement_id && m.requirement_id === record.requirement_id)),
  );
  const saves = hash ? checkpoints.filter((c) => c.artifact_hashes?.[file] === hash) : [];
  return (
    <section className="panel stack atlas">
      <div className="row">
        <h2>Memory Atlas</h2>
        <small>Links use exact requirement IDs or matching file digests</small>
      </div>
      <div className="atlasFlow">
        <div className="source">
          <Layers />
          <b>{human(record.category)}</b>
          <small>{record.provenance}</small>
          <Status value={record.invalidated ? 'invalidated' : record.verified ? 'verified' : 'unverified'} />
        </div>
        <ArrowRight />
        <div className="paths">
          {record.requirement_id && (
            <div>
              <FileCheck />
              {record.requirement_id}
            </div>
          )}
          {paths.map((p) => (
            <button className="btn" key={p} aria-pressed={p === file} onClick={() => pick(p)}>
              <FileText />
              {p}
            </button>
          ))}
          {!paths.length && !record.requirement_id && (
            <small>No stored requirement or artifact references</small>
          )}
        </div>
        {hash && (
          <>
            <ArrowRight />
            <div className="source">
              <Archive />
              <b>{saves.length} matching checkpoints</b>
              <small>{saves.map((c) => '#' + c.seq).join(' · ')}</small>
              <small>
                {artifact?.sha256_hash
                  ? artifact.sha256_hash === hash
                    ? 'Current artifact digest matches'
                    : 'Current artifact digest differs'
                  : 'No current digest available'}
              </small>
              {goalMatch && <Raw label="Linked goal evidence" value={verification?.goal_verification} />}
            </div>
          </>
        )}
      </div>
      {hash && <CopyId value={hash} />}
      {related.length > 0 && (
        <div className="line">
          <span className="dim">Related records</span>
          {related.slice(0, 12).map((m) => (
            <button className="btn" key={m.memory_id} title={m.content} onClick={() => select(m.memory_id)}>
              <Database />
              {human(m.category)} ·{' '}
              {hash && m.artifact_hashes?.[file] === hash ? 'Same digest' : 'Same requirement'} ·{' '}
              {m.memory_id.slice(-5)}
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
export function Restore({
  points,
  index,
  events,
  replay,
}: {
  points: Save[];
  index: number;
  events: LogEntryEvent[];
  replay: (n: number) => void;
}) {
  const [reference, compare] = useState(-1);
  const to = points[index];
  if (!to) return null;
  const start = reference >= index || reference < 0 ? index - 1 : reference;
  const from = points[start];
  const position = (c: Save | undefined) => {
    if (!c) return 0;
    const last = events.findIndex((e) => Date.parse(e.timestamp) > Date.parse(c.created_at));
    return last < 0 ? events.length : last;
  };
  const before = position(from),
    after = position(to);
  const first = atEvent(events, before),
    last = atEvent(events, after);
  const history = events.slice(before, after);
  const preserved = Array.from(first.tasks).filter(
    ([k, t]) => t.status === 'verified' && last.tasks.get(k)?.status === 'verified',
  );
  const lost = history.filter((e) => e.event_type.includes('invalidat') || e.payload.invalidated_subtask_ids);
  const hashes = Object.entries(to.artifact_hashes ?? {});
  const resume = history.filter(
    (e) => e.event_type === 'task_resuming' || e.event_type === 'checkpoint_restored',
  );
  return (
    <div className="restore stack">
      <div className="row">
        <label>
          Compare from{' '}
          <select
            className="field"
            value={start}
            disabled={!index}
            onChange={(e) => compare(+e.target.value)}
          >
            {!index && <option value={-1}>Start</option>}
            {points.slice(0, index).map((c, i) => (
              <option key={c.checkpoint_id} value={i}>
                Save {c.seq}
              </option>
            ))}
          </select>
        </label>
        <ArrowRight />
        <b>Save {to.seq}</b>
      </div>
      <div className="restoreSteps" key={to.checkpoint_id}>
        {Array.from(last.tasks, ([id, t]) => (
          <div key={id} className="row">
            <b>{t.title}</b>
            <div className="line">
              <Status value={first.tasks.get(id)?.status ?? 'absent'} />
              <ArrowRight />
              <Status value={t.status} />
            </div>
          </div>
        ))}
        {!last.tasks.size && <small>No task state reconstructed at this save.</small>}
      </div>
      <small>
        Reconstructed by save time through event {after}. {preserved.length} previously verified tasks remain
        verified.
      </small>
      {hashes.map(([path, sha]) => (
        <div className="row" key={path}>
          <span>{path}</span>
          <b>
            {!from?.artifact_hashes?.[path]
              ? 'First seen in comparison'
              : from.artifact_hashes[path] === sha
                ? 'Unchanged'
                : 'Changed'}
          </b>
        </div>
      ))}
      {lost.map((e) => (
        <Raw key={e.seq} label={'Invalidation · #' + e.seq} value={e.payload} />
      ))}
      {resume.map((e) => (
        <Raw key={e.seq} label={'Resume · #' + e.seq} value={e.payload} />
      ))}
      {!resume.length && <small>No restore event in this interval.</small>}
      {Object.keys(from?.artifact_hashes ?? {})
        .filter((path) => !to.artifact_hashes?.[path])
        .map((path) => (
          <div key={path} className="row">
            <span>{path}</span>
            <b>Absent from selected save</b>
          </div>
        ))}
      <details>
        <summary>
          Budget at {from ? 'save ' + from.seq : 'start'} → save {to.seq}
        </summary>
        {Object.entries(to.budget_snapshot).map(([key, value]) => (
          <div className="row" key={key}>
            <span>{human(key)}</span>
            <b>
              {String(from?.budget_snapshot[key] ?? '—')} → {String(value)}
            </b>
          </div>
        ))}
      </details>
      <button disabled={!after} className="btn" onClick={() => replay(after)}>
        Replay from save {to.seq}
      </button>
    </div>
  );
}
