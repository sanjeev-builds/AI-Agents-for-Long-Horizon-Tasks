import { Check, Copy, Maximize, Minimize, Plus } from 'lucide-react';
import React, { useState } from 'react';
import type { RunSummary } from '../types';
export const human = (str?: string | null) =>
  str ? str.replaceAll('_', ' ').replace(/^./, (s) => s.toUpperCase()) : '—';
export const mode = (r: RunSummary) =>
  ({
    live: 'Live model',
    offline_demo: 'Offline demo',
    historical_replay: 'Historical replay',
    controlled_failure: 'Scripted failure',
  })[r.execution_mode] || human(r.execution_mode);
export const date = (s: string) =>
  new Date(s).toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
export const duration = (r: RunSummary) =>
  r.elapsed_seconds == null
    ? '—'
    : r.elapsed_seconds < 1
      ? Math.round(r.elapsed_seconds * 1000) + ' ms'
      : +r.elapsed_seconds.toFixed(2) + ' s';
export const title = (r: RunSummary) => r.user_goal.split(/; | -> /)[0] || r.user_goal || human(r.domain);
export const domain = (r: RunSummary) => human(r.domain.replace(/_v\d+$/, '')).replace('json', 'JSON');
export function Status({ value }: { value: string }) {
  return (
    <span
      className={
        'status ' +
        (/^(completed|verified|passed|success|ok|available)$/.test(value)
          ? 'good'
          : /fail|invalid|reject|exceeded|unreachable/.test(value)
            ? 'bad'
            : /blocked|pending|require|untrusted|retry|paused|unavailable/.test(value)
              ? 'warn'
              : /running|active/.test(value)
                ? 'blue'
                : '')
      }
    >
      <i />
      {human(value)}
    </span>
  );
}
export function CopyId({ value }: { value: string }) {
  const [label, set] = useState('Copy');
  return (
    <button
      className="copy"
      title={label + ' ' + value}
      onClick={async () => {
        try {
          await navigator.clipboard.writeText(value);
          set('Copied');
        } catch {
          set('Copy failed');
        }
        setTimeout(() => set('Copy'), 2000);
      }}
    >
      <code>{value}</code>
      {label === 'Copied' ? <Check /> : <Copy />}
      {label !== 'Copy' && label}
    </button>
  );
}
export function Raw({ value, label = 'View record' }: { value: unknown; label?: string }) {
  const [expanded, show] = useState(false);
  return (
    <details onToggle={(e) => show(e.currentTarget.open)}>
      <summary>{label}</summary>
      {expanded && <pre>{JSON.stringify(value, null, 2) ?? 'No recorded data'}</pre>}
    </details>
  );
}
export function Empty({ onNewTask, children }: { onNewTask: () => void; children?: React.ReactNode }) {
  return (
    <div className="panel stack">
      <h2>{children || 'Select a run or create a workflow to begin.'}</h2>
      <div>
        <button className="btn primary" onClick={onNewTask}>
          <Plus />
          New Workflow
        </button>
      </div>
    </div>
  );
}
export function Full({ target }: { target: React.RefObject<HTMLElement> }) {
  const [full, set] = useState(false);
  React.useEffect(() => {
    const f = () => set(document.fullscreenElement === target.current);
    document.addEventListener('fullscreenchange', f);
    return () => document.removeEventListener('fullscreenchange', f);
  }, []);
  return (
    <button
      className="btn"
      title={full ? 'Exit fullscreen' : 'Fullscreen'}
      onClick={() => (full ? document.exitFullscreen() : target.current?.requestFullscreen())}
    >
      {full ? <Minimize /> : <Maximize />}
    </button>
  );
}
