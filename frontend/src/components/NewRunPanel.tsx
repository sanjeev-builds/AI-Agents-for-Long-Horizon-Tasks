import React, { useState } from 'react';
import { Cpu, Play, ShieldAlert, Upload } from 'lucide-react';
import { api } from '../api';
import type { DomainInfo, DomainKind, ExecutionMode, ModelStatusResponse, RunSummary, ScenarioInfo } from '../types';

interface Props {
  domains: DomainInfo[];
  scenarios: ScenarioInfo[];
  modelStatus: ModelStatusResponse | null;
  onRunStarted: (run: RunSummary) => void;
}

export const NewRunPanel: React.FC<Props> = ({ domains, scenarios, modelStatus, onRunStarted }) => {
  const [domain, setDomain] = useState<DomainKind>('revenue_v1');
  const [mode, setMode] = useState<ExecutionMode>('controlled_failure');
  const [scenarioId, setScenarioId] = useState<string>('false_success_retry');
  const [userGoal, setUserGoal] = useState<string>(
    'Read sales.csv, calculate exact total and monthly revenue using aggregate_csv_by_month, and write monthly_revenue.json.'
  );
  const [dateColumn, setDateColumn] = useState('date');
  const [amountColumn, setAmountColumn] = useState('revenue');
  const [groupByField, setGroupByField] = useState('category');
  const [valueField, setValueField] = useState('amount');
  const [maxRounds, setMaxRounds] = useState(10);
  const [maxRetries, setMaxRetries] = useState(1);
  const [maxReplans, setMaxReplans] = useState(2);
  const [file, setFile] = useState<File | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSelectScenario = (sc: ScenarioInfo) => {
    setDomain(sc.domain);
    setMode(sc.mode);
    setScenarioId(sc.id);
    setUserGoal(sc.description);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append('domain', domain);
      fd.append('execution_mode', mode);
      if (mode !== 'live' && scenarioId) fd.append('scenario_id', scenarioId);
      fd.append('user_goal', userGoal);
      fd.append('date_column', dateColumn);
      fd.append('amount_column', amountColumn);
      fd.append('group_by_field', groupByField);
      fd.append('value_field', valueField);
      fd.append('max_rounds', String(maxRounds));
      fd.append('max_retries_per_subtask', String(maxRetries));
      fd.append('max_replans', String(maxReplans));
      if (file) fd.append('file', file);
      const created = await api.createRun(fd);
      onRunStarted(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start run');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
      {/* Quick Built-in Scenario Cards */}
      <div className="lg:col-span-5 space-y-2.5">
        <h2 className="text-sm font-semibold text-slate-100">Controlled Demonstration Scenarios</h2>
        <p className="text-xs text-slate-400">
          Every scenario executes the real AAFLHT Orchestrator, sandboxed tools, Independent Verifier, and immutable goal contract.
        </p>
        <div className="space-y-2 max-h-[540px] overflow-y-auto pr-1">
          {scenarios.map((sc) => {
            const active = mode !== 'live' && scenarioId === sc.id;
            return (
              <button
                key={sc.id}
                type="button"
                onClick={() => handleSelectScenario(sc)}
                className={`w-full text-left rounded-lg border p-3 transition ${
                  active
                    ? 'border-sky-400 bg-sky-500/10'
                    : 'border-[#293548] bg-[#111827] hover:border-slate-500'
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-slate-100">{sc.name}</span>
                  <span
                    className={`px-1.5 py-0.5 rounded font-mono text-[9px] uppercase ${
                      sc.mode === 'controlled_failure'
                        ? 'bg-amber-500/20 text-amber-300 border border-amber-500/40'
                        : 'bg-sky-500/20 text-sky-300 border border-sky-500/40'
                    }`}
                  >
                    {sc.mode.replace('_', ' ')}
                  </span>
                </div>
                <p className="text-[11px] text-slate-400 mt-1">{sc.description}</p>
                <div className="flex flex-wrap gap-1 mt-2">
                  {sc.demonstrates.map((tag) => (
                    <span
                      key={tag}
                      className="px-1.5 py-0.5 rounded bg-[#0B1020] text-[9px] font-mono text-slate-300 border border-[#293548]"
                    >
                      {tag}
                    </span>
                  ))}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* Run Configuration Form */}
      <form
        onSubmit={handleSubmit}
        className="lg:col-span-7 rounded-xl border border-[#293548] bg-[#111827] p-5 space-y-4"
      >
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-slate-100">Configure Task & Acceptance Contract</h2>
          <span className="text-[11px] font-mono text-emerald-300">
            Contract bound server-side (immutable)
          </span>
        </div>

        {/* Execution Mode */}
        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1.5">Execution Mode</label>
          <div className="grid grid-cols-3 gap-2">
            {(
              [
                ['live', 'Live Ollama LLM', 'Real qwen2.5:7b'],
                ['offline_demo', 'Offline Demo', 'Scripted LLM + real engine'],
                ['controlled_failure', 'Fault Injection', 'Tests Verifier + Recovery'],
              ] as Array<[ExecutionMode, string, string]>
            ).map(([m, title, sub]) => (
              <button
                key={m}
                type="button"
                onClick={() => setMode(m)}
                className={`rounded-lg border p-2.5 text-left transition ${
                  mode === m
                    ? 'border-sky-400 bg-sky-500/15 text-slate-100'
                    : 'border-[#293548] bg-[#0B1020] text-slate-400 hover:text-slate-200'
                }`}
              >
                <div className="text-xs font-semibold flex items-center gap-1.5">
                  {m === 'live' ? <Cpu className="w-3.5 h-3.5 text-emerald-400" /> : <ShieldAlert className="w-3.5 h-3.5 text-amber-400" />}
                  {title}
                </div>
                <div className="text-[10px] text-slate-400 mt-0.5">{sub}</div>
              </button>
            ))}
          </div>
          {mode === 'live' && modelStatus && !modelStatus.model_available && (
            <p className="mt-1.5 text-[11px] text-red-300 font-mono">
              Warning: Local Ollama model ({modelStatus.configured_model}) is currently unreachable. Live mode will fail transparently rather than falling back.
            </p>
          )}
        </div>

        {/* Domain */}
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">Task Domain</label>
            <select
              value={domain}
              onChange={(e) => setDomain(e.target.value as DomainKind)}
              className="w-full rounded-lg border border-[#293548] bg-[#0B1020] px-3 py-2 text-xs text-slate-100"
            >
              {domains.map((d) => (
                <option key={d.kind} value={d.kind}>
                  {d.name} ({d.kind})
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-300 mb-1">
              Upload Input File (Optional — defaults to built-in dataset)
            </label>
            <label className="flex items-center gap-2 rounded-lg border border-dashed border-[#293548] bg-[#0B1020] px-3 py-1.5 text-xs text-slate-300 cursor-pointer hover:border-sky-400">
              <Upload className="w-4 h-4 text-sky-400 shrink-0" />
              <span className="truncate">{file ? file.name : `Default (${domain === 'revenue_v1' ? 'sales.csv' : 'records.json'})`}</span>
              <input
                type="file"
                accept={domain === 'revenue_v1' ? '.csv' : '.json'}
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                className="hidden"
              />
            </label>
          </div>
        </div>

        {/* Column / Field Mapping */}
        {domain === 'revenue_v1' ? (
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Date Column (B07)</label>
              <input
                type="text"
                value={dateColumn}
                onChange={(e) => setDateColumn(e.target.value)}
                className="w-full rounded-lg border border-[#293548] bg-[#0B1020] px-3 py-1.5 text-xs font-mono text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Amount Column (B07)</label>
              <input
                type="text"
                value={amountColumn}
                onChange={(e) => setAmountColumn(e.target.value)}
                className="w-full rounded-lg border border-[#293548] bg-[#0B1020] px-3 py-1.5 text-xs font-mono text-slate-100"
              />
            </div>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Group-By Field</label>
              <input
                type="text"
                value={groupByField}
                onChange={(e) => setGroupByField(e.target.value)}
                className="w-full rounded-lg border border-[#293548] bg-[#0B1020] px-3 py-1.5 text-xs font-mono text-slate-100"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-slate-300 mb-1">Value Field</label>
              <input
                type="text"
                value={valueField}
                onChange={(e) => setValueField(e.target.value)}
                className="w-full rounded-lg border border-[#293548] bg-[#0B1020] px-3 py-1.5 text-xs font-mono text-slate-100"
              />
            </div>
          </div>
        )}

        {/* Goal */}
        <div>
          <label className="block text-xs font-medium text-slate-300 mb-1">Natural-Language Goal</label>
          <textarea
            rows={2}
            value={userGoal}
            onChange={(e) => setUserGoal(e.target.value)}
            className="w-full rounded-lg border border-[#293548] bg-[#0B1020] px-3 py-2 text-xs text-slate-100"
          />
        </div>

        {/* Execution Budget */}
        <div className="grid grid-cols-3 gap-3">
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Max Rounds</label>
            <input
              type="number"
              min={1}
              max={25}
              value={maxRounds}
              onChange={(e) => setMaxRounds(Number(e.target.value))}
              className="w-full rounded-lg border border-[#293548] bg-[#0B1020] px-2.5 py-1.5 text-xs font-mono text-slate-100"
            />
          </div>
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Max Retries / Subtask</label>
            <input
              type="number"
              min={0}
              max={5}
              value={maxRetries}
              onChange={(e) => setMaxRetries(Number(e.target.value))}
              className="w-full rounded-lg border border-[#293548] bg-[#0B1020] px-2.5 py-1.5 text-xs font-mono text-slate-100"
            />
          </div>
          <div>
            <label className="block text-[11px] text-slate-400 mb-1">Max Selective Replans</label>
            <input
              type="number"
              min={0}
              max={5}
              value={maxReplans}
              onChange={(e) => setMaxReplans(Number(e.target.value))}
              className="w-full rounded-lg border border-[#293548] bg-[#0B1020] px-2.5 py-1.5 text-xs font-mono text-slate-100"
            />
          </div>
        </div>

        {error && (
          <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-xs text-red-300">
            {error}
          </div>
        )}

        <button
          type="submit"
          disabled={submitting}
          className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-sky-500 hover:bg-sky-400 disabled:opacity-50 text-slate-950 font-semibold text-xs py-2.5 transition"
        >
          <Play className="w-4 h-4" />
          <span>{submitting ? 'Initializing Run...' : 'Launch Agent Run & Watch in Agent World'}</span>
        </button>
      </form>
    </div>
  );
};
