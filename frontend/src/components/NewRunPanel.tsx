import {
  AlertTriangle,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Cpu,
  FileText,
  Play,
  ShieldAlert,
  ShieldCheck,
  SlidersHorizontal,
  Upload,
} from 'lucide-react';
import React, { useMemo, useState } from 'react';
import { api } from '../api';
import type {
  DomainInfo,
  DomainKind,
  ExecutionMode,
  ModelStatusResponse,
  RunSummary,
  ScenarioInfo,
} from '../types';
import { SectionCard } from './ui/Primitives';

interface Props {
  domains: DomainInfo[];
  scenarios: ScenarioInfo[];
  modelStatus: ModelStatusResponse | null;

  onRunStarted: (run: RunSummary) => void;
}

import { workflowDefaults } from '../state/workflowDefaults';
const DEFAULT_CSV_PREVIEW = `date,region,revenue
2026-01-10,North,3000.00
2026-01-22,South,2000.50
2026-02-05,East,4500.25
2026-02-19,West,2999.25
2026-03-12,North,5750.75`;

const DEFAULT_JSON_PREVIEW = `[
  { "id": "rec-01", "category": "compute", "amount": 1240.50 },
  { "id": "rec-02", "category": "storage", "amount": 385.25 },
  { "id": "rec-03", "category": "compute", "amount": 759.50 },
  { "id": "rec-04", "category": "network", "amount": 214.75 }
]`;

