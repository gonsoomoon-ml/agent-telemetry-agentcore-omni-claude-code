// Take 40-omni-trace: the trace of the newest slow run before the fix (take_state.py's slow_sessions), opened from
// Omni's Agent traces and shown full size: the timeline, the code agent's bar, its read_file rows one after another,
// and the chips above (duration, tokens, cost). The range is narrowed to that run (lib/omni.mjs), so the trace is in the
// table.
//   demo_video/scenes/record.sh 40-omni-trace 180
// Shots (each with its rec.text): detail, timeline, code_agent_bar, read_rows, chips.
import { openView, narrow, newestBefore, rangeMinutes } from '../lib/omni.mjs';
import { openPrivately, stillPrivate } from '../lib/private.mjs';
import { needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';

export const surfaces = ['omni'];

const BOTTOM = 1010;           // the command center's top edge on the frame: no shot reaches below it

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
  const newest = await newestBefore();
  const minutes = rangeMinutes(newest);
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

  // the span list scrolled (its own scroll box, at once: a smooth scroll overshoots) until the code agent's row is
  // where the list's first row was: then its read_file calls, one file each, fill the list below it with the model
  // calls between them. The list is virtualized, so the row is found again by its name after each step.
  const listTop = await page.evaluate(() => {
    const tops = [...document.querySelectorAll('button[aria-pressed]')].map(b => {
      let r = b; while (r && r.getBoundingClientRect().width <= 1000) r = r.parentElement;
      return r ? r.getBoundingClientRect() : null;
    }).filter(r => r && r.height > 0 && r.top > 300).map(r => r.top);
    return Math.min(...tops);
  });
  for (let step = 0; step < 4; step++) {
    const off = await page.evaluate(top => {
      const name = [...document.querySelectorAll('button[aria-pressed]')]
        .find(b => b.textContent.trim().replace(/\s+/g, ' ') === 'invoke_agent code_agent');
      if (!name) return null;
      let box = name.parentElement;
      while (box && !(box.scrollHeight > box.clientHeight + 10 && /(auto|scroll)/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
      let row = name; while (row && row.getBoundingClientRect().width <= 1000) row = row.parentElement;
      const off = Math.round(row.getBoundingClientRect().top - top);
      if (box && Math.abs(off) > 1) box.scrollTop += off;
      return off;
    }, listTop);
    if (off === null) throw new Error("the code agent's row is not in the span list");
    await page.waitForTimeout(400);
    if (Math.abs(off) <= 1) break;
  }
  rec.note('scrolled_to_code_agent');
  await page.waitForTimeout(1500);
  // the region: from the code agent's row, a whole number of rows tall (to the bottom of the screen, above the command
  // center's input if it still shows) and 16:9 wide (names and bars), so the frame shows whole rows only
  const reads = await page.evaluate(() => {
    const names = [...document.querySelectorAll('button[aria-pressed]')].filter(b => b.getBoundingClientRect().height > 0);
    const codeName = names.find(b => b.textContent.trim().replace(/\s+/g, ' ') === 'invoke_agent code_agent');
    if (!codeName) return null;
    let code = codeName;
    while (code && code.getBoundingClientRect().width <= 1000) code = code.parentElement;
    code.setAttribute('data-demo', 'code-row-now');
    const box = code.getBoundingClientRect();
    const input = [...document.querySelectorAll('[data-testid=floating-command-center] [role=combobox]')]
      .map(e => e.getBoundingClientRect()).find(r => r.height > 0);
    const bottom = Math.min(window.innerHeight - 4, input ? input.top - 4 : Infinity);
    const rows = Math.min(Math.floor((bottom - box.top) / box.height), Math.floor(box.width * 9 / 16 / box.height));
    const shown = names.filter(b => {
      const r = b.getBoundingClientRect();
      return r.top >= box.top && r.bottom <= box.top + rows * box.height && /^execute_tool ?read_file$/.test(b.textContent.trim());
    }).length;
    const a = window.__cam.rect('[data-demo="code-row-now"]');
    const h = rows * a.h;
    return { x: a.x, y: a.y, w: h * 16 / 9, h, rows, shown };
  });
  if (!reads || !reads.shown) throw new Error('no read_file row below the code agent on the screen');
  rec.note('read_rows', { rows: reads.rows, read_file: reads.shown });
  await cam.region('read_rows', reads.x, reads.y, reads.w, reads.h, { pad: 0, kmax: 3, anchorTop: true }, 'read_file, one file a call');
  await rec.text('read_rows');
  await cam.hold(7000);

  const chips = await union(page, 'chip', ['spans', 'duration', 'tokens', 'cost'].map(k => `[data-testid="trace-flyout-meta-${k}"]`).join(', '));
  if (!chips) throw new Error('the trace chips were not found');
  await cam.region('chips', chips.x, chips.y, chips.w, chips.h, { pad: 16, kmax: 1.8 }, 'duration, tokens and cost');
  await rec.text('chips');
  await cam.hold(8000);
}
