import { usePages } from './Pager';
import { Download, FileJson2, FileSpreadsheet, PlayCircle, Workflow } from 'lucide-react';
import React, { useEffect, useState } from 'react';
import { api } from '../api';
import type {
  ArtifactItem,
  CheckpointsSnapshotResponse,
  RunDetailResponse,
  RunSummary,
  VerificationReportResponse,
} from '../types';
import { CopyId, date, domain, duration, Empty, human, mode, Raw, Status, title } from './common';

interface Props {
  runs: RunSummary[];
  selectedRunId: string | null;
  runDetail: RunDetailResponse | null;
  verification: VerificationReportResponse | null;
  checkpoints: CheckpointsSnapshotResponse | null;
  onSelectRun: (runId: string) => void;
  onOpenRunIn: (runId: string, page: 'world' | 'workflows' | 'memory' | 'recovery') => void;
  onNewTask: () => void;
}
function Artifact({ a, id }: { a: ArtifactItem; id: string }) {
  const isJson = a.path.endsWith('.json');
  let json: unknown;
  try {
    json = JSON.parse(a.preview || '');
  } catch {}
  return (
    <section className="artifact">
      <div className="line">
        {isJson ? <FileJson2 className="blue" /> : <FileSpreadsheet className="good" />}
        <b>{a.path}</b>
        <Status value={a.verified ? 'verified' : 'unverified'} />
      </div>
      <small>
        {a.size_bytes != null ? a.size_bytes + ' bytes · ' : ''}
        {a.is_contract_output ? 'Contract output' : 'Workspace file'} · {a.produced_by_subtask}
      </small>
      <details>
        <summary>Preview and SHA-256</summary>
        {json && typeof json === 'object' ? (
          Object.entries(json).map(([k, v]) => (
            <div className="row" key={k}>
              {human(k)}
              <b>{typeof v === 'object' ? JSON.stringify(v) : String(v)}</b>
            </div>
          ))
        ) : (
          <pre>{a.preview || 'No inline preview available'}</pre>
        )}
        {a.sha256_hash && <CopyId value={a.sha256_hash} />}
      </details>
      <a download className="link" href={api.getArtifactDownloadUrl(id, a.artifact_id)}>
        <Download />
        Download
      </a>
    </section>
  );
}
export function RunHistoryView({
  runs,
  selectedRunId,
  runDetail,
  verification,
  checkpoints,
  onSelectRun,
  onOpenRunIn,
  onNewTask,
}: Props) {
  const [q, search] = useState(''),
    [filters, set] = useState<Record<string, string>>({}),
    [sort, order] = useState('Newest');
  const [counts, cache] = useState<Record<string, number>>({});
  const fields = [
    ['domain', 'Domains'],
    ['execution_mode', 'Modes'],
    ['run_status', 'Statuses'],
  ] as const;
  const list = React.useMemo(
    () =>
      runs
        .filter(
          (r) =>
            [r.run_id, r.user_goal, r.scenario_id, r.model_name]
              .join(' ')
              .toLowerCase()
              .includes(q.toLowerCase()) && fields.every(([k]) => !filters[k] || filters[k] === r[k]),
        )
        .sort((a, b) =>
          sort === 'Duration'
            ? (b.elapsed_seconds ?? -1) - (a.elapsed_seconds ?? -1)
            : sort === 'Title'
              ? title(a).localeCompare(title(b))
              : (Date.parse(a.created_at) - Date.parse(b.created_at)) * (sort === 'Newest' ? -1 : 1),
        ),
    [runs, q, filters, sort],
  );
  const { offset, controls } = usePages(
    list.length,
    20,
    JSON.stringify([q, filters, sort]),
    list.findIndex((r) => r.run_id === selectedRunId),
  );
  const visible = React.useMemo(() => list.slice(offset, offset + 20), [list, offset]);
  const finalCounts = React.useRef(new Map<string, string>());
  useEffect(() => {
    let stale = false;
    async function getCounts() {
      for (const r of visible) {
        if (stale) return;
        if (r.completed_at && finalCounts.current.get(r.run_id) === r.completed_at) continue;
        const result = await api.getRunRecovery(r.run_id).catch(() => null);
        if (result && !stale && r.completed_at) finalCounts.current.set(r.run_id, r.completed_at);
        if (result && !stale)
          cache((prev) => ({
            ...prev,
            [r.run_id]: result.recovery_decisions.filter((d) => /retry|repair|replan/.test(d.action)).length,
          }));
      }
    }
    void getCounts();
    return () => {
      stale = true;
    };
  }, [visible]);
  const r = runDetail?.meta.run_id === selectedRunId ? runDetail.meta : null;
  const detail = React.useRef<HTMLDivElement>(null);
  if (!runs.length) return <Empty onNewTask={onNewTask} />;
  return (
    <div className="stack">
      <div className="line">
        <input
          className="field grow"
          placeholder="Search goals, scenarios or IDs"
          value={q}
          onChange={(e) => search(e.target.value)}
        />
        {fields.map(([k, label]) => (
          <select
            className="field"
            key={k}
            aria-label={label}
            value={filters[k] || ''}
            onChange={(e) => set({ ...filters, [k]: e.target.value })}
          >
            <option value="">All {label.toLowerCase()}</option>
            {Array.from(new Set(runs.map((r) => r[k]))).map((v) => (
              <option value={v} key={v}>
                {human(v)}
              </option>
            ))}
          </select>
        ))}
        <select aria-label="Sort" className="field" value={sort} onChange={(e) => order(e.target.value)}>
          {['Newest', 'Oldest', 'Duration', 'Title'].map((v) => (
            <option key={v}>{v}</option>
          ))}
        </select>
      </div>
      <div className="split equal">
        <div>
          {!list.length && <p>No matching runs.</p>}
          {controls}
          {visible.map((x) => (
            <button
              className="record"
              aria-pressed={selectedRunId === x.run_id}
              title={x.user_goal}
              key={x.run_id}
              onClick={() => {
                onSelectRun(x.run_id);
                if (innerWidth < 1101) detail.current?.scrollIntoView();
              }}
            >
              <div className="row">
                <span className="line">
                  <Workflow className="blue" />
                  {domain(x)} · {mode(x)}
                </span>
                <Status value={x.run_status} />
              </div>
              <h3>
                {x.scenario_id ? human(x.scenario_id) + ' · ' : ''}
                {title(x)}
              </h3>
              <small>
                {date(x.created_at)} · {duration(x)} · {x.verified_requirements}/{x.total_requirements}{' '}
                verified · {counts[x.run_id] ?? '—'} retries / replans
              </small>
            </button>
          ))}
        </div>
        <section className="panel stack stickyPane" ref={detail}>
          {r && (
            <React.Fragment key={r.run_id}>
              <div className="row">
                <h2>Run evidence</h2>
                <Status value={r.run_status} />
              </div>
              <p>{r.user_goal}</p>
              <CopyId value={r.run_id} />
              <div className="line">
                <button className="btn primary" onClick={() => onOpenRunIn(r.run_id, 'world')}>
                  <PlayCircle />
                  {['running', 'queued'].includes(r.run_status) ? 'Follow' : 'Replay'} ·{' '}
                  {runDetail?.event_count}
                </button>
                {(['workflows', 'memory', 'recovery'] as const).map((tab) => (
                  <button className="link" key={tab} onClick={() => onOpenRunIn(r.run_id, tab)}>
                    {human(tab)}
                  </button>
                ))}
              </div>
              <p>
                {verification?.goal_verification?.verification.summary || 'No goal verification recorded.'}
              </p>
              <small>
                {checkpoints?.checkpoints.length ?? '—'} checkpoints · {r.model_name || mode(r)} ·{' '}
                {date(r.created_at)}
              </small>
              {runDetail?.artifacts.map((a) => <Artifact key={a.artifact_id} a={a} id={r.run_id} />)}
              <Raw label="Goal verification" value={verification?.goal_verification} />
            </React.Fragment>
          )}
        </section>
      </div>
    </div>
  );
}
