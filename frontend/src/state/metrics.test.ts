import { describe, expect, it } from 'vitest';
import type { RunSummary } from '../types';
import { computeCommandCentreMetrics, loadStoredTheme, rowsToCsv, saveStoredTheme } from './metrics';

function makeRun(overrides: Partial<RunSummary>): RunSummary {
  return {
    run_id: 'run_1',
    task_id: 'run_1',
    domain: 'revenue_v1',
    execution_mode: 'offline_demo',
    user_goal: 'test',
    run_status: 'completed',
    plan_version: 1,
    total_rounds: 2,
    total_tool_calls: 2,
    replan_count: 0,
    verified_requirements: 2,
    total_requirements: 2,
    created_at: '2026-12-24T00:00:00Z',
    elapsed_seconds: 1.5,
    ...overrides,
  };
}

describe('metrics and theme helpers', () => {
  it('returns null rates and averages when no runs exist', () => {
    const m = computeCommandCentreMetrics([]);
    expect(m.totalRuns).toBe(0);
    expect(m.verifiedCompletionRatePct).toBeNull();
    expect(m.avgElapsedSeconds).toBeNull();
    expect(m.avgToolCalls).toBeNull();
  });

  it('computes accurate KPI aggregates from real runs', () => {
    const m = computeCommandCentreMetrics([
      makeRun({ run_id: 'r1', run_status: 'completed', total_tool_calls: 4, replan_count: 1, elapsed_seconds: 2.0, execution_mode: 'controlled_failure' }),
      makeRun({ run_id: 'r2', run_status: 'blocked', total_tool_calls: 6, replan_count: 2, elapsed_seconds: 4.0, execution_mode: 'controlled_failure' }),
      makeRun({ run_id: 'r3', run_status: 'completed', total_tool_calls: 2, replan_count: 0, elapsed_seconds: 0.6, execution_mode: 'live' }),
    ]);
    expect(m.totalRuns).toBe(3);
    expect(m.completedRuns).toBe(2);
    expect(m.blockedOrFailedRuns).toBe(1);
    expect(m.verifiedCompletionRatePct).toBe(66.7);
    expect(m.avgToolCalls).toBe(4);
    expect(m.avgElapsedSeconds).toBe(2.2);
    expect(m.totalReplans).toBe(3);
    expect(m.recoveryAttemptedRuns).toBe(2);
    expect(m.recoverySuccessRuns).toBe(1);
  });

  it('escapes RFC 4180 CSV cells cleanly', () => {
    const csv = rowsToCsv(['name', 'note'], [{ name: 'A, "B"', note: 'line1\nline2' }]);
    expect(csv).toBe('name,note\n"A, ""B""","line1\nline2"');
  });

  it('persists and loads theme safely', () => {
    const store = new Map<string, string>();
    const mockStorage = {
      getItem: (k: string) => store.get(k) ?? null,
      setItem: (k: string, v: string) => {
        store.set(k, v);
      },
    };
    expect(loadStoredTheme(mockStorage)).toBe('dark');
    saveStoredTheme(mockStorage, 'light');
    expect(loadStoredTheme(mockStorage)).toBe('light');
  });
});
