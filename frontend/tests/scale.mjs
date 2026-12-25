// Every synthetic record is isolated inside this Playwright browser context.
import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const origin = process.env.STUDIO_URL || 'http://127.0.0.1:5173';
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'chrome' });
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
page.setDefaultTimeout(18000);
const errors = [];
page.on('pageerror', (e) => errors.push(e.message));
const stats = {
  source: 'Synthetic browser-only fixtures',
  events: 50000,
  tasks: 10000,
  runs: 120,
  memory: 400,
};
const start = performance.now();
let recoveryQueries = 0;
try {
  const runs = await (await page.request.get(origin + '/api/v1/runs')).json();
  const meta = runs.find((r) => r.scenario_id === 'selective_replanning' && r.run_status === 'completed');
  const path = '/api/v1/runs/' + meta.run_id;
  const timestamp = meta.created_at;
  const tasks = Array.from({ length: stats.tasks }, (_, i) => ({
    subtask_id: 'job' + i,
    title: 'Synthetic task ' + i,
    status: 'pending',
    attempts: 0,
    required: true,
    depends_on: i ? ['job' + (i - 1)] : [],
    artifact_dependencies: [],
  }));
  const events = Array.from({ length: stats.events }, (_, i) => ({
    seq: i + 1,
    timestamp,
    task_id: 'benchmark',
    subtask_id: 'job' + Math.floor(i / 5),
    event_type: [
      'subtask_started',
      'tool_call_started',
      'execution_reported',
      'verification_started',
      'verification_completed',
    ][i % 5],
    payload: { passed: i % 5 === 4 ? true : undefined },
  }));
  const memory = await (await page.request.get(origin + path + '/memory')).json();
  const records = Array.from({ length: stats.memory }, (_, i) => ({
    ...memory.records[0],
    memory_id: 'bench' + i,
    content: 'Synthetic record ' + i,
    artifact_hashes: {},
  }));
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    if (request.method() !== 'GET') {
      errors.push(request.method());
      return route.abort();
    }
    const { pathname } = new URL(request.url());
    if (pathname === '/api/v1/runs')
      return route.fulfill({
        json: Array.from({ length: stats.runs }, (_, i) => (i ? { ...meta, run_id: 'synthetic' + i } : meta)),
      });
    if (pathname.endsWith('/recovery')) {
      recoveryQueries++;
      return route.fulfill({ json: { recovery_decisions: [] } });
    }
    if (pathname === path + '/events') return route.fulfill({ json: { events } });
    if (pathname === path + '/hierarchy')
      return route.fulfill({ json: { requirements: tasks, milestones: [] } });
    if (pathname === path + '/memory')
      return route.fulfill({ json: { ...memory, count: stats.memory, records } });
    if (pathname.includes('synthetic')) {
      errors.push('Unexpected synthetic request');
      return route.abort();
    }
    return route.continue();
  });
  const nav = async (name) => page.locator('.side').getByTitle(name, { exact: true }).click();
  await page.goto(origin);
  await page
    .getByText(/50000 events/)
    .first()
    .waitFor();
  await nav('Workflows');
  await page.getByText('Explore 10001 nodes', { exact: true }).waitFor();
  const search = page.getByPlaceholder('Find a task, status or requirement');
  await search.fill('Synthetic task 9999');
  await search.press('Enter');
  await page.locator('.node.chosen').getByText('Synthetic task 9999').waitFor();
  stats.mountedNodes = await page.locator('.node').count();
  assert(stats.mountedNodes > 0 && stats.mountedNodes < 16);
  await nav('Agent World');
  await page.getByText('Event 1 / 50000', { exact: true }).waitFor();
  await page.getByLabel('Event position').fill('49999');
  await page.getByTitle('Event history').click();
  await page.locator('.virtual button[aria-current="step"]').waitFor();
  stats.mountedEvents = await page.locator('.virtual button').count();
  assert(stats.mountedEvents <= 22);
  await nav('Memory');
  await page.getByTitle('Next page').click();
  await page.getByText('25–48 of 400', { exact: true }).waitFor();
  await nav('Run History');
  await page.getByText('1–20 of 120', { exact: true }).waitFor();
  await page.waitForTimeout(800);
  stats.recoveryRequests = recoveryQueries;
  assert(recoveryQueries > 0 && recoveryQueries <= 23);
  await page.getByTitle('Next page').click();
  await page.getByText('21–40 of 120', { exact: true }).waitFor();
  assert.deepEqual(errors, []);
  stats.elapsedMs = Math.round(performance.now() - start);
  console.log(stats);
  fs.mkdirSync('../artifacts/agent-world-4', { recursive: true });
  fs.writeFileSync('../artifacts/agent-world-4/scale.json', JSON.stringify(stats, null, 2));
} finally {
  await browser.close();
}
