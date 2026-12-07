// Take 71-omni-compare: CloudWatch Omni's Compare of two runs of the slow question: the newest run before the fix
// (Trace A) and the rerun of 70-rerun after it (Trace B, the session its line printed, read from 70-rerun's texts).
// Both rows are ticked in Agent traces, Compare opens them side by side: the numbers (duration, spans, tokens, model
// and tool calls) and the two timelines.
//   demo_video/scenes/record.sh 70-rerun 120      (first; then wait until take_state.py shows that session as "after")
//   demo_video/scenes/record.sh 71-omni-compare 180
// Notes: range (minutes), traces (before and after: trace IDs, seconds, tool calls). Shots (each with its rec.text):
// two_rows, compare, compare_numbers, compare_timelines.
import fs from 'node:fs';
import path from 'node:path';
import { openView, narrow, newestBefore, rangeMinutes, unionRect } from '../lib/omni.mjs';
import { openPrivately, stillPrivate } from '../lib/private.mjs';
import { OUT } from '../lib/session.mjs';
import { demoState, needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';

export const surfaces = ['omni'];

const BOTTOM = 1010;           // the command center's top edge on the frame, when it shows: no shot reaches below it
const RERUN_TEXTS = path.join(OUT, 'raw', '70-rerun.texts.txt');

/** The session and code tool calls that 70-rerun's line printed (its texts; a wrapped line is joined back). */
export function rerunLine(text) {
  const joined = text.split('\n').join('');
  const all = [...joined.matchAll(/slow session=(agenttelemetry-slow-\d{8}-\d{6}-[a-z]{12})\s*seconds=([\d.]+)\s*doc_tokens=\d+\s*code_tool_calls=(\d+)/g)];
  if (!all.length) return null;
  const [, session, seconds, calls] = all[all.length - 1];
  return { session, seconds: Number(seconds), code_tool_calls: Number(calls) };
}

/** Mark the smallest drawn element inside the Compare view whose text is `text` (data-demo=`key`); its selector, or
 * null. */
const mark = (page, key, text) => page.evaluate(([key, text]) => {
  const host = document.querySelector('[data-testid=trace-compare-host-view]') || document.body;
  const hits = [...host.querySelectorAll('*')].filter(e => e.textContent.trim() === text && e.getBoundingClientRect().height > 0);
  const leaf = hits.find(e => ![...e.children].some(c => c.textContent.trim() === text));
  if (!leaf) return null;
  leaf.setAttribute('data-demo', key);
  return `[data-demo="${key}"]`;
}, [key, text]);

export default async function storyboard({ page, rec, option }) {
  await needState({ slow_after_within: 60, slow_before_within: 180 });
  if (!fs.existsSync(RERUN_TEXTS)) throw new Error('no 70-rerun take: record it first');
  const line = rerunLine(fs.readFileSync(RERUN_TEXTS, 'utf8'));
  if (!line) throw new Error("70-rerun's texts hold no line of the slow question");
  const after = (await demoState()).slow_sessions.find(s => s.session === line.session);
  if (!after || after.kind !== 'after') throw new Error(`the rerun's session is not in Omni as a run after the fix yet (${after ? after.kind : 'not found'})`);
  // the trace counts every execute_tool span: the code agent's, plus the document agent's lookup_spec and ask_code_agent
  // (the 20:47 before run: 37 + 2 = 39; the rerun: 1 + 2 = 3)
  if (after.tool_calls !== line.code_tool_calls + 2) {
    throw new Error(`the rerun's trace is not complete yet: ${after.tool_calls} tool calls, the line said ${line.code_tool_calls} + 2`);
  }
  const before = await newestBefore();
  const minutes = rangeMinutes(before);
  await openPrivately(page, 'omni');
  await page.getByText('Agent traces', { exact: true }).first().waitFor({ timeout: 30000 });
  await rec.install();
  const cam = kit({ page, rec, option });

  await openView(page, rec, 'Agent traces', 'Total traces');
  await narrow(page, rec, minutes);
  rec.note('traces', { before: before.trace_id, before_seconds: before.trace_seconds, before_tool_calls: before.tool_calls,
    after: after.trace_id, after_seconds: after.trace_seconds, after_tool_calls: after.tool_calls });
  // Trace A is the row ticked first: the run before the fix, so that Compare shows the rerun's changes against it
  const rows = {};
  for (const [key, run] of [['before', before], ['after', after]]) {
    const row = page.locator('tbody tr').filter({ hasText: run.trace_id }).first();
    await row.waitFor({ timeout: 30000 });
    await row.evaluate((e, key) => e.setAttribute('data-demo', `row-${key}`), key);
    rows[key] = `[data-demo="row-${key}"]`;
    await rec.tap(row.locator('input[type=checkbox], [role=checkbox]').first(), { key: `tick_${key}`, label: `the run ${key} the fix` });
    await page.waitForTimeout(1200);
  }
  await page.mouse.move(24, 600);
  await page.waitForTimeout(1000);
  await stillPrivate(page, 'omni');
  const two = await unionRect(page, 'two-rows', [rows.before, rows.after], { bottom: BOTTOM });
  if (!two) throw new Error('the two rows are not on the screen');
  await cam.region('two_rows', two.x, two.y, two.w, two.h, { pad: 16, kmax: 1.6 }, 'the runs before and after the fix');
  await rec.text('two_rows');
  await cam.hold(5000);
  await cam.reset('wide');

  await rec.tap(page.getByRole('button', { name: 'Compare', exact: true }).first(), { key: 'open_compare' });
  await page.locator('[data-testid=trace-compare-host-view]').first().waitFor({ timeout: 30000 });
  await page.getByText('Tool calls', { exact: true }).first().waitFor({ timeout: 30000 });
  await page.getByText(after.trace_id, { exact: true }).first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(3000);
  const center = page.locator('[data-testid=command-center-orb-minimize]:visible, [data-testid=command-center-minimize]:visible');
  if (await center.count()) { await rec.tap(center.first(), { key: 'hide_command_center' }); await page.waitForTimeout(1000); }
  await page.mouse.move(24, 600);
  await page.waitForTimeout(1500);
  await stillPrivate(page, 'omni');

  await cam.reset('compare', 'the two runs side by side');
  await rec.text('compare');
  await cam.hold(6000);

  // the numbers: from the two traces' headers (duration and its change) down to the tool calls row
  const parts = [];
  for (const [key, text] of [['trace-a', 'Trace A'], ['trace-b', 'Trace B'], ['spans', 'Total / failed spans'], ['tool-calls', 'Tool calls']]) {
    const sel = await mark(page, key, text);
    if (!sel) throw new Error(`the Compare view shows no '${text}'`);
    parts.push(sel);
  }
  const host = await unionRect(page, 'compare-host', ['[data-testid=trace-compare-host-view]']);
  const numbers = await unionRect(page, 'numbers', parts);
  await cam.region('compare_numbers', numbers.x, numbers.y, host.x + host.w - 24 - numbers.x, numbers.h, { pad: 14, kmax: 1.6 },
    'duration, tokens, model and tool calls');
  await rec.text('compare_numbers');
  await cam.hold(9000);
  await cam.reset('wide');

  // the timelines: the view's own scroll box moved (at once) until the code agent's row of Trace A is near the top of
  // the list under the sticky headers; then both timelines, A's read_file calls one after another and B's search
  for (let step = 0; step < 4; step++) {
    const off = await page.evaluate(() => {
      const host = document.querySelector('[data-testid=trace-compare-host-view]');
      const name = [...host.querySelectorAll('*')].find(e => e.textContent.trim().replace(/\s+/g, ' ') === 'invoke_agent code_agent'
        && ![...e.children].some(c => c.textContent.trim().replace(/\s+/g, ' ') === 'invoke_agent code_agent'));
      if (!name) return null;
      let box = name.parentElement;
      while (box && !(box.scrollHeight > box.clientHeight + 10 && /(auto|scroll)/.test(getComputedStyle(box).overflowY))) box = box.parentElement;
      if (!box) return null;
      const want = box.getBoundingClientRect().top + 220;
      const off = Math.round(name.getBoundingClientRect().top - want);
      if (Math.abs(off) > 1) box.scrollTop += off;
      return off;
    });
    if (off === null) throw new Error("the code agent's row is not in the Compare view");
    await page.waitForTimeout(500);
    if (Math.abs(off) <= 2) break;
  }
  await page.mouse.move(24, 600);
  await page.waitForTimeout(1500);
  await stillPrivate(page, 'omni');
  // from the first of those rows (less a little) down to the command center's edge, between the view's sides (the
  // labels' column left out): client pixels turned into the camera's page coordinates
  const lanes = await page.evaluate(bottom => {
    const host = document.querySelector('[data-testid=trace-compare-host-view]').getBoundingClientRect();
    const names = [...document.querySelectorAll('[data-testid=trace-compare-host-view] *')]
      .filter(e => /^(POST \/invocations|invoke_agent code_agent)$/.test(e.textContent.trim().replace(/\s+/g, ' ')) && e.children.length === 0);
    const tops = names.map(e => e.getBoundingClientRect()).filter(r => r.height > 0 && r.top > 200 && r.bottom < bottom);
    if (!tops.length) return null;
    const top = Math.max(Math.min(...tops.map(r => r.top)) - 60, 215);
    return window.__cam.fromClient({ left: host.left + 200, top, right: host.right - 20, bottom: Math.min(bottom, window.innerHeight - 8) });
  }, BOTTOM);
  if (!lanes) throw new Error("the code agent's rows are not on the screen");
  await cam.region('compare_timelines', lanes.x, lanes.y, lanes.w, lanes.h, { pad: 8, kmax: 1.4 },
    'the two timelines: read_file again and again, one search');
  await rec.text('compare_timelines');
  await cam.hold(9000);
}
