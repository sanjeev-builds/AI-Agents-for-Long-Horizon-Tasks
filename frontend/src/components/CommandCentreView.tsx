import { ArrowRight, ArrowUpRight, Boxes, GitBranch, PlusCircle, ShieldCheck, Workflow } from 'lucide-react';
import { STATIONS } from '../game/stations';
import { mapEventToAnimationStep } from '../state/eventReducer';
import type {
  ModelStatusResponse,
  RecoveryAndRoutingResponse,
  RunDetailResponse,
  RunSummary,
  SystemCapabilitiesResponse,
} from '../types';
import { date, domain, duration, mode, Status, title } from './common';

interface Props {
  runs: RunSummary[];
  activeRun: RunDetailResponse | null;
  recovery: RecoveryAndRoutingResponse | null;
  modelStatus: ModelStatusResponse | null;
  capabilities: SystemCapabilitiesResponse | null;

  onSelectRun: (runId: string, targetPage?: 'world' | 'workflows' | 'recovery' | 'memory') => void;
  onNewTask: () => void;
  onNavigate: (
    page: 'world' | 'workflows' | 'memory' | 'recovery' | 'research' | 'runs' | 'settings',
  ) => void;
  events: import('../types').LogEntryEvent[];
  verification: import('../types').VerificationReportResponse | null;
}
function LabPreview() {
  return (
    <div className="labMini">
      <img alt="" src="/lab/model.webp" />
    </div>
  );
}
export const CommandCentreView = ({
  runs,
  activeRun,
  recovery,
  modelStatus,
  capabilities,
  onSelectRun,
  onNewTask,
  onNavigate,
  events,
  verification,
}: Props) => {
  const r = activeRun?.meta,
    ver = verification?.goal_verification?.verification;
  const summary = events.find((e) => e.event_type === 'plan_created')?.payload.goal_summary;
  const stats = recovery?.model_routing?.stats;
  return (
    <div className="stack">
      <section className="hero">
        <button title="Explore Agent World" className="heroWorld" onClick={() => onNavigate('world')}>
          <LabPreview />
        </button>
        <div className="heroText stack">
          <div className="line">
            <span className="kicker">
              {r ? (r.run_status === 'running' ? 'Active workflow' : 'Selected workflow') : 'Agent World 4.0'}
            </span>
            {r && <Status value={r.run_status} />}
          </div>
          <h2>{r ? String(summary || title(r)) : 'Build your first workflow'}</h2>
          <p>
            {r
              ? [domain(r), mode(r), date(r.created_at)].join('   /   ')
              : 'Define a goal, select a domain and watch agents plan, execute and verify the result.'}
          </p>
          <div className="line">
            <button className="btn primary" onClick={r ? () => onNavigate('world') : onNewTask}>
              <Boxes />
              {r ? 'Open Agent World' : 'New Workflow'}
            </button>
            {r && (
              <button className="btn" onClick={() => onNavigate('workflows')}>
                <GitBranch />
                Inspect plan
              </button>
            )}
          </div>
        </div>
        {r && (
          <div className="heroStats">
            <div>
              <small>Verified requirements</small>
              <strong>
                {r.verified_requirements} / {r.total_requirements}
              </strong>
            </div>
            <div>
              <small>Elapsed time</small>
              <strong>{duration(r)}</strong>
            </div>
            <div>
              <small>Tool calls</small>
              <strong>{r.total_tool_calls}</strong>
            </div>
            <div>
              <small>Replans</small>
              <strong>{r.replan_count}</strong>
            </div>
            {stats && r.execution_mode === 'live' && (
              <div>
                <small>Tokens</small>
                <strong>{stats.total_tokens.toLocaleString()}</strong>
              </div>
            )}
          </div>
        )}
      </section>
      <div className="split">
        <div className="stack">
          {events.length > 0 && (
            <section className="panel stack">
              <div className="row">
                <h2>Execution trace</h2>
                <button className="link" onClick={() => onNavigate('world')}>
                  {events.length} events <ArrowUpRight />
                </button>
              </div>
              <div className="trace">
                {Array.from({ length: Math.min(events.length, 120) }, (_, i) => {
                  const span = events.length / Math.min(events.length, 120);
                  const group = events.slice(Math.floor(i * span), Math.floor((i + 1) * span));
                  return group.find((e) => mapEventToAnimationStep(e).statusTone === 'error') ?? group[0];
                }).map((e) => {
                  const s = mapEventToAnimationStep(e);
                  return (
                    <span
                      key={e.seq}
                      title={'#' + e.seq + ' ' + s.caption}
                      style={{
                        background: s.statusTone === 'error' ? 'var(--bad)' : STATIONS[s.activeStation].color,
                      }}
                    />
                  );
                })}
              </div>
              <div className="line small">
                {Array.from(new Set(events.map((e) => mapEventToAnimationStep(e).activeStation))).map(
                  (id) => (
                    <span key={id}>
                      <i style={{ color: STATIONS[id].color }} />
                      {STATIONS[id].label}
                    </span>
                  ),
                )}
              </div>
            </section>
          )}
          <section className="panel">
            <div className="row">
              <h2>Recent workflows</h2>
              <button className="link" onClick={() => onNavigate('runs')}>
                Run history <ArrowUpRight />
              </button>
            </div>
            {runs.slice(0, 5).map((x) => (
              <button className="entry" key={x.run_id} onClick={() => onSelectRun(x.run_id, 'world')}>
                <Workflow className="dim" />
                <span className="grow">
                  {title(x)}
                  <small>
                    {mode(x)} · {date(x.created_at)}
                  </small>
                </span>
                <Status value={x.run_status} />
                <ArrowUpRight />
              </button>
            ))}
            {!runs.length && (
              <button className="entry" onClick={onNewTask}>
                Create a workflow <PlusCircle />
              </button>
            )}
          </section>
        </div>
        <div className="stack">
          {ver && (
            <section className="panel stack">
              <div className="line">
                <ShieldCheck className={ver.passed ? 'good' : 'bad'} />
                <h2>Goal {ver.passed ? 'verified' : 'rejected'}</h2>
              </div>
              <p>{ver.summary}</p>
              <button className="link" onClick={() => onNavigate('runs')}>
                Inspect evidence <ArrowRight />
              </button>
            </section>
          )}
          <section className="panel stack">
            <div className="row">
              <h2>Runtime</h2>
              <button className="link" title="Diagnostics" onClick={() => onNavigate('settings')}>
                <ArrowUpRight />
              </button>
            </div>
            <div className="row">
              Local model{' '}
              <b>
                {modelStatus?.model_available
                  ? modelStatus.configured_model
                  : modelStatus
                    ? 'Unavailable'
                    : 'Checking…'}
              </b>
            </div>
            <div className="row">
              Active workflows{' '}
              <b>
                {runs.filter((x) => x.run_status === 'running').length} / {runs.length}
              </b>
            </div>
            <div className="row">
              Docker isolation{' '}
              <b className={capabilities?.sandbox.docker_available ? 'good' : 'warn'}>
                {capabilities
                  ? capabilities.sandbox.docker_available
                    ? 'Available'
                    : 'Unavailable'
                  : 'Unknown'}
              </b>
            </div>
          </section>
        </div>
      </div>
    </div>
  );
};
