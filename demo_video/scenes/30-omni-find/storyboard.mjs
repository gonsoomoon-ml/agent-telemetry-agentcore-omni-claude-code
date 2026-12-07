// Take 30-omni-find: this deployment's runs found in CloudWatch Omni (sidebar collapsed, space selector hidden). Agent
// cost (the cost by agent), then Agent traces sorted by tokens, largest first (the top row: the slow question). The time
// range of both views holds every run of this deployment and nothing earlier (lib/omni.mjs, deploymentRangeMinutes).
//   demo_video/scenes/record.sh 30-omni-find 180
// Shots (each with its rec.text): cost, cost_by_agent, traces, slowest_row.
import { openView, narrow, deploymentRangeMinutes } from '../lib/omni.mjs';
import { openPrivately, stillPrivate } from '../lib/private.mjs';
import { omniOrigin } from '../lib/session.mjs';
import { needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';

export const surfaces = ['omni'];

const SLOW_TEXT = '재전송 타이머';   // the slow question starts so (telemetry_demo/questions.py)

export default async function storyboard({ page, rec, option }) {
  await needState({ deployed: true, code_state: 'before', slow_before_within: 45 });
  const minutes = await deploymentRangeMinutes();
  await openPrivately(page, 'omni');
  await page.getByText('Agent cost', { exact: true }).first().waitFor({ timeout: 30000 });
  await rec.install();
  const cam = kit({ page, rec, option });

  // Agent cost: the cost of this run, by agent
  await openView(page, rec, 'Agent cost', 'Cost breakdown');
  await narrow(page, rec, minutes);
  await page.getByText('agenttelemetry_code_agent', { exact: false }).first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(2000);
  await cam.reset('cost', `Agent cost, the past ${minutes} minutes`);
  await rec.text('cost');
  await cam.hold(5000);
  // the flow from the cost type to each agent, with its labels (about the left nine tenths of the panel)
  const breakdown = await page.evaluate(() => {
    const bar = [...document.querySelectorAll('[data-testid=view-chrome-titlebar]')].find(e => e.textContent.startsWith('Cost breakdown'));
    const zone = bar?.closest('[data-testid=view-hover-zone]');
    if (!zone) return null;
    zone.setAttribute('data-demo', 'cost-breakdown');
    return window.__cam.rect('[data-demo="cost-breakdown"]');
  });
  if (!breakdown) throw new Error('the cost breakdown panel was not found');
  await cam.region('cost_by_agent', breakdown.x, breakdown.y, breakdown.w * 0.9, breakdown.h, { pad: 8, kmax: 1.5 }, 'the cost by agent');
  await rec.text('cost_by_agent');
  await cam.hold(8000);
  await cam.reset('wide');

  // Agent traces: the same range, the largest trace by tokens on top
  await page.goto(`${omniOrigin()}/home/`, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.getByText('Agent traces', { exact: true }).first().waitFor({ timeout: 30000 });
  await stillPrivate(page, 'omni');
  await rec.install();
  await openView(page, rec, 'Agent traces', 'Total traces');
  await narrow(page, rec, minutes);
  await page.locator('tbody tr', { hasText: SLOW_TEXT }).first().waitFor({ timeout: 30000 });
  await cam.reset('traces', `Agent traces, the past ${minutes} minutes`);
  await rec.text('traces');
  await cam.hold(4000);
  // Tokens sorts ascending at the first press and descending at the second; Latency when Tokens does not sort
  let sorted = null;
  for (const column of ['Tokens', 'Latency']) {
    const header = page.locator('th', { has: page.locator('button', { hasText: new RegExp(`^${column}$`) }) }).first();
    for (let press = 0; press < 2 && (await header.getAttribute('aria-sort')) !== 'descending'; press++) {
      await rec.tap(header.locator('button').first(), { key: `sort_${column.toLowerCase()}` });
      await page.waitForTimeout(2500);
    }
    if ((await header.getAttribute('aria-sort')) === 'descending') { sorted = column; break; }
  }
  if (!sorted) throw new Error('neither Tokens nor Latency sorts');
  rec.note('sorted', { column: sorted, order: 'descending' });
  await page.waitForTimeout(1500);
  // the top row from Time to Estimated cost (tokens and cost included), with the header above it
  const top = await page.evaluate(() => {
    const head = document.querySelector('thead tr');
    const row = document.querySelector('tbody tr');
    const cost = [...document.querySelectorAll('thead th')].find(th => th.textContent.trim().startsWith('Estimated cost'));
    const time = [...document.querySelectorAll('thead th')].find(th => th.textContent.trim().startsWith('Time'));
    if (!head || !row || !cost || !time) return null;
    head.setAttribute('data-demo', 'traces-head');
    row.setAttribute('data-demo', 'traces-top');
    time.setAttribute('data-demo', 'traces-time');
    cost.setAttribute('data-demo', 'traces-cost');
    const [a, b, t, c] = ['head', 'top', 'time', 'cost'].map(k => window.__cam.rect(`[data-demo="traces-${k}"]`));
    return a && b && t && c ? { x: t.x, y: a.y, w: c.x + c.w - t.x, h: b.y + b.h - a.y, text: row.innerText } : null;
  });
  if (!top) throw new Error('the traces table has no row');
  if (!top.text.includes(SLOW_TEXT)) throw new Error('slowest_row: the top row is not the slow question');
  await cam.region('slowest_row', top.x, top.y, top.w, top.h, { pad: 10, kmax: 2 }, `the top row, sorted by ${sorted}`);
  await rec.text('slowest_row');
  await cam.hold(8000);
}