export const NewRunPanel: React.FC<Props> = ({
  domains,
  scenarios,
  modelStatus,

  onRunStarted,
}) => {
  const [domain, setDomain] = useState<DomainKind>('revenue_v1');
  const [mode, setMode] = useState<ExecutionMode>('controlled_failure');
  const [scenarioId, setScenarioId] = useState<string>('false_success_retry');
  const [userGoal, setUserGoal] = useState<string>(
    'Read sales.csv, calculate exact total and monthly revenue using aggregate_csv_by_month, and write monthly_revenue.json.',
  );
  const [dateColumn, setDateColumn] = useState('date');
  const [amountColumn, setAmountColumn] = useState('revenue');
  const [groupByField, setGroupByField] = useState('category');
  const [valueField, setValueField] = useState('amount');
  const [maxRounds, setMaxRounds] = useState(workflowDefaults.rounds);
  const [maxToolCalls, setMaxToolCalls] = useState(workflowDefaults.calls);
  const [maxRetries, setMaxRetries] = useState(workflowDefaults.retries);
  const [maxReplans, setMaxReplans] = useState(workflowDefaults.replans);
  const [showAdvanced, setShowAdvanced] = useState(false);

  const [file, setFile] = useState<File | null>(null);
  const [filePreview, setFilePreview] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleDomainSelect = (kind: DomainKind) => {
    setDomain(kind);
    setFile(null);
    setFilePreview(null);
    setError(null);
    if (kind === 'revenue_v1') {
      setUserGoal(
        'Read sales.csv, calculate exact total and monthly revenue using aggregate_csv_by_month, and write monthly_revenue.json.',
      );
      if (mode !== 'live') setScenarioId(mode === 'offline_demo' ? 'normal_success' : 'false_success_retry');
    } else {
      setUserGoal(
        'Read records.json, group records by category summing amount using transform_json_records, and write category_summary.json.',
      );
      if (mode !== 'live') {
        setMode('offline_demo');
        setScenarioId('structured_json_success');
      }
    }
  };

  const handleSelectScenario = (sc: ScenarioInfo) => {
    if (sc.domain !== domain) {
      setFile(null);
      setFilePreview(null);
    }
    setDomain(sc.domain);
    setMode(sc.mode);
    setScenarioId(sc.id);
    setUserGoal(sc.description);
    setError(null);
  };

  const handleFileChange = (selected: File | null) => {
    setFile(selected);
    setError(null);
    if (!selected) {
      setFilePreview(null);
      return;
    }
    const expectedExt = domain === 'revenue_v1' ? '.csv' : '.json';
    if (!selected.name.toLowerCase().endsWith(expectedExt)) {
      setError(`Domain '${domain}' only accepts ${expectedExt} input files.`);
      setFile(null);
      setFilePreview(null);
      return;
    }
    const reader = new FileReader();
    reader.onload = () => {
      const txt = typeof reader.result === 'string' ? reader.result : '';
      setFilePreview(txt.slice(0, 1200));
    };
    reader.readAsText(selected.slice(0, 4096));
  };

  const contractPreview = useMemo(() => {
    if (domain === 'revenue_v1') {
      return {
        kind: 'revenue_v1',
        source_csv: 'sales.csv',
        output_json: 'monthly_revenue.json',
        date_column: dateColumn.trim() || 'date',
        amount_column: amountColumn.trim() || 'revenue',
        input_protection: 'read_only_sha256_pinned_server_side',
        verification_oracle: 'exact_decimal_independent_verifier',
      };
    }
    return {
      kind: 'structured_json_v1',
      source_json: 'records.json',
      output_json: 'category_summary.json',
      group_by_field: groupByField.trim() || 'category',
      value_field: valueField.trim() || 'amount',
      input_protection: 'read_only_sha256_pinned_server_side',
      verification_oracle: 'exact_decimal_independent_verifier',
    };
  }, [domain, dateColumn, amountColumn, groupByField, valueField]);

  const formValidationError = useMemo(() => {
    if (!userGoal.trim()) return 'Goal description cannot be empty.';
    if (domain === 'revenue_v1') {
      if (!dateColumn.trim() || !amountColumn.trim()) return 'Date and amount columns are required.';
      if (dateColumn.trim() === amountColumn.trim()) return 'Date column and amount column must differ.';
    } else {
      if (!groupByField.trim() || !valueField.trim()) return 'Group-by and value fields are required.';
      if (groupByField.trim() === valueField.trim()) return 'Group-by and value fields must differ.';
    }
    return null;
  }, [userGoal, domain, dateColumn, amountColumn, groupByField, valueField]);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (formValidationError) {
      setError(formValidationError);
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append('domain', domain);
      fd.append('execution_mode', mode);
      if (mode !== 'live' && scenarioId) fd.append('scenario_id', scenarioId);
      fd.append('user_goal', userGoal.trim());
      fd.append('date_column', dateColumn.trim());
      fd.append('amount_column', amountColumn.trim());
      fd.append('group_by_field', groupByField.trim());
      fd.append('value_field', valueField.trim());
      fd.append('max_rounds', String(maxRounds));
      fd.append('max_tool_calls', String(maxToolCalls));
      fd.append('max_retries_per_subtask', String(maxRetries));
      fd.append('max_replans', String(maxReplans));
      if (file) fd.append('file', file);
      const created = await api.createRun(fd);
      onRunStarted(created);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to start workflow run');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="wizard stack">
      <p>
        Choose a task with verifiable outputs. The server pins your inputs and acceptance criteria at launch.
      </p>
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
        {/* Guided workflow */}
        <form onSubmit={handleSubmit} className="xl:col-span-7 space-y-4">
          {/* Step 1: Domain Selection */}
          <SectionCard title="1. Choose a domain" subtitle="Select a supported input and output format.">
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
              {domains.map((d) => {
                const selected = domain === d.kind;
                return (
                  <button
                    key={d.kind}
                    type="button"
                    onClick={() => handleDomainSelect(d.kind)}
                    className={`rounded-lg border p-3 text-left transition ${
                      selected ? 'picked' : 'border-subtle bg-panel hover:border-strong'
                    }`}
                  >
                    {selected && <CheckCircle2 className="accent" />}
                    <div className="text-sm font-medium text-primary mt-1">{d.name}</div>
                    <p className="text-[13px] text-secondary mt-1 ">{d.description}</p>
                  </button>
                );
              })}
            </div>
          </SectionCard>

          {/* Step 2: Goal, Input File & Domain Acceptance Parameters */}
          <SectionCard
            title="2. Set the goal and inputs"
            subtitle="Provide natural-language instructions, upload an input dataset (or use built-in sample), and bind exact columns/fields"
          >
            <div className="space-y-3.5">
              <div>
                <label htmlFor="goal-input" className="block text-sm font-medium text-primary mb-1">
                  Workflow Goal
                </label>
                <textarea
                  id="goal-input"
                  rows={2}
                  value={userGoal}
                  onChange={(e) => setUserGoal(e.target.value)}
                  className="w-full rounded-lg border border-subtle bg-panel px-3 py-2 text-sm text-primary"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label className="block text-sm font-medium text-primary mb-1">
                    Input Dataset ({domain === 'revenue_v1' ? '.csv' : '.json'})
                  </label>
                  <label className="flex items-center gap-2 rounded-lg border border-dashed border-strong bg-panel px-3 py-2 text-sm text-primary cursor-pointer hover:border-sky-400 transition">
                    <Upload className="w-4 h-4 accent shrink-0" />
                    <span className="truncate">
                      {file
                        ? `${file.name} (${file.size} B)`
                        : `Use built-in ${domain === 'revenue_v1' ? 'sales.csv' : 'records.json'}`}
                    </span>
                    <input
                      type="file"
                      accept={domain === 'revenue_v1' ? '.csv' : '.json'}
                      onChange={(e) => handleFileChange(e.target.files?.[0] ?? null)}
                      className="hidden"
                    />
                  </label>
                </div>

                {domain === 'revenue_v1' ? (
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label htmlFor="date-col" className="block text-sm font-medium text-primary mb-1">
                        Date Column
                      </label>
                      <input
                        id="date-col"
                        type="text"
                        value={dateColumn}
                        onChange={(e) => setDateColumn(e.target.value)}
                        className="w-full rounded-lg border border-subtle bg-panel px-2.5 py-2 text-sm font-mono text-primary"
                      />
                    </div>
                    <div>
                      <label htmlFor="amt-col" className="block text-sm font-medium text-primary mb-1">
                        Amount Column
                      </label>
                      <input
                        id="amt-col"
                        type="text"
                        value={amountColumn}
                        onChange={(e) => setAmountColumn(e.target.value)}
                        className="w-full rounded-lg border border-subtle bg-panel px-2.5 py-2 text-sm font-mono text-primary"
                      />
                    </div>
                  </div>
                ) : (
                  <div className="grid grid-cols-2 gap-2">
                    <div>
                      <label htmlFor="grp-field" className="block text-sm font-medium text-primary mb-1">
                        Group-By Field
                      </label>
                      <input
                        id="grp-field"
                        type="text"
                        value={groupByField}
                        onChange={(e) => setGroupByField(e.target.value)}
                        className="w-full rounded-lg border border-subtle bg-panel px-2.5 py-2 text-sm font-mono text-primary"
                      />
                    </div>
                    <div>
                      <label htmlFor="val-field" className="block text-sm font-medium text-primary mb-1">
                        Value Field
                      </label>
                      <input
                        id="val-field"
                        type="text"
                        value={valueField}
                        onChange={(e) => setValueField(e.target.value)}
                        className="w-full rounded-lg border border-subtle bg-panel px-2.5 py-2 text-sm font-mono text-primary"
                      />
                    </div>
                  </div>
                )}
              </div>

              {/* Live Input Preview */}
              <div className="rounded-lg border border-subtle bg-canvas overflow-hidden">
                <div className="px-3 py-1.5 border-b border-subtle bg-panel flex items-center justify-between text-[13px] font-mono text-secondary">
                  <span className="inline-flex items-center gap-1.5">
                    <FileText className="w-3.5 h-3.5 accent" />
                    Input Preview (
                    {file
                      ? file.name
                      : domain === 'revenue_v1'
                        ? 'built-in sales.csv'
                        : 'built-in records.json'}
                    )
                  </span>
                  {file && (
                    <button
                      type="button"
                      onClick={() => handleFileChange(null)}
                      className="text-sky-300 hover:underline"
                    >
                      Reset to default
                    </button>
                  )}
                </div>
                <pre className="p-3 text-[13px] font-mono text-secondary overflow-x-auto max-h-36">
                  {filePreview ?? (domain === 'revenue_v1' ? DEFAULT_CSV_PREVIEW : DEFAULT_JSON_PREVIEW)}
                </pre>
              </div>
            </div>
          </SectionCard>

          {/* Step 3: Contract Preview & Collapsible Budget Disclosure */}
          <SectionCard
            title="3. Review the contract and execution mode"
            subtitle="Inspect the exact contract that the backend will freeze before planning starts"
            actions={
              <button
                type="button"
                onClick={() => setShowAdvanced((s) => !s)}
                className="inline-flex items-center gap-1 px-2.5 py-1 rounded-md border border-subtle bg-surface hover:bg-elevated text-[13px] text-primary"
              >
                <SlidersHorizontal className="w-3.5 h-3.5 accent" />
                <span>Budgets</span>
                {showAdvanced ? (
                  <ChevronUp className="w-3.5 h-3.5" />
                ) : (
                  <ChevronDown className="w-3.5 h-3.5" />
                )}
              </button>
            }
          >
            <div className="space-y-3.5">
              <pre className="rounded-lg border border-emerald-500/30 bg-canvas p-3 text-[13px] font-mono text-emerald-300 overflow-x-auto">
                {JSON.stringify(contractPreview, null, 2)}
              </pre>

              {showAdvanced && (
                <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 rounded-lg border border-subtle bg-panel p-3">
                  <div>
                    <label htmlFor="max-rounds" className="block text-[13px] text-secondary mb-1">
                      Max Rounds
                    </label>
                    <input
                      id="max-rounds"
                      type="number"
                      min={1}
                      max={25}
                      value={maxRounds}
                      onChange={(e) => setMaxRounds(Number(e.target.value))}
                      className="w-full rounded border border-subtle bg-surface px-2 py-1 text-sm font-mono text-primary"
                    />
                  </div>
                  <div>
                    <label htmlFor="max-tools" className="block text-[13px] text-secondary mb-1">
                      Max Tool Calls
                    </label>
                    <input
                      id="max-tools"
                      type="number"
                      min={1}
                      max={50}
                      value={maxToolCalls}
                      onChange={(e) => setMaxToolCalls(Number(e.target.value))}
                      className="w-full rounded border border-subtle bg-surface px-2 py-1 text-sm font-mono text-primary"
                    />
                  </div>
                  <div>
                    <label htmlFor="max-retries" className="block text-[13px] text-secondary mb-1">
                      Retries / Subtask
                    </label>
                    <input
                      id="max-retries"
                      type="number"
                      min={0}
                      max={5}
                      value={maxRetries}
                      onChange={(e) => setMaxRetries(Number(e.target.value))}
                      className="w-full rounded border border-subtle bg-surface px-2 py-1 text-sm font-mono text-primary"
                    />
                  </div>
                  <div>
                    <label htmlFor="max-replans" className="block text-[13px] text-secondary mb-1">
                      Max Replans
                    </label>
                    <input
                      id="max-replans"
                      type="number"
                      min={0}
                      max={5}
                      value={maxReplans}
                      onChange={(e) => setMaxReplans(Number(e.target.value))}
                      className="w-full rounded border border-subtle bg-surface px-2 py-1 text-sm font-mono text-primary"
                    />
                  </div>
                </div>
              )}

              {/* Execution Mode Readiness */}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-2">
                {(
                  [
                    [
                      'live',
                      'Live Local Ollama',
                      modelStatus?.model_available
                        ? `Ready: ${modelStatus.configured_model}`
                        : 'Ollama unavailable',
                    ],
                    ['offline_demo', 'Offline Scripted', 'Deterministic driver + real engine'],
                    ['controlled_failure', 'Fault Injection', 'Tests verifier & selective replan'],
                  ] as Array<[ExecutionMode, string, string]>
                ).map(([m, title, sub]) => (
                  <button
                    key={m}
                    type="button"
                    disabled={m !== 'live' && !scenarios.some((s) => s.mode === m && s.domain === domain)}
                    onClick={() => {
                      setMode(m);
                      if (
                        m !== 'live' &&
                        !scenarios.some((s) => s.mode === m && s.domain === domain && s.id === scenarioId)
                      )
                        setScenarioId(scenarios.find((s) => s.mode === m && s.domain === domain)?.id ?? '');
                    }}
                    className={`rounded-lg border p-2.5 text-left transition ${
                      mode === m ? 'picked' : 'border-subtle bg-panel hover:border-strong'
                    }`}
                  >
                    <div className="text-sm font-semibold text-primary flex items-center gap-1.5">
                      {m === 'live' ? (
                        <Cpu className="w-3.5 h-3.5 text-emerald-400" />
                      ) : m === 'controlled_failure' ? (
                        <ShieldAlert className="w-3.5 h-3.5 text-amber-400" />
                      ) : (
                        <ShieldCheck className="w-3.5 h-3.5 accent" />
                      )}
                      <span>{title}</span>
                    </div>
                    <div className="text-sm text-secondary mt-0.5">{sub}</div>
                  </button>
                ))}
              </div>

              {mode === 'live' && modelStatus && !modelStatus.model_available && (
                <div className="rounded-lg border border-amber-500/40 bg-amber-500/10 p-2.5 flex items-start gap-2 text-sm text-amber-200">
                  <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                  <span>
                    Local Ollama ({modelStatus.configured_model}) is currently unreachable. Live mode will
                    fail transparently rather than silently falling back to scripted mode.
                  </span>
                </div>
              )}

              {(error || formValidationError) && (
                <div className="rounded-lg border border-red-500/40 bg-red-500/10 px-3 py-2 text-sm text-red-300">
                  {error ?? formValidationError}
                </div>
              )}

              <button
                type="submit"
                disabled={submitting || Boolean(formValidationError)}
                className="w-full inline-flex items-center justify-center gap-2 rounded-lg btn primary disabled:opacity-50 text-slate-950 font-semibold text-sm py-2.5 transition"
              >
                <Play className="w-4 h-4" />
                <span>
                  {submitting
                    ? 'Initializing Isolated Workspace & Contract...'
                    : `Launch ${mode === 'live' ? 'Live Ollama' : mode === 'offline_demo' ? 'Offline' : 'Controlled'} Workflow`}
                </span>
              </button>
            </div>
          </SectionCard>
        </form>

        {/* Right: Genuine Built-In Controlled Scenarios */}
        <SectionCard
          className="xl:col-span-5"
          title="Example workflows"
          subtitle="Select an example to load its goal and execution mode."
        >
          <div className="space-y-2.5 max-h-[680px] overflow-y-auto pr-1">
            {scenarios.map((sc) => {
              const active = mode !== 'live' && scenarioId === sc.id;
              return (
                <button
                  key={sc.id}
                  type="button"
                  onClick={() => handleSelectScenario(sc)}
                  className={`w-full text-left rounded-lg border p-3 transition ${
                    active ? 'picked' : 'border-subtle bg-panel hover:border-strong'
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-sm font-semibold text-primary flex items-center gap-1.5">
                      {active && <CheckCircle2 className="w-3.5 h-3.5 accent shrink-0" />}
                      {sc.name}
                    </span>
                  </div>
                  <p className="text-[13px] text-secondary mt-1 leading-relaxed">{sc.description}</p>
                  <small className="mt-2">{sc.mode.replaceAll('_', ' ')}</small>
                </button>
              );
            })}
          </div>
        </SectionCard>
      </div>
    </div>
  );
};
