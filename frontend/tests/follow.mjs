// A controlled, read-only EventSource test. Split one historical trace into two deliveries.
import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';
const origin = process.env.STUDIO_URL || 'http://127.0.0.1:5173';
const browser = await chromium.launch({ channel: process.env.BROWSER_CHANNEL || 'chrome' });
const page = await browser.newPage();
page.setDefaultTimeout(9000);
let release;
const gate = new Promise((resolve) => {
  release = resolve;
});
const errors = [];
page.on('pageerror', (e) => errors.push(e.message));
try {
  const runs = await (await page.request.get(origin + '/api/v1/runs')).json();
  const original = runs.find((r) => r.scenario_id === 'selective_replanning' && r.run_status === 'completed');
  const meta = { ...original, run_status: 'running', completed_at: null };
  const path = '/api/v1/runs/' + meta.run_id;
  const detail = await (await page.request.get(origin + path)).json();
  const recording = await (await page.request.get(origin + path + '/events')).json();
  let streams = 0;
  await page.route('**/api/**', async (route) => {
    const request = route.request();
    if (request.method() !== 'GET') {
      errors.push(request.method());
      return route.abort();
    }
    const url = new URL(request.url());
    if (url.pathname === '/api/v1/runs') return route.fulfill({ json: [meta] });
    if (url.pathname === path) return route.fulfill({ json: { ...detail, meta } });
    if (url.pathname === path + '/events')
      return route.fulfill({ json: { ...recording, events: recording.events.slice(0, 5) } });
    if (url.pathname === path + '/stream') {
      streams++;
      if (url.searchParams.get('after_seq') !== String(recording.events[4].seq))
        errors.push('Incorrect stream cursor');
      await gate;
      const tail = recording.events.slice(4, 9);
      const batch = [tail[0], tail[2], tail[1], tail[3], tail[4]];
      return route.fulfill({
        contentType: 'text/event-stream',
        body:
          'retry: 60000\n\n' +
          batch.map((e) => 'event: ' + e.event_type + '\ndata: ' + JSON.stringify(e) + '\n\n').join(''),
      });
    }
    return route.continue();
  });
  await page.goto(origin);
  await page.locator('.trace span').first().waitFor();
  await page.locator('.side').getByTitle('Agent World', { exact: true }).click();
  await page.getByText('Event 5 / 5', { exact: true }).waitFor();
  await page.getByTitle('Pause visualization').click();
  release();
  await page.getByText('Event 5 / 9', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'Investigate' }).click();
  assert.doesNotMatch(await page.locator('.eventInfo').innerText(), /Verified/);
  await page.getByRole('button', { name: 'Follow live' }).click();
  await page.getByText('Event 9 / 9', { exact: true }).waitFor();
  assert.deepEqual(errors, []);
  assert(streams >= 1);
  console.log(
    'Read-only SSE simulation passed. Paused at 5/9, followed to 9/9 with duplicates and reordered events.',
  );
} finally {
  release();
  await browser.close();
}
