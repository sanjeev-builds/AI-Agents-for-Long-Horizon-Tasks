import { describe, expect, it } from 'vitest';
import { ApiError } from '../api';
import {
  ACTIVE_RUN_STORAGE_KEY,
  clearStoredRunId,
  loadStoredRunId,
  reconcileRunFetchError,
  saveStoredRunId,
  type StorageLike,
} from './activeRunStorage';
import type { RunSummary } from '../types';

function createMemoryStorage(initial: Record<string, string> = {}): StorageLike {
  const map = new Map<string, string>(Object.entries(initial));
  return {
    getItem: (k) => (map.has(k) ? map.get(k)! : null),
    setItem: (k, v) => {
      map.set(k, v);
    },
    removeItem: (k) => {
      map.delete(k);
    },
  };
}

function makeRun(run_id: string): RunSummary {
  return {
    run_id,
    task_id: run_id,
    domain: 'revenue_v1',
    execution_mode: 'offline_demo',
    user_goal: 'test',
    run_status: 'completed',
    model_name: 'scripted:normal_success',
    created_at: '2026-12-24T05:00:00Z',
    plan_version: 1,
    total_rounds: 2,
    total_tool_calls: 2,
    replan_count: 0,
    verified_requirements: 2,
    total_requirements: 2,
  };
}

describe('activeRunStorage (N02 stale localStorage handling)', () => {
  it('clears stale run ID on genuine HTTP 404 and falls back to newest existing run', () => {
    const store = createMemoryStorage({ [ACTIVE_RUN_STORAGE_KEY]: 'run_deleted_old' });
    const res = reconcileRunFetchError(
      new ApiError("Run 'run_deleted_old' not found.", 404),
      'run_deleted_old',
      [makeRun('run_valid_newest')],
      store
    );
    expect(res.handledAsMissing).toBe(true);
    expect(res.nextRunId).toBe('run_valid_newest');
    expect(res.errorMessage).toBeNull();
    expect(loadStoredRunId(store)).toBe('run_valid_newest');
  });

  it('clears localStorage completely on 404 when no valid runs remain', () => {
    const store = createMemoryStorage({ [ACTIVE_RUN_STORAGE_KEY]: 'run_deleted_only' });
    const res = reconcileRunFetchError(
      new ApiError("Run 'run_deleted_only' not found.", 404),
      'run_deleted_only',
      [],
      store
    );
    expect(res.handledAsMissing).toBe(true);
    expect(res.nextRunId).toBeNull();
    expect(res.errorMessage).toBeNull();
    expect(loadStoredRunId(store)).toBeNull();
  });

  it('preserves stored run ID and surfaces error on temporary 503 or network errors', () => {
    const store = createMemoryStorage();
    saveStoredRunId(store, 'run_active_123');

    const res503 = reconcileRunFetchError(
      new ApiError('Transient storage error', 503),
      'run_active_123',
      [makeRun('run_other')],
      store
    );
    expect(res503.handledAsMissing).toBe(false);
    expect(res503.nextRunId).toBe('run_active_123');
    expect(res503.errorMessage).toBe('Transient storage error');
    expect(loadStoredRunId(store)).toBe('run_active_123');

    const resNet = reconcileRunFetchError(
      new TypeError('Failed to fetch'),
      'run_active_123',
      [makeRun('run_other')],
      store
    );
    expect(resNet.handledAsMissing).toBe(false);
    expect(resNet.nextRunId).toBe('run_active_123');
    expect(resNet.errorMessage).toBe('Failed to fetch');

    clearStoredRunId(store);
    expect(loadStoredRunId(store)).toBeNull();
  });
});
