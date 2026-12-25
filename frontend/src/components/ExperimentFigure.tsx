import { useRef, useState } from 'react';
import { Download } from 'lucide-react';
import { triggerFileDownload } from '../state/metrics';
import type { BenchmarkConfigStats, Phase2BenchmarkResponse } from '../types';
type Config =
  | BenchmarkConfigStats
  | NonNullable<Phase2BenchmarkResponse['phase2_ablation']>['summary'][number];
type Trial = NonNullable<Phase2BenchmarkResponse['live_llm_slice']>['results'][number];
const columns = ['Verified', 'Claimed', 'False accepts', 'Recoveries', 'Tool calls¹', 'Runtime¹ ms'];
const numbers = (r: Config) => [
  r.verified_completions,
  r.claimed_completions,
  r.false_acceptances,
  r.recoveries_succeeded,
  r.avg_tool_calls,
  r.avg_runtime_ms,
];
const hues = ['#147556', '#23549e', '#ac3540', '#904915', '#6253a4', '#356374'];
const ink = '#162235';
const rounded = (n: number) => n.toLocaleString('en-US', { maximumFractionDigits: 2 });
export function ExperimentFigure({
  rows,
  trials,
  proposed,
  title,
  stamp,
  live,
}: {
  rows: Config[];
  trials: Trial[];
  proposed?: Config;
  title: string;
  stamp?: string;
  live: boolean;
}) {
  const fig = useRef<SVGSVGElement>(null);
  const [left, A] = useState(''),
    [right, B] = useState('');
  const a = rows.find((r) => r.config_id === left) ?? rows.find((r) => r === proposed) ?? rows[0];
  const b = rows.find((r) => r.config_id === right && r !== a) ?? rows.find((r) => r !== a);
  if (!(live ? trials.length : rows.length)) return null;
  const height = live ? 464 : 185 + rows.length * 51;
  const max = columns.map((_, i) => Math.max(1, ...rows.map((r) => numbers(r)[i])));
  const xmax = Math.max(1, ...trials.map((t) => t.duration_seconds)) * 1.12,
    ymax = Math.max(1, ...trials.map((t) => t.total_tokens)) * 1.1;
  return (
    <section className="panel stack">
      <div className="row">
        <h2>{live ? 'Runtime and token usage' : 'Configuration matrix'}</h2>
        <button
          className="btn"
          onClick={() => {
            if (fig.current)
              triggerFileDownload(
                title.replaceAll(' ', '-') + '.svg',
                new XMLSerializer().serializeToString(fig.current),
                'image/svg+xml',
              );
          }}
        >
          <Download />
          Export SVG
        </button>
      </div>
      <div className="paper" role="region" aria-label="Experiment chart" tabIndex={0}>
        <svg
          ref={fig}
          className="figure"
          xmlns="http://www.w3.org/2000/svg"
          width="1120"
          height={height}
          viewBox={'0 0 1120 ' + height}
          role="img"
          aria-label={title + ' measured results'}
          fontFamily="Arial, sans-serif"
          fontSize="14"
          fill={ink}
        >
          <rect width="1120" height={height} fill="#f8fafc" />
          <text x="26" y="33" fontSize="21" fontWeight="bold">
            AAFLHT / {title}
          </text>
          <text x="1095" y="33" textAnchor="end">
            {stamp?.slice(0, 10)} · {live ? 'Local model' : 'Controlled trials'}
          </text>
          {!live ? (
            <>
              <text x="26" y="78" fontWeight="bold">
                Configuration
              </text>
              {columns.map((c, i) => (
                <text key={c} x={511 + i * 105} y={78} textAnchor="middle" fontWeight="bold">
                  {c}
                </text>
              ))}
              {rows.map((r, j) => (
                <g key={r.config_id} transform={'translate(0 ' + (92 + j * 51) + ')'}>
                  {r === proposed && <rect x={16} width={5} height={46} fill="#c8531d" />}
                  <text x={27} y={28} fontWeight={r === proposed ? 'bold' : 'normal'}>
                    {r.label}
                  </text>
                  {numbers(r).map((v, i) => (
                    <g key={i}>
                      <title>
                        {r.label} · {columns[i]} · {v} across {r.trials} trials
                      </title>
                      <rect
                        x={460 + 105 * i}
                        width={102}
                        height={46}
                        rx="4"
                        fill={hues[i]}
                        fillOpacity={0.06 + (0.31 * v) / max[i]}
                      />
                      <text x={511 + 105 * i} y={28} textAnchor="middle" fontWeight="bold">
                        {rounded(v)}
                        {i < 2 ? ' / ' + r.trials : ''}
                      </text>
                    </g>
                  ))}
                </g>
              ))}
              <text x={26} y={height - 53}>
                ¹ Mean per trial. Shading compares magnitude within each visible column. Recoveries and false
                acceptances are counts.
              </text>
            </>
          ) : (
            <>
              {Array.from({ length: 6 }, (_, i) => (
                <g key={i}>
                  <path
                    d={`M85 ${362 - i * 55}h524 M${85 + i * 104.8} 87v275`}
                    fill="none"
                    stroke="#d5dfe9"
                  />
                  <text x="76" y={367 - i * 55} textAnchor="end">
                    {rounded((ymax * i) / 5)}
                  </text>
                  <text x={85 + i * 104.8} y={386} textAnchor="middle">
                    {rounded((xmax * i) / 5)}
                  </text>
                </g>
              ))}
              <text x="86" y="67">
                Total tokens
              </text>
              <text x="350" y={417} textAnchor="middle">
                Runtime (seconds)
              </text>
              {trials.map((t, i) => {
                const x = 85 + (t.duration_seconds * 524) / xmax,
                  y = 362 - (t.total_tokens * 275) / ymax,
                  c = t.verified_complete ? '#127351' : '#b8364b';
                return (
                  <g key={t.task_id}>
                    <title>
                      {t.task_id} · {t.duration_seconds} seconds · {t.total_tokens} tokens
                    </title>
                    <circle cx={x} cy={y} r="7" fill={c} stroke="#fff" strokeWidth={2} />
                    <text x={x - 10} textAnchor="end" y={y + (i % 2 ? 15 : -10)}>
                      {i + 1}
                    </text>
                    <text x="652" y={98 + i * 68} fontWeight="bold">
                      {i + 1} · {t.task_id}
                    </text>
                    <text x="652" y={121 + i * 68} fill={c}>
                      {t.verified_complete ? 'Verified' : t.overall_status} · {t.duration_seconds} s ·{' '}
                      {rounded(t.total_tokens)} tokens
                    </text>
                  </g>
                );
              })}
            </>
          )}
          <text x={26} y={height - 22} fill="#475871">
            Descriptive results for the selected sample only · Docker runtime validation incomplete
          </text>
        </svg>
      </div>
      {live ? (
        <p>
          {trials.filter((t) => t.verified_complete).length} of {trials.length} visible tasks verified. The
          longest trial took {rounded(Math.max(...trials.map((t) => t.duration_seconds)))} s.
        </p>
      ) : (
        a &&
        b && (
          <>
            <div className="line compare">
              {[a, b].map((v, i) => (
                <select
                  key={i}
                  className="field"
                  aria-label={'Compare configuration ' + (i + 1)}
                  value={v.config_id}
                  onChange={(e) => (i ? B : A)(e.target.value)}
                >
                  {rows.map((r) => (
                    <option value={r.config_id} disabled={i === 1 && r === a} key={r.config_id}>
                      {r.label}
                    </option>
                  ))}
                </select>
              ))}
            </div>
            <div className="figures">
              {['Verified trials', 'False acceptances', 'Recoveries', 'Mean runtime'].map((metric, i) => (
                <div key={metric}>
                  <small>{metric}</small>
                  <b>
                    {[a, b]
                      .map(
                        (r) =>
                          [
                            r.verified_completions + '/' + r.trials,
                            r.false_acceptances,
                            r.recoveries_succeeded,
                            rounded(r.avg_runtime_ms) + ' ms',
                          ][i],
                      )
                      .join('  vs  ')}
                  </b>
                </div>
              ))}
            </div>
            <p>
              {a.label} verified {a.verified_completions} of {a.trials} trials, with {a.false_acceptances}{' '}
              false acceptances. {b.label} verified {b.verified_completions} of {b.trials}, with{' '}
              {b.false_acceptances} false acceptances.
            </p>
          </>
        )
      )}
    </section>
  );
}
