import { Moon, RefreshCw, Sun } from 'lucide-react';
import type { ThemeMode } from '../state/metrics';
import { workflowDefaults } from '../state/workflowDefaults';
import type { HealthResponse, ModelStatusResponse, SystemCapabilitiesResponse } from '../types';
import { human, Raw, Status } from './common';

interface Props {
  health: HealthResponse | null;
  modelStatus: ModelStatusResponse | null;
  capabilities: SystemCapabilitiesResponse | null;
  theme: ThemeMode;
  onChangeTheme: (t: ThemeMode) => void;
  onRefresh: () => void;
  reduced: boolean;
  setReduced: (v: boolean) => void;
  domains: import('../types').DomainInfo[];
}
export function SettingsView({
  health,
  modelStatus,
  capabilities,
  theme,
  onChangeTheme,
  onRefresh,
  domains,
  reduced,
  setReduced,
}: Props) {
  const sandbox = capabilities?.sandbox;
  return (
    <div className="split">
      <div className="stack">
        <section className="panel stack">
          <div className="row">
            <h2>Runtime diagnostics</h2>
            <button className="btn" onClick={onRefresh}>
              <RefreshCw />
              Refresh
            </button>
          </div>
          <div className="row">
            <span>
              FastAPI{' '}
              <small>
                {health?.service} {health?.version}
              </small>
            </span>
            <Status value={health?.status ?? 'unknown'} />
          </div>
          <div className="row">
            <span>
              Ollama <small>{modelStatus?.available_models.join(', ') || 'No models reported'}</small>
            </span>
            <Status value={modelStatus ? (modelStatus.ollama_reachable ? 'ok' : 'unreachable') : 'unknown'} />
          </div>
          <div className="row">
            <span>
              Configured model <small>{modelStatus?.configured_model}</small>
            </span>
            <Status
              value={modelStatus ? (modelStatus.model_available ? 'available' : 'unavailable') : 'unknown'}
            />
          </div>
          <div className="row">
            <span>
              Docker isolation<small>{human(sandbox?.isolation_mode)}</small>
            </span>
            <Status value={sandbox ? (sandbox.docker_available ? 'available' : 'unavailable') : 'unknown'} />
          </div>
          <p className="warn">
            Docker runtime validation is incomplete.{' '}
            {sandbox?.untrusted_code_execution_enabled === false ? 'Untrusted execution is disabled.' : ''}
          </p>
          <Raw label="Service details" value={{ health, modelStatus, sandbox }} />
        </section>
        <section className="panel stack">
          <h2>Task domains</h2>
          {capabilities?.domains.map((d) => (
            <details key={d.kind}>
              <summary>
                <b>{d.display_name}</b> ·{' '}
                {domains.some((x) => x.kind === d.kind) ? 'Workflow API' : 'Engine only'}
              </summary>
              <p>{d.description}</p>
              <p>{d.security_policy}</p>
              <p>{d.verification_layers?.map(human).join(' · ')}</p>
              <small>{d.permitted_tools?.join(', ')}</small>
            </details>
          ))}
        </section>
        <section className="panel stack">
          <h2>About AAFLHT</h2>
          <p>Agent World 4.0 · Autonomous Intelligence Workspace</p>
          <strong>AI Agents for Long Horizon Tasks</strong>
          <p>
            Sanjeev Kumar · R23EA106
            <br />
            REVA University · Individual Major Project
          </p>
        </section>
      </div>
      <div className="stack">
        <section className="panel stack">
          <h2>Interface</h2>
          <div className="line">
            {(['dark', 'light'] as const).map((t) => (
              <button className="btn" key={t} aria-pressed={t === theme} onClick={() => onChangeTheme(t)}>
                {t === 'dark' ? <Moon /> : <Sun />}
                {human(t)}
              </button>
            ))}
          </div>
          <label className="line">
            <input checked={reduced} type="checkbox" onChange={(e) => setReduced(e.target.checked)} />
            Reduce motion
          </label>
          <small>System motion preferences also apply.</small>
        </section>
        <section className="panel stack">
          <h2>Capabilities</h2>
          {Object.entries(capabilities?.capabilities ?? {}).map(([k, on]) => (
            <div key={k} className="row">
              {human(k)}
              <b className={on ? 'good' : 'dim'}>{on ? 'On' : 'Off'}</b>
            </div>
          ))}
        </section>
        <section className="panel stack">
          <h2>New workflow defaults</h2>
          <div className="row">
            Rounds <b>{workflowDefaults.rounds}</b>
          </div>
          <div className="row">
            Tool calls <b>{workflowDefaults.calls}</b>
          </div>
          <div className="row">
            Retries per task <b>{workflowDefaults.retries}</b>
          </div>
          <div className="row">
            Replans <b>{workflowDefaults.replans}</b>
          </div>
          <p>Adjust these limits in the workflow budget controls before launch.</p>
          {health && (
            <small>
              {health.active_runs} active / {health.total_runs} total runs
            </small>
          )}
        </section>
      </div>
    </div>
  );
}
