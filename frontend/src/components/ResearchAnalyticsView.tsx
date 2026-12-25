import { ExperimentFigure } from './ExperimentFigure';
import { Download } from 'lucide-react';
import { useState } from 'react';
import { rowsToCsv, triggerFileDownload } from '../state/metrics';
import type { BenchmarkResponse, Phase2BenchmarkResponse } from '../types';
import { date, human, Raw, Status } from './common';

interface Props {
  benchmarks: BenchmarkResponse | null;
  phase2Benchmarks?: Phase2BenchmarkResponse | null;
  onNotify?: (title: string, detail?: string) => void;
}
type Live = NonNullable<Phase2BenchmarkResponse['live_llm_slice']>;
const tabs = ['Phase II ablation', 'Phase I pilot', 'Historical live', 'Post-fix live'];
const charts = [
  ['Verified and claimed', 'verified_completions', 'claimed_completions'],
  ['False acceptances and recoveries', 'false_acceptances', 'recoveries_succeeded'],
  ['Average runtime (ms)', 'avg_runtime_ms'],
  ['Average tool calls', 'avg_tool_calls'],
  ['Repeated completed tasks', 'repeated_completed_subtasks'],
  ['Checkpoint recoveries', 'checkpoint_recoveries'],
  ['Wasted retries', 'wasted_permanent_retries'],
  ['Average model requests', 'avg_llm_requests'],
  ['Failures detected and injected', 'failures_detected', 'failures_injected'],
];
export function ResearchAnalyticsView({ benchmarks, phase2Benchmarks, onNotify }: Props) {
  const [tab, switchTo] = useState(phase2Benchmarks?.phase2_ablation ? 0 : 1),
    [metric, choose] = useState(0),
    [q, search] = useState(''),
    [post, load] = useState<Live>(),
    [error, report] = useState('');
  const p2 = phase2Benchmarks?.phase2_ablation,
    live = tab === 3 ? post : phase2Benchmarks?.live_llm_slice;
  const dataset = tab > 1 ? live : tab === 0 ? p2 : benchmarks;
  const all = tab === 0 ? (p2?.summary ?? []) : (benchmarks?.summary ?? []);
  const proposal = all.find((r) => ['proposed_aaflht', 'E_phase2_aaflht'].includes(r.config_id));
  const matches = (v: string) => v.toLowerCase().includes(q.toLowerCase());
  const rows = all.filter((r) => matches(r.label + ' ' + r.config_id));
  const results =
    live?.results.filter((r) => matches(r.task_id + ' ' + r.domain + ' ' + r.overall_status)) ?? [];
  const columns = charts[metric].slice(1);
  const value = (r: object, k: string) => Number((r as Record<string, unknown>)[k]);
  const max = Math.max(1, ...all.flatMap((r) => columns.map((k) => value(r, k))));
  const csv: Record<string, unknown>[] = tab > 1 ? results : rows.map((r) => ({ ...r }));
  async function importFile(file?: File) {
    if (!file) return;
    report('');
    load(undefined);
    try {
      const bytes = await file.arrayBuffer();
      const digest = Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256', bytes)), (b) =>
        b.toString(16).padStart(2, '0'),
      ).join('');
      if (digest !== '57ce14a7e2c5f5b487fef0a506a4b7b2b9055100aefbc293aef526831bd94a3b') throw Error();
      load(JSON.parse(new TextDecoder().decode(bytes)));
    } catch {
      report('Could not verify the selected file against the December audit digest.');
    }
  }
  return (
    <div className="stack">
      <div className="tabs">
        {tabs.map((t, i) => (
          <button
            key={t}
            aria-pressed={i === tab}
            onClick={() => {
              switchTo(i);
              choose(0);
              search('');
            }}
          >
            {t}
          </button>
        ))}
      </div>
      {tab === 3 && !post ? (
        <div className="panel stack">
          <h2>Post-fix audit</h2>
          <p>
            The benchmark API exposes only the original live evaluation. Select the separate audit file to
            check its digest and view it locally.
          </p>
          <code>artifacts/phase2-adversarial-audit-20261224/live_validation_post_fix.json</code>
          <input
            aria-label="Verified audit file"
            type="file"
            accept=".json"
            onChange={(e) => importFile(e.target.files?.[0])}
          />
          {error && (
            <p role="alert" className="bad">
              {error}
            </p>
          )}
        </div>
      ) : !dataset ? (
        <p>No recorded experiment available.</p>
      ) : (
        <>
          <section className="panel stack">
            <div className="row">
              <h2>{tab > 1 ? live?.model : proposal?.label || tabs[tab]}</h2>
              <small>
                {dataset.generated_at && date(dataset.generated_at)} · {human(dataset.mode)}
              </small>
            </div>
            {tab > 1 && live ? (
              <div className="figures">
                <div>
                  <small>Verified tasks</small>
                  <strong className="good">
                    {live.verified_completions} / {live.trials}
                  </strong>
                </div>
                <div>
                  <small>Tokens across trials</small>
                  <strong>{live.results.reduce((a, r) => a + r.total_tokens, 0).toLocaleString()}</strong>
                </div>
                <div>
                  <small>Summed runtime</small>
                  <strong>{live.results.reduce((a, r) => a + r.duration_seconds, 0).toFixed(2)} s</strong>
                </div>
              </div>
            ) : (
              proposal && (
                <div className="figures">
                  <div>
                    <small>Verified trials</small>
                    <strong className="accent">
                      {proposal.verified_completions} / {proposal.trials}
                    </strong>
                  </div>
                  <div>
                    <small>False acceptances</small>
                    <strong>{proposal.false_acceptances}</strong>
                  </div>
                  <div>
                    <small>Successful recoveries</small>
                    <strong>{proposal.recoveries_succeeded}</strong>
                  </div>
                  <div>
                    <small>Mean runtime</small>
                    <strong>{proposal.avg_runtime_ms.toFixed(2)} ms</strong>
                  </div>
                </div>
              )
            )}
            <p>
              {tab > 1 ? 'Local model evaluation. ' : 'Controlled scripted trials. '}These small samples
              describe this experiment only. Docker runtime validation remains incomplete.
            </p>
          </section>
          <div className="line">
            <input
              aria-label="Filter experiment"
              className="field grow"
              placeholder={tab > 1 ? 'Filter tasks or outcomes' : 'Filter configurations'}
              value={q}
              onChange={(e) => search(e.target.value)}
            />
            {tab < 2 && (
              <select
                aria-label="Chart metric"
                className="field"
                value={metric}
                onChange={(e) => choose(+e.target.value)}
              >
                {charts.map(
                  ([label, k], i) =>
                    all[0] &&
                    k in all[0] && (
                      <option value={i} key={k}>
                        {label}
                      </option>
                    ),
                )}
              </select>
            )}
            <button
              className="btn"
              disabled={!csv.length}
              onClick={() =>
                triggerFileDownload(
                  'experiment-' + tab + '.csv',
                  rowsToCsv(Object.keys(csv[0]), csv),
                  'text/csv',
                )
              }
            >
              <Download />
              CSV
            </button>
            <button
              className="btn"
              onClick={() => {
                triggerFileDownload(
                  'experiments.json',
                  JSON.stringify(
                    {
                      phase1: benchmarks,
                      phase2_ablation: p2,
                      historical: phase2Benchmarks?.live_llm_slice,
                      post_fix: post,
                    },
                    null,
                    2,
                  ),
                  'application/json',
                );
                onNotify?.('Research export ready');
              }}
            >
              All JSON
            </button>
          </div>
          <ExperimentFigure
            key={tab}
            title={tabs[tab]}
            stamp={dataset.generated_at}
            rows={rows}
            trials={results}
            live={tab > 1}
            proposed={proposal}
          />
          <section className="panel stack">
            {tab < 2 ? (
              <>
                <div className="line">
                  {columns.map((k, i) => (
                    <span key={k}>
                      <i style={{ color: i ? 'var(--violet)' : 'var(--blue)' }} />
                      {human(k)}
                    </span>
                  ))}
                  <span>
                    <i className="accent" />
                    Proposed
                  </span>
                </div>
                {rows.map((r) => (
                  <div key={r.config_id} className="chartRow">
                    <div className={proposal === r ? 'accent' : ''}>
                      {r.label}
                      <small>{r.trials} trials</small>
                    </div>
                    <div>
                      {columns.map((k, i) => {
                        const n = value(r, k),
                          v = metric === 0 ? n / r.trials : n / max;
                        return (
                          <div
                            key={k}
                            className="barRow"
                            title={r.label + ' · ' + human(k) + ' · ' + n + ' across ' + r.trials + ' trials'}
                          >
                            <div>
                              <span
                                style={{
                                  width: v * 100 + '%',
                                  background: i
                                    ? 'var(--violet)'
                                    : r === proposal
                                      ? 'var(--brand)'
                                      : 'var(--blue)',
                                }}
                              />
                            </div>
                            <b>
                              {+n.toFixed(2)}
                              {metric === 0 ? ' / ' + r.trials : k === 'avg_runtime_ms' ? ' ms' : ''}
                            </b>
                          </div>
                        );
                      })}
                    </div>
                  </div>
                ))}
              </>
            ) : (
              results.map((r) => (
                <div className="chartRow" key={r.task_id}>
                  <div>
                    <h3>{r.task_id}</h3>
                    <Status value={r.overall_status} />
                  </div>
                  <div>
                    {(['duration_seconds', 'total_tokens'] as const).map((k, i) => (
                      <div className="barRow" key={k} title={human(k) + ' · ' + r[k]}>
                        <div>
                          <span
                            style={{
                              width: (100 * r[k]) / Math.max(1, ...live!.results.map((x) => x[k])) + '%',
                              background: i ? 'var(--violet)' : 'var(--blue)',
                            }}
                          />
                        </div>
                        <b>
                          {r[k]} {i ? 'tokens' : 's'}
                        </b>
                      </div>
                    ))}
                    <small>
                      {r.llm_requests} requests · {r.total_tool_calls} tools · {r.replan_count} replans
                    </small>
                  </div>
                </div>
              ))
            )}
            {!csv.length && <p>No matching records.</p>}
          </section>
          <Raw label="Filtered raw measurements" value={csv} />
          {tab === 1 && (
            <Raw
              label="Individual pilot trials"
              value={benchmarks?.trials?.filter((t) => rows.some((r) => r.config_id === t.config_id))}
            />
          )}
          <Raw label="Original experiment" value={dataset} />
        </>
      )}
    </div>
  );
}
