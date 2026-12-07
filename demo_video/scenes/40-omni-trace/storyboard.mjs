// Take 40-omni-trace: the trace of the newest slow run before the fix (take_state.py's slow_sessions), opened from
// Omni's Agent traces and shown full size: the timeline, the code agent's bar, its read_file rows one after another,
// and the chips above (duration, tokens, cost). The range is narrowed as in 30-omni-find, so the trace is in the table.
//   demo_video/scenes/record.sh 40-omni-trace 180
// Shots (each with its rec.text): detail, timeline, code_agent_bar, read_rows, chips.
import { openPrivately, stillPrivate } from '../lib/private.mjs';
import { demoState, needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';

export const surfaces = ['omni'];

const BEFORE_MIN_CALLS = 20;   // take_state.py: a slow run before the fix has 20 or more tool calls
const READ_ROWS = 6;           // the read_file rows in the read_rows shot (with the chat rows between them)
const BOTTOM = 1010;           // the command center's top edge on the frame: no shot reaches below it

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

/** The union of the elements' rectangles in the camera's page coordinates (each gets data-demo=`name`-<i>), cut at
 * `bottom`; null when none matches. */
const union = (page, name, selector, { first = 0, count = 99, bottom = 1080, right = 1920 } = {}) =>
  page.evaluate(([name, selector, first, count, bottom, right]) => {
    const found = [...document.querySelectorAll(selector)].filter(e => e.getBoundingClientRect().height > 0).slice(first, first + count);
    const rects = found.map((e, i) => { e.setAttribute('data-demo', `${name}-${i}`); return window.__cam.rect(`[data-demo="${name}-${i}"]`); }).filter(Boolean);
    if (!rects.length) return null;
    const x = Math.min(...rects.map(r => r.x)), y = Math.min(...rects.map(r => r.y));
    const x2 = Math.min(right, Math.max(...rects.map(r => r.x + r.w))), y2 = Math.min(bottom, Math.max(...rects.map(r => r.y + r.h)));
    return { x, y, w: x2 - x, h: y2 - y };
  }, [name, selector, first, count, bottom, right]);

export default async function storyboard({ page, rec, option }) {
  await needState({ deployed: true, slow_before_within: 60 });
  const newest = (await demoState()).slow_sessions.find(s => s.tool_calls >= BEFORE_MIN_CALLS);
  if (!newest) throw new Error('no slow run before the fix in Omni');
  const minutes = Math.ceil(newest.minutes_ago) + 4;
  await openPrivately(page, 'omni');
  await page.getByText('Agent traces', { exact: true }).first().waitFor({ timeout: 30000 });
  await rec.install();
  const cam = kit({ page, rec, option });

  await openView(page, rec, 'Agent traces', 'Total traces');
  await narrow(page, rec, minutes);
  const id = page.locator('tbody tr').getByText(newest.trace_id, { exact: true }).first();
  await id.waitFor({ timeout: 30000 });
  await rec.tap(id, { key: 'open_trace', label: 'the slow run' });
  rec.note('trace', { trace_id: newest.trace_id, seconds: newest.trace_seconds, tool_calls: newest.tool_calls });
  await page.locator('[data-testid=trace-flyout-meta-duration]').first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(2000);
  await rec.tap(page.locator('button[aria-label="Expand"]:not([title])').first(), { key: 'full_size' });
  await page.waitForTimeout(2500);
  const center = page.locator('[data-testid=command-center-orb-minimize]:visible, [data-testid=command-center-minimize]:visible');
  if (await center.count()) { await rec.tap(center.first(), { key: 'hide_command_center' }); await page.waitForTimeout(1000); }
  await page.getByText('invoke_agent code_agent', { exact: true }).first().waitFor({ timeout: 30000 });
  await stillPrivate(page, 'omni');

  await cam.reset('detail', 'the trace, full size');
  await rec.text('detail');
  await cam.hold(5000);

  // the span list: each row (a name and its bar) is the first ancestor of the name's button that is over 1000 px wide;
  // the timeline (the rows, their bars and the minimap) the first that is over 1100 px wide and 700 px high
  const spans = await page.evaluate(() => {
    const names = [...document.querySelectorAll('button[aria-pressed]')].filter(b => b.getBoundingClientRect().height > 0);
    const up = (e, fits) => { while (e && !fits(e.getBoundingClientRect())) e = e.parentElement; return e; };
    const row = b => up(b, r => r.width > 1000);
    const named = text => names.find(b => b.textContent.trim().replace(/\s+/g, ' ') === text);
    const code = named('invoke_agent code_agent'), ask = named('execute_tool ask_code_agent');
    if (!code) return null;
    const box = (e, key) => { e.setAttribute('data-demo', key); return window.__cam.rect(`[data-demo="${key}"]`); };
    const lane = box(up(code, r => r.width > 1100 && r.height > 700), 'timeline');
    const codeRow = box(row(code), 'code-row');
    const askRow = ask ? box(row(ask), 'ask-row') : codeRow;
    return { lane, bar: { x: askRow.x, y: askRow.y, w: codeRow.w, h: codeRow.y + codeRow.h - askRow.y } };
  });
  if (!spans) throw new Error("the code agent's row is not on the screen");
  const lane = { ...spans.lane, h: Math.min(spans.lane.h, BOTTOM - spans.lane.y) };
  await cam.region('timeline', lane.x, lane.y, lane.w, lane.h, { pad: 6, kmax: 1.3 }, 'the timeline');
  await rec.text('timeline');
  await cam.hold(6000);

  // the code agent's row and bar, with the document agent's call of it above
  await cam.region('code_agent_bar', spans.bar.x, spans.bar.y, spans.bar.w, spans.bar.h, { pad: 14, kmax: 1.7 }, "the code agent's bar");
  await rec.text('code_agent_bar');
  await cam.hold(7000);
  await cam.reset('wide');

  // the span list scrolled (its own scroll box, smoothly) until the code agent's row is at its top: its read_file rows
  // fill the list below it
  await page.evaluate(() => {
    const row = document.querySelector('[data-demo="code-row"]');
    let box = row?.parentElement;
    while (box && !(box.scrollHeight > box.clientHeight + 10 && /(auto|scroll)/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
    if (box) box.scrollBy({ top: row.getBoundingClientRect().top - box.getBoundingClientRect().top - 40, behavior: 'smooth' });
  });
  rec.note('scrolled_to_code_agent');
  await page.waitForTimeout(2500);
  const reads = await page.evaluate(([n, bottom]) => {
    const up = (e, fits) => { while (e && !fits(e.getBoundingClientRect())) e = e.parentElement; return e; };
    const rows = [...document.querySelectorAll('button[aria-pressed]')]
      .filter(b => /^execute_tool ?read_file$/.test(b.textContent.trim()))
      .map(b => up(b, r => r.width > 1000))
      .filter(r => { const b = r?.getBoundingClientRect(); return b && b.height > 0 && b.top > 150 && b.bottom < bottom; })
      .slice(0, n);
    if (!rows.length) return null;
    rows[0].setAttribute('data-demo', 'read-first'); rows[rows.length - 1].setAttribute('data-demo', 'read-last');
    const a = window.__cam.rect('[data-demo="read-first"]'), b = window.__cam.rect('[data-demo="read-last"]');
    return { x: a.x, y: a.y, w: a.w, h: b.y + b.h - a.y, shown: rows.length };
  }, [READ_ROWS, BOTTOM]);
  if (!reads) throw new Error('no read_file row on the screen');
  rec.note('read_rows', { rows: reads.shown });
  await cam.region('read_rows', reads.x, reads.y, reads.w, reads.h, { pad: 12, kmax: 1.6 }, 'read_file, one file a call');
  await rec.text('read_rows');
  await cam.hold(7000);

  const chips = await union(page, 'chip', ['spans', 'duration', 'tokens', 'cost'].map(k => `[data-testid="trace-flyout-meta-${k}"]`).join(', '));
  if (!chips) throw new Error('the trace chips were not found');
  await cam.region('chips', chips.x, chips.y, chips.w, chips.h, { pad: 16, kmax: 1.8 }, 'duration, tokens and cost');
  await rec.text('chips');
  await cam.hold(8000);
}
