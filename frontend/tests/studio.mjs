// Read-only UI regression suite. Run from frontend with the development server and API running.
import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import { createRequire } from 'node:module';
const require = createRequire(import.meta.url);
const out = '../artifacts/agent-world-4';
fs.mkdirSync(out, { recursive: true });
const browser = await chromium.launch({
  channel: process.env.BROWSER_CHANNEL || 'chrome',
  args: ['--enable-unsafe-swiftshader'],
});
const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
const errors = [],
  audit = {};
const pause = (ms) => page.waitForTimeout(ms);
const control = (name) => page.getByTitle(name, { exact: true });
const btn = (name) => page.getByRole('button', { name, exact: true });
const nav = async (name) => {
  if (page.viewportSize().width <= 960) await control('Menu').click();
  await page.locator('.side').getByTitle(name, { exact: true }).click();
  await pause(380);
};
page.on('pageerror', (e) => errors.push(e.message));
page.on('console', (m) => {
  if (m.type() === 'error') console.error(m.text().slice(0, 200));
});
page.setDefaultTimeout(8000);
async function capture(name, fullPage = false) {
  await pause(450);
  const path = out + '/' + name + '.png';
  const data = await page.screenshot({ animations: 'disabled', path, fullPage });
  const dimensions = await page.evaluate(() => [document.documentElement.scrollWidth, innerWidth]);
  assert.equal(dimensions[0], dimensions[1], name + ' overflows viewport');
  if (process.env.BASELINE) {
    const file = process.env.BASELINE + '/' + name + '.png';
    if (fs.existsSync(file)) {
      const baseline = fs.readFileSync(file).toString('base64');
      const change = await page.evaluate(
        async (images) => {
          const [a, b] = await Promise.all(
            images.map(async (src) => {
              const img = new Image();
              img.src = 'data:image/png;base64,' + src;
              await img.decode();
              const canvas = document.createElement('canvas');
              canvas.width = img.width;
              canvas.height = img.height;
              const c = canvas.getContext('2d');
              c.drawImage(img, 0, 0);
              return c.getImageData(0, 0, img.width, img.height).data;
            }),
          );
          if (a.length !== b.length) return 1;
          let changed = 0;
          for (let i = 0; i < a.length; i += 4)
            if (Math.abs(a[i] - b[i]) + Math.abs(a[i + 1] - b[i + 1]) + Math.abs(a[i + 2] - b[i + 2]) > 85)
              changed++;
          return (changed * 4) / a.length;
        },
        [baseline, data.toString('base64')],
      );
      if (change > 0.025) errors.push(name + ' changed ' + (change * 100).toFixed(2) + '%');
    }
  }
  if (!process.env.QUICK) {
    const issues = await page.evaluate(async () =>
      (
        await window.axe.run(document, {
          runOnly: { type: 'tag', values: ['wcag2a', 'wcag2aa', 'wcag21a', 'wcag21aa'] },
        })
      ).violations.map((v) => [v.id, v.impact, v.nodes.slice(0, 4).map((n) => [n.target, n.failureSummary])]),
    );
    audit[name] = issues;
    console.log(name, issues.map((v) => v[0]).join(','));
  }
}
try {
  await page.route('**/api/**', (r) => (r.request().method() === 'GET' ? r.continue() : r.abort()));
  await page.goto(process.env.STUDIO_URL || 'http://127.0.0.1:5173');
  await page.addScriptTag({ path: require.resolve('axe-core/axe.min.js') });
  const runs = await page.evaluate(async () => await (await fetch('/api/v1/runs')).json());
  const run = runs.find(
    (r) => r.scenario_id === 'selective_replanning' && r.replan_count && r.run_status === 'completed',
  );
  assert(run, 'A completed selective replanning recording is required.');
  const events = await page.evaluate(
    async (id) => (await (await fetch('/api/v1/runs/' + id + '/events')).json()).events,
    run.run_id,
  );
  const failure =
    events.findIndex((e) => e.event_type === 'verification_completed' && e.payload.passed === false) + 1;
  await page.getByLabel('Active Run', { exact: true }).selectOption(run.run_id);
  await page.locator('.trace span').first().waitFor();
  await pause(1600);
  await capture('01-command', true);
  await nav('Agent World');
  await page.locator('.viewport canvas').waitFor();
  await pause(1450);
  await capture('02-world');
  await btn('Investigate').click();
  const seek = (n) => page.getByLabel('Event position').fill(String(n));
  await seek(5);
  assert(!/Verified/.test(await page.locator('.eventInfo').innerText()));
  await seek(failure);
  await capture('03-evidence');
  assert.match(await page.locator('.eventInfo').innerText(), /FAILED/);
  await btn('Operate').click();
  await control('Bookmark current event').click();
  await control('Event history').click();
  assert((await page.locator('.virtual button').count()) <= 22);
  await control('Close').click();
  await btn('Present').click();
  await capture('04-guide');
  await btn('Operate').click();
  await pause(550);
  await control('Explore in 3D').click();
  await pause(600);
  await page.locator('.orbitModel canvas').waitFor({ timeout: 18000 });
  await page.locator('.orbitLoading').waitFor({ state: 'hidden', timeout: 18000 });
  await capture('05-orbit');
  await control('Switch to Phaser laboratory').click();
  await control('Fullscreen').click();
  await control('Exit fullscreen').click();
  await page.getByLabel('Playback speed').selectOption('4');
  await control('Play events').click();
  await pause(980);
  await control('Pause visualization').click();
  const n = await page.getByLabel('Event position').inputValue();
  assert(+n > failure);
  await pause(550);
  assert.equal(n, await page.getByLabel('Event position').inputValue());
  if (!process.env.QUICK) {
    for (const [i, name] of [
      'Workflows',
      'Memory',
      'Recovery',
      'Research Lab',
      'Run History',
      'Settings',
      'New Workflow',
    ].entries()) {
      await nav(name);
      if (i === 2) assert(await btn('Resume latest').isDisabled());
      await capture(String(6 + i).padStart(2, '0') + '-' + name.replace(' ', '-'), true);
      if (i === 2) {
        const link = page.getByRole('button', { name: /Replay from save/ });
        if (await link.count()) {
          await link.click();
          await page.locator('.viewport canvas').waitFor();
          assert(+(await page.getByLabel('Event position').inputValue()) > 1);
        }
      }
      if (i === 3) {
        for (const label of ['Export SVG', 'CSV']) {
          const download = page.waitForEvent('download');
          await btn(label).click();
          const file = await download;
          assert((await fs.promises.stat(await file.path())).size > 50);
        }
        await btn('Historical live').click();
        await page.getByText('2 / 3', { exact: true }).first().waitFor();
        await btn('Post-fix live').click();
        const input = page.getByLabel('Verified audit file');
        await input.setInputFiles({
          name: 'invalid.json',
          mimeType: 'application/json',
          buffer: Buffer.from('{}'),
        });
        await page.getByText(/Could not verify/).waitFor();
        await input.setInputFiles(
          '../artifacts/phase2-adversarial-audit-20261224/live_validation_post_fix.json',
        );
        await page.getByText('4 / 4', { exact: true }).first().waitFor();
        await capture('13-audit', true);
        await btn('Historical live').click();
        await page.getByText('2 / 3', { exact: true }).first().waitFor();
      }
    }
    for (const width of [390, 1024]) {
      await page.setViewportSize({ width, height: width === 390 ? 900 : 768 });
      for (const name of [
        'Agent World',
        'Workflows',
        'Memory',
        'Recovery',
        'Research Lab',
        'Run History',
        'Settings',
        'New Workflow',
        'Command Centre',
      ]) {
        await nav(name);
        if (name === 'Agent World') await pause(1200);
        await capture(width + '-' + name.replace(' ', '-'));
      }
    }
  }
} finally {
  fs.writeFileSync(
    out + (process.env.QUICK ? '/quick.json' : '/audit.json'),
    JSON.stringify({ errors, audit }, null, 2),
  );
  await browser.close();
}
assert.deepEqual(errors, []);
assert.deepEqual(
  Object.entries(audit).filter(([, v]) => v.length),
  [],
);
