import type { RunSummary } from '../types';

export type ThemeMode = 'dark' | 'light';
export const THEME_STORAGE_KEY = 'aaflht_theme_mode';

export function loadStoredTheme(storage: Pick<Storage, 'getItem'> | null): ThemeMode {
  if (!storage) return 'dark';
  try {
    const val = storage.getItem(THEME_STORAGE_KEY);
    return val === 'light' ? 'light' : 'dark';
  } catch {
    return 'dark';
  }
}

export function saveStoredTheme(storage: Pick<Storage, 'setItem'> | null, theme: ThemeMode): void {
  if (!storage) return;
  try {
    storage.setItem(THEME_STORAGE_KEY, theme);
  } catch {
    // ignore storage quota errors
  }
}

export interface CommandCentreMetrics {
  totalRuns: number;
  completedRuns: number;
  blockedOrFailedRuns: number;
  activeRuns: number;
  verifiedCompletionRatePct: number | null;
  avgElapsedSeconds: number | null;
  avgToolCalls: number | null;
  totalReplans: number;
  recoverySuccessRuns: number;
  recoveryAttemptedRuns: number;
}

/**
 * Pure deterministic KPI calculation from actual backend RunSummary rows.
 * Returns null averages/rates when no runs exist — never fabricates values.
 */
export function computeCommandCentreMetrics(runs: RunSummary[]): CommandCentreMetrics {
  const totalRuns = runs.length;
  const completedRuns = runs.filter((r) => r.run_status === 'completed').length;
  const blockedOrFailedRuns = runs.filter((r) =>
    ['blocked', 'budget_exceeded', 'failed', 'cancelled'].includes(r.run_status)
  ).length;
  const activeRuns = runs.filter((r) =>
    ['queued', 'running', 'paused', 'approval_required', 'clarification_required'].includes(r.run_status)
  ).length;

  const terminalCount = completedRuns + blockedOrFailedRuns;
  const verifiedCompletionRatePct =
    terminalCount > 0 ? Math.round((completedRuns / terminalCount) * 1000) / 10 : null;

  const elapsedVals = runs
    .map((r) => r.elapsed_seconds)
    .filter((v): v is number => typeof v === 'number' && Number.isFinite(v) && v >= 0);
  const avgElapsedSeconds =
    elapsedVals.length > 0
      ? Math.round((elapsedVals.reduce((a, b) => a + b, 0) / elapsedVals.length) * 100) / 100
      : null;

  const avgToolCalls =
    totalRuns > 0
      ? Math.round((runs.reduce((a, r) => a + (r.total_tool_calls || 0), 0) / totalRuns) * 100) / 100
      : null;

  const totalReplans = runs.reduce((a, r) => a + (r.replan_count || 0), 0);

  const recoveryCandidates = runs.filter(
    (r) => r.execution_mode === 'controlled_failure' || (r.replan_count || 0) > 0
  );
  const recoverySuccessRuns = recoveryCandidates.filter((r) => r.run_status === 'completed').length;

  return {
    totalRuns,
    completedRuns,
    blockedOrFailedRuns,
    activeRuns,
    verifiedCompletionRatePct,
    avgElapsedSeconds,
    avgToolCalls,
    totalReplans,
    recoverySuccessRuns,
    recoveryAttemptedRuns: recoveryCandidates.length,
  };
}

/**
 * RFC 4180 CSV serialization for exporting verified benchmark tables.
 */
export function rowsToCsv(columns: string[], rows: Array<Record<string, unknown>>): string {
  const escapeCell = (val: unknown): string => {
    if (val === null || val === undefined) return '';
    const str = String(val);
    if (str.includes(',') || str.includes('"') || str.includes('\n') || str.includes('\r')) {
      return `"${str.replace(/"/g, '""')}"`;
    }
    return str;
  };
  const header = columns.map(escapeCell).join(',');
  const body = rows.map((row) => columns.map((c) => escapeCell(row[c])).join(','));
  return [header, ...body].join('\n');
}

export function triggerFileDownload(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}
