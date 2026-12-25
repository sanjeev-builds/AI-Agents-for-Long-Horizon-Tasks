import React from 'react';
import { BarChart3, FlaskConical } from 'lucide-react';
import type { BenchmarkResponse } from '../types';

interface Props {
  benchmarks: BenchmarkResponse | null;
}

export const ResearchAnalyticsView: React.FC<Props> = ({ benchmarks }) => {
  if (!benchmarks || !benchmarks.available || !benchmarks.summary?.length) {
    return (
      <div className="rounded-xl border border-[#293548] bg-[#111827] p-8 text-center">
        <FlaskConical className="w-10 h-10 text-violet-400 mx-auto mb-3 opacity-80" />
        <h2 className="text-base font-semibold text-slate-100">No measured benchmark results available.</h2>
        <p className="text-xs text-slate-400 mt-1 max-w-md mx-auto">
          Run <code className="text-sky-300">python -B benchmarks/runner/run_pilot_benchmark.py</code> to generate reproducible comparative results across Baseline A, B, C, and Proposed AAFLHT.
        </p>
      </div>
    );
  }

  const rows = benchmarks.summary;

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-[#293548] bg-[#111827] p-4 flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex items-center gap-2">
            <BarChart3 className="w-4 h-4 text-sky-400" />
            <h2 className="text-sm font-semibold text-slate-100">
              Comparative Pilot Evaluation — Verification & Selective Replanning Ablation
            </h2>
          </div>
          <p className="text-xs text-slate-400 mt-0.5">
            Mode: <span className="font-mono text-amber-300">{benchmarks.mode}</span> · Model: <span className="font-mono text-slate-200">{benchmarks.model}</span> · Datasets: <span className="font-mono text-slate-200">{benchmarks.dataset_count}</span> · Generated: <span className="font-mono">{benchmarks.generated_at}</span>
          </p>
        </div>
        <span className="px-2.5 py-1 rounded bg-violet-500/15 border border-violet-500/40 text-violet-300 font-mono text-[10px]">
          PILOT STUDY — MEASURED RAW OUTPUTS
        </span>
      </div>

      {/* Visual Comparison Bars */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="rounded-xl border border-[#293548] bg-[#111827] p-4 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Verified Success vs. False Completion Acceptance
          </h3>
          {rows.map((r) => {
            const verPct = r.trials ? Math.round((r.verified_completions / r.trials) * 100) : 0;
            const falsePct = r.trials ? Math.round((r.false_acceptances / r.trials) * 100) : 0;
            return (
              <div key={r.config_id} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-medium text-slate-200">{r.label}</span>
                  <span className="font-mono text-[11px] text-slate-400">
                    Verified {r.verified_completions}/{r.trials} ({verPct}%) · False Accept {r.false_acceptances} ({falsePct}%)
                  </span>
                </div>
                <div className="h-2.5 w-full rounded bg-[#0B1020] overflow-hidden flex">
                  <div className="bg-emerald-500 h-full" style={{ width: `${verPct}%` }} />
                  <div className="bg-red-500 h-full" style={{ width: `${falsePct}%` }} />
                </div>
              </div>
            );
          })}
        </div>

        <div className="rounded-xl border border-[#293548] bg-[#111827] p-4 space-y-3">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-300">
            Repeated Verified Subtasks & Avg Tool Calls (Selective vs. Full Replanning)
          </h3>
          {rows.map((r) => {
            const maxTools = Math.max(...rows.map((x) => x.avg_tool_calls), 1);
            const toolPct = Math.round((r.avg_tool_calls / maxTools) * 100);
            return (
              <div key={r.config_id} className="space-y-1">
                <div className="flex justify-between text-xs">
                  <span className="font-medium text-slate-200">{r.label}</span>
                  <span className="font-mono text-[11px] text-slate-400">
                    Repeated Completed: <strong className="text-amber-300">{r.repeated_completed_subtasks}</strong> · Avg Tools: {r.avg_tool_calls.toFixed(2)}
                  </span>
                </div>
                <div className="h-2.5 w-full rounded bg-[#0B1020] overflow-hidden">
                  <div className="bg-sky-500 h-full" style={{ width: `${toolPct}%` }} />
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Exact Metrics Table */}
      <div className="rounded-xl border border-[#293548] bg-[#111827] overflow-x-auto">
        <table className="w-full text-xs font-mono">
          <thead>
            <tr className="bg-[#172033] text-slate-300 border-b border-[#293548]">
              <th className="text-left px-3 py-2.5">Configuration</th>
              <th className="text-right px-3 py-2.5">Trials</th>
              <th className="text-right px-3 py-2.5">Claimed</th>
              <th className="text-right px-3 py-2.5">Verified</th>
              <th className="text-right px-3 py-2.5">False Accept</th>
              <th className="text-right px-3 py-2.5">Detected</th>
              <th className="text-right px-3 py-2.5">Recovered</th>
              <th className="text-right px-3 py-2.5">Repeated Work</th>
              <th className="text-right px-3 py-2.5">Avg Tools</th>
              <th className="text-right px-3 py-2.5">Avg ms</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.config_id} className="border-b border-slate-800/70 hover:bg-slate-800/30">
                <td className="px-3 py-2 font-sans font-medium text-slate-100">{r.label}</td>
                <td className="px-3 py-2 text-right text-slate-300">{r.trials}</td>
                <td className="px-3 py-2 text-right text-slate-300">{r.claimed_completions}</td>
                <td className="px-3 py-2 text-right text-emerald-400 font-semibold">{r.verified_completions}</td>
                <td className={`px-3 py-2 text-right font-semibold ${r.false_acceptances > 0 ? 'text-red-400' : 'text-emerald-400'}`}>
                  {r.false_acceptances}
                </td>
                <td className="px-3 py-2 text-right text-sky-300">{r.failures_detected}/{r.failures_injected}</td>
                <td className="px-3 py-2 text-right text-violet-300">{r.recoveries_succeeded}</td>
                <td className="px-3 py-2 text-right text-amber-300">{r.repeated_completed_subtasks}</td>
                <td className="px-3 py-2 text-right text-slate-300">{r.avg_tool_calls.toFixed(2)}</td>
                <td className="px-3 py-2 text-right text-slate-400">{r.avg_runtime_ms.toFixed(1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
