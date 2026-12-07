// Take 30-omni-find: the run of 10-run found in CloudWatch Omni (sidebar collapsed, space selector hidden). Agent cost
// (the cost by agent), then Agent traces sorted by tokens, largest first (the top row). The time range of both views
// is narrowed to this run: the past N minutes, N the age of the newest slow run before the fix plus 4 (the eight
// other questions of --all ran in the minute or two before it), so no earlier run is in it.
//   demo_video/scenes/record.sh 30-omni-find 180
// Shots (each with its rec.text): cost, cost_by_agent, traces, slowest_row.
import { openPrivately, stillPrivate } from '../lib/private.mjs';
import { omniOrigin } from '../lib/session.mjs';
import { demoState, needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';

export const surfaces = ['omni'];

const BEFORE_MIN_CALLS = 20;   // take_state.py: a slow run before the fix has 20 or more tool calls
const SLOW_TEXT = '재전송 타이머';   // the slow question starts so (telemetry_demo/questions.py)

/** Minutes of the range: the newest slow run before the fix, its age rounded up, plus 4. */
async function rangeMinutes() {
  const newest = (await demoState()).slow_sessions.find(s => s.tool_calls >= BEFORE_MIN_CALLS);
  if (!newest) throw new Error('no slow run before the fix in Omni');
  return Math.ceil(newest.minutes_ago) + 4;
}

/** From Omni's home, open one of its views by its name and wait for `ready` to show. */
async function openView(page, rec, name, ready) {
  await page.getByText(name, { exact: true }).first().waitFor({ timeout: 30000 });
  await rec.tap(page.getByText(name, { exact: true }).first(), { key: name.toLowerCase().replace(/\s+/g, '_') });
  await page.getByText(ready, { exact: true }).first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(3000);
  await stillPrivate(page, 'omni');
}

/** Narrow the view's range to the past `minutes` minutes (the picker's time expression). */
async function narrow(page, rec, minutes) {
  await rec.tap(page.locator('button[aria-haspopup=dialog]', { hasText: /^Past / }).first(), { key: 'range' });
  const expression = page.locator('input[aria-label="Time expression"]');
  await expression.waitFor({ timeout: 10000 });
  await expression.fill('');
  await page.keyboard.type(`${minutes}m`, { delay: 120 });
  await page.waitForTimeout(600);
  await page.keyboard.press('Enter');
  rec.note('range', { minutes });
  await page.getByText(`Past ${minutes} minutes`, { exact: true }).first().waitFor({ timeout: 15000 });
  await page.mouse.move(24, 600);   // off the picker (its tooltip closes) onto the empty rail: no chart under the mouse
  await page.waitForTimeout(8000);
  await stillPrivate(page, 'omni');
}

export default async function storyboard({ page, rec, option }) {
  await needState({ deployed: true, code_state: 'before', slow_before_within: 45 });
  const minutes = await rangeMinutes();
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
  const top = await page.evaluate(() => {
    const head = document.querySelector('thead tr');
    const row = document.querySelector('tbody tr');
    if (!head || !row) return null;
    head.setAttribute('data-demo', 'traces-head');
    row.setAttribute('data-demo', 'traces-top');
    const a = window.__cam.rect('[data-demo="traces-head"]');
    const b = window.__cam.rect('[data-demo="traces-top"]');
    // the table scrolls sideways past the frame (LLM, Tools): the shot ends at the frame's right edge
    return a && b ? { x: a.x, y: a.y, w: Math.min(Math.max(a.w, b.w), 1880 - a.x), h: b.y + b.h - a.y, text: row.innerText } : null;
  });
  if (!top) throw new Error('the traces table has no row');
  if (!top.text.includes(SLOW_TEXT)) console.warn('slowest_row: the top row is not the slow question');
  await cam.region('slowest_row', top.x, top.y, top.w, top.h, { pad: 10, kmax: 1.6 }, `the top row, sorted by ${sorted}`);
  await rec.text('slowest_row');
  await cam.hold(8000);
}
