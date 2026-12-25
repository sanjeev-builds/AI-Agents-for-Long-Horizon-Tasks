import { ApiError } from '../api';
import type { RunSummary } from '../types';

export const ACTIVE_RUN_STORAGE_KEY = 'aaflht_active_run_id';

export interface StorageLike {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
  removeItem(key: string): void;
}

export function isRunNotFoundError(err: unknown): boolean {
  return err instanceof ApiError && err.status === 404;
}

export function loadStoredRunId(storage?: StorageLike | null): string | null {
  if (!storage) return null;
  try {
    const val = storage.getItem(ACTIVE_RUN_STORAGE_KEY);
    return val && val.trim().length > 0 ? val.trim() : null;
  } catch {
    return null;
  }
}

export function saveStoredRunId(storage: StorageLike | null | undefined, runId: string): void {
  if (!storage) return;
  try {
    storage.setItem(ACTIVE_RUN_STORAGE_KEY, runId);
  } catch {
    // ignore storage quota / privacy mode failures
  }
}

export function clearStoredRunId(storage?: StorageLike | null): void {
  if (!storage) return;
  try {
    storage.removeItem(ACTIVE_RUN_STORAGE_KEY);
  } catch {
    // ignore storage failures
  }
}

/**
 * Reconciles a failed run fetch against the persisted run list.
 * - On genuine HTTP 404 (deleted or nonexistent run): clears stale localStorage key and falls back to newest valid run (or null).
 * - On temporary API / network / 5xx errors: preserves stored run ID and surfaces the error honestly.
 */
export function reconcileRunFetchError(
  err: unknown,
  currentRunId: string,
  knownRuns: RunSummary[],
  storage?: StorageLike | null
): { handledAsMissing: boolean; nextRunId: string | null; errorMessage: string | null } {
  if (isRunNotFoundError(err)) {
    const fallback = knownRuns.find((r) => r.run_id !== currentRunId)?.run_id ?? null;
    if (fallback) {
      saveStoredRunId(storage, fallback);
    } else {
      clearStoredRunId(storage);
    }
    return { handledAsMissing: true, nextRunId: fallback, errorMessage: null };
  }
  return {
    handledAsMissing: false,
    nextRunId: currentRunId,
    errorMessage: err instanceof Error ? err.message : 'Failed to load run details',
  };
}
