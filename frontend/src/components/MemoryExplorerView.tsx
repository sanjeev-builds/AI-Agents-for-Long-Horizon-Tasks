import { useMemo } from 'react';
import { usePages } from './Pager';
import { Atlas } from './Lineage';
import { Activity, BookOpen, Boxes, BrainCircuit, Database, Layers } from 'lucide-react';
import { useState } from 'react';
import type { MemorySnapshotResponse, RunDetailResponse, VerificationReportResponse } from '../types';
import { CopyId, date, Empty, human, Raw, Status } from './common';

interface Props {
  runDetail: RunDetailResponse | null;
  memory: MemorySnapshotResponse | null;
  verification: VerificationReportResponse | null;
  onNewTask: () => void;
  checkpoints: import('../types').CheckpointsSnapshotResponse | null;
  alternative?: import('../types').RunSummary;
  onSwitch: (id: string) => void;
}
const layers = ['all', 'working', 'episodic', 'semantic', 'procedural'];
export function MemoryExplorerView({
  memory,
  runDetail,
  verification,
  onNewTask,
  checkpoints,
  alternative,
  onSwitch,
}: Props) {
  const [q, search] = useState(''),
    [layer, filter] = useState('all'),
    [trust, set] = useState('all'),
    [start, since] = useState(''),
    [end, until] = useState(''),
    [key, pick] = useState('');
  const records = memory?.records ?? [];
  const status = (m: (typeof records)[number]) =>
    m.invalidated ? 'invalidated' : m.verified ? 'verified' : 'unverified';
  const list = useMemo(
    () =>
      records
        .filter(
          (m) =>
            (layer === 'all' || layer === m.category) &&
            (trust === 'all' || trust === status(m) || trust === m.trust_level) &&
            (!start || new Date(m.created_at) >= new Date(start + 'T00:00')) &&
            (!end || new Date(m.created_at) <= new Date(end + 'T23:59:59.999')) &&
            (!q || JSON.stringify(m).toLowerCase().includes(q.toLowerCase())),
        )
        .sort((a, b) => Date.parse(b.created_at) - Date.parse(a.created_at)),
    [memory, q, layer, trust, start, end],
  );
  const { offset, controls, locate } = usePages(
    list.length,
    24,
    JSON.stringify([runDetail?.meta.run_id, q, layer, trust, start, end]),
    list.findIndex((m) => m.memory_id === key),
  );
  const visible = list.slice(offset, offset + 24);
  const selected = visible.find((m) => m.memory_id === key) ?? visible[0];
  const req = selected?.requirement_id
    ? verification?.requirements.find((t) => t.requirement_id === selected.requirement_id)
    : null;
  if (!runDetail) return <Empty onNewTask={onNewTask} />;
  const legacy =
    runDetail.is_historical_replay &&
    runDetail.state &&
    memory &&
    checkpoints &&
    !checkpoints.checkpoints.length &&
    !('contract_version' in (runDetail.state ?? {}));
  return (
    <div className="stack">
      <div className="tabs">
        {layers.map((l, i) => {
          const Icon = [Layers, Activity, BookOpen, BrainCircuit, Boxes][i];
          return (
            <button key={l} aria-pressed={l === layer} onClick={() => filter(l)}>
              <Icon />
              {human(l)}{' '}
              <small>{l === 'all' ? records.length : records.filter((m) => m.category === l).length}</small>
            </button>
          );
        })}
      </div>
      {!records.length ? (
        <section className="panel stack">
          <Database className="blue" />
          <h2>
            {!memory ? 'Memory unavailable' : legacy ? 'Historical run · Phase I format' : 'No saved memory'}
          </h2>
          <p>
            {memory
              ? 'This run contains no Phase II memory records. Working memory may be cleared after a task finishes.'
              : 'The memory endpoint did not return a snapshot.'}
          </p>
          <div className="line">
            {alternative && alternative.run_id !== runDetail.meta.run_id && (
              <button className="btn" onClick={() => onSwitch(alternative.run_id)}>
                Open recorded memory · {date(alternative.created_at)}
              </button>
            )}
            <button className="btn primary" onClick={onNewTask}>
              New Workflow
            </button>
          </div>
        </section>
      ) : (
        <>
          <div className="line">
            <input
              className="field grow"
              placeholder="Search records, tags or hashes"
              value={q}
              onChange={(e) => search(e.target.value)}
            />
            <select aria-label="Trust" className="field" value={trust} onChange={(e) => set(e.target.value)}>
              {[
                ...new Set([
                  'all',
                  'verified',
                  'unverified',
                  'invalidated',
                  ...records.map((m) => m.trust_level),
                ]),
              ].map((v) => (
                <option value={v} key={v}>
                  {v === 'all' ? 'All trust levels' : human(v)}
                </option>
              ))}
            </select>
            <label>
              From{' '}
              <input type="date" className="field" value={start} onChange={(e) => since(e.target.value)} />
            </label>
            <label>
              To <input type="date" className="field" value={end} onChange={(e) => until(e.target.value)} />
            </label>
          </div>
          {selected && (
            <Atlas
              record={selected}
              records={records}
              checkpoints={checkpoints?.checkpoints ?? []}
              verification={verification}
              select={(id) => {
                filter('all');
                search('');
                set('all');
                since('');
                until('');
                locate(list.findIndex((m) => m.memory_id === id));
                pick(id);
              }}
            />
          )}
          <div className="split equal">
            <div>
              {!list.length && (
                <p>{layer === 'working' ? 'Working memory is temporary. ' : ''}No matching records.</p>
              )}
              {controls}
              {visible.map((m) => (
                <button
                  key={m.memory_id}
                  className="record"
                  aria-pressed={selected === m}
                  onClick={() => pick(m.memory_id)}
                >
                  <div className="row">
                    <b
                      style={{
                        color:
                          'var(--' +
                          ['brand', 'blue', 'warn', 'teal', 'violet'][layers.indexOf(m.category)] +
                          ')',
                      }}
                    >
                      {human(m.category)}
                    </b>
                    <Status value={status(m)} />
                  </div>
                  <span>{m.content}</span>
                  <small>{date(m.created_at)}</small>
                </button>
              ))}
            </div>
            {selected && (
              <div className="panel stack stickyPane" key={selected.memory_id}>
                <h2>Record provenance</h2>
                <CopyId value={selected.memory_id} />
                <p>{selected.content}</p>
                <div className="lineage">
                  <div>
                    <small>Source · {human(selected.trust_level)}</small>
                    {selected.provenance}
                  </div>
                  {selected.invalidation_reason && <div className="bad">{selected.invalidation_reason}</div>}
                  {selected.requirement_id && (
                    <div>
                      <small>Requirement · current plan</small>
                      {req?.title}
                      <br />
                      <CopyId value={selected.requirement_id} />
                    </div>
                  )}
                  {req?.verification_evidence &&
                    selected.verified &&
                    selected.provenance.split(':').includes(req.subtask_id) && (
                      <div>
                        <Raw label="Requirement verification" value={req.verification_evidence} />
                      </div>
                    )}
                  {Object.entries(selected.artifact_hashes ?? {}).map(([path, hash]) => (
                    <div key={path}>
                      <small>Source artifact · SHA-256</small>
                      <b>{path}</b>
                      <CopyId value={hash} />
                      <small>
                        {checkpoints?.checkpoints
                          .filter((c) => c.artifact_hashes?.[path] === hash)
                          .map((c) => 'Checkpoint ' + c.seq)
                          .join(' · ')}
                      </small>
                    </div>
                  ))}
                </div>
                <Raw label="Complete provenance" value={selected} />
              </div>
            )}
          </div>
        </>
      )}
    </div>
  );
}
