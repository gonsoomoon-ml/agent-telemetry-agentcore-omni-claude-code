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
  await rec.pointerTo([40, 960]);      // below the rows: the table's empty part, once the camera frames them
  await page.waitForTimeout(1000);
  await stillPrivate(page, 'omni');
  // the two rows with the table's header, across the table's visible box (the table scrolls sideways inside it): the
  // frame's left edge then falls in the gap before the table, not in the filter panel's text
  const two = await page.evaluate(([before, after]) => {
    const rows = [document.querySelector(before), document.querySelector(after)];
    const table = rows[0].closest('table'), head = table.querySelector('thead') || table;
    let clip = table.parentElement;
    while (clip && clip !== document.body && getComputedStyle(clip).overflowX === 'visible') clip = clip.parentElement;
    const c = clip.getBoundingClientRect(), rs = [head, ...rows].map(e => e.getBoundingClientRect());
    // the rightmost text shown in them (a cell's box can reach past what it shows)
    const texts = [head, ...rows].flatMap(e => [...e.querySelectorAll('*')])
      .filter(e => [...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim()))
      .map(e => e.getBoundingClientRect()).filter(r => r.width > 0 && r.left < Math.min(c.right, innerWidth));
    const right = Math.min(Math.max(...texts.map(r => r.right)) + 16, innerWidth - 4);
    return window.__cam.fromClient({ left: Math.max(c.left, 0), right,
      top: Math.min(...rs.map(r => r.top)), bottom: Math.max(...rs.map(r => r.bottom)) });
  }, [rows.before, rows.after]);
  await cam.region('two_rows', two.x, two.y, two.w, two.h, { pad: 8, kmax: 1.6 }, 'the runs before and after the fix');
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
  await rec.pointerTo([24, 600]);      // the left margin, beside the labels' column
  await page.waitForTimeout(1500);
  await stillPrivate(page, 'omni');

  await cam.reset('compare', 'the two runs side by side');
  await rec.text('compare');
  await cam.hold(6000);

  // the numbers: from the two traces' headers (duration and its change) down to the tool calls row,
  const parts = [];
  for (const [key, text] of [['trace-a', 'Trace A'], ['trace-b', 'Trace B'], ['spans', 'Total / failed spans'], ['tool-calls', 'Tool calls']]) {
    const sel = await mark(page, key, text);
    if (!sel) throw new Error(`the Compare view shows no '${text}'`);
    parts.push(sel);
  }
  const host = await unionRect(page, 'compare-host', ['[data-testid=trace-compare-host-view]']);
  const numbers = await unionRect(page, 'numbers', parts);
  // across the whole view, so that the frame's sides fall outside it and cut no title or menu
  await cam.region('compare_numbers', host.x, numbers.y, host.w, numbers.h, { pad: 10, kmax: 1.6 },
    'duration, tokens, model and tool calls');
  await rec.text('compare_numbers');
  await cam.hold(9000);
  await cam.reset('wide');

  // the timelines: the two lanes' rows line up (A's first execute_tool read_file sits level with B's execute_tool
  // search_code), and the view scrolls as one box (a lane scrolls by itself only past its own height): every scroll box
  // around A's first read_file row is moved (at once) until that row sits TOP px below the view's top; then the shot
  // from the code agent's rows down, with A's read_file calls one after another and B's one search
  const TOP = 240;
  for (let step = 0; step < 4; step++) {
    const off = await page.evaluate(top => {
      const norm = e => e.textContent.trim().replace(/\s+/g, ' ');
      const host = document.querySelector('[data-testid=trace-compare-host-view]');
      const mid = (host.getBoundingClientRect().left + host.getBoundingClientRect().right) / 2;
      const row = [...host.querySelectorAll('*')].find(e => /^execute_tool ?read_file$/.test(norm(e))
        && ![...e.children].some(c => /^execute_tool ?read_file$/.test(norm(c))) && e.getBoundingClientRect().left < mid);
      if (!row) return null;
      const scrolls = e => e.scrollHeight > e.clientHeight + 10 && /(auto|scroll)/.test(getComputedStyle(e).overflowY);
      let moved = 0; const log = [];
      // the lane's own box first (only its own overflow), then the view
      for (let box = row.parentElement; box && box !== host.parentElement; box = box.parentElement) {
        if (!scrolls(box)) continue;
        // the view's scroll box spans both lanes (it is the host or a child of it); a lane's own spans one
        const b = box.getBoundingClientRect(), r = row.getBoundingClientRect(), view = b.width > 0.6 * host.getBoundingClientRect().width;
        if (!view && r.top >= b.top && r.bottom <= b.bottom) continue;   // inside the lane's visible part
        const off = Math.round(r.top - (view ? b.top + top : b.top + 8));
        // at once: the view scrolls smoothly by itself, and a scroll still under way would be measured twice
        if (Math.abs(off) > 1) {
          const was = box.scrollTop; box.scrollTo({ top: was + off, behavior: 'instant' }); moved += Math.abs(box.scrollTop - was);
          log.push([view ? 'view' : 'lane', Math.round(b.top), Math.round(b.bottom), Math.round(r.top), off, Math.round(box.scrollTop - was)]);
        }
      }
      return { moved, log };
    }, TOP);
    if (off === null) throw new Error("Trace A shows no execute_tool read_file row");
    rec.note('timelines_scroll', { step, moves: off.log });
    await page.waitForTimeout(500);
    if (off.moved <= 2) break;
  }
  await page.waitForTimeout(1000);
  await stillPrivate(page, 'omni');
  // from the code agent's row (less a little) down to the command center's edge, between the lanes' outer sides (the
  // labels' column left out), in client pixels; every target row must lie whole inside it and inside the visible part
  // of each box around it: at least three of A's read_file rows and B's search_code row
  const lanes = await page.evaluate(bottom => {
    const norm = e => e.textContent.trim().replace(/\s+/g, ' ');
    const host = document.querySelector('[data-testid=trace-compare-host-view]');
    const h = host.getBoundingClientRect(), mid = (h.left + h.right) / 2;
    const leaves = re => [...host.querySelectorAll('*')].filter(e => re.test(norm(e)) && ![...e.children].some(c => re.test(norm(c))));
    const reads = leaves(/^execute_tool ?read_file$/).filter(e => e.getBoundingClientRect().left < mid);
    const search = leaves(/^execute_tool ?search_code$/).filter(e => e.getBoundingClientRect().left >= mid);
    const codes = leaves(/^invoke_agent ?code_agent$/).map(e => e.getBoundingClientRect());
    const code = codes.filter(r => r.top >= h.top);
    if (!reads.length || !search.length || !code.length) {
      return { error: `rows: read_file ${reads.length}, search_code ${search.length}, code agent ${code.length} (view top ${Math.round(h.top)}, `
        + `code agent rows at ${codes.map(r => Math.round(r.top)).join(' ')}, first read_file at ${Math.round(reads[0]?.getBoundingClientRect().top)})` };
    }
    // a row: the box around a name that is one row high; the rows of both lanes line up, one pitch apart
    const rowOf = e => { let a = e; while (a.parentElement && a.parentElement.getBoundingClientRect().height < 1.5 * e.getBoundingClientRect().height + 30) a = a.parentElement; return a.getBoundingClientRect(); };
    const reads0 = reads.map(e => e.getBoundingClientRect().top);
    const pitch = (reads0[1] - reads0[0]) / 4;                  // a loop cycle is four rows: cycle, chat, chat model, tool
    const codeRow = rowOf(leaves(/^invoke_agent ?code_agent$/).find(e => e.getBoundingClientRect().left < mid));
    let top = codeRow.top - pitch;                              // from the code agent's POST /invocations row
    // under a sticky header? then start a row lower, until the point at the row's top shows the row itself
    for (let k = 0; k < 4; k++) {
      const under = document.elementFromPoint(codeRow.left + 30, top + 3);
      if (under && !under.closest('[data-testid=trace-compare-host-view] [style*=sticky], header') && under.getBoundingClientRect().top >= top - pitch) break;
      top += pitch;
    }
    // the frame itself (16:9, the camera adds nothing around it): a whole number of rows high, as wide as that makes
    // it, centred on the two lanes; so no row is cut at its top or bottom edge
    // (down to the view's bottom: the command center is hidden by now), from lane A's left edge
    let laneA = reads[0];
    while (laneA.parentElement && laneA.parentElement.getBoundingClientRect().right < mid + 160) laneA = laneA.parentElement;
    const limit = Math.min(h.bottom - 4, innerHeight - 4), left = laneA.getBoundingClientRect().left - 4;
    const high = Math.floor((limit - top) / pitch) * pitch, wide = high * 16 / 9;
    const box = { left, right: left + wide, top: top - 1, bottom: top - 1 + high };
    // no text may cross the frame's sides
    // (the text's own box, from a Range: an element's box can be wider or taller than its text)
    const textBox = n => { const g = document.createRange(); g.selectNodeContents(n); return g.getBoundingClientRect(); };
    const walk = document.createTreeWalker(host, NodeFilter.SHOW_TEXT), nodes = [];
    for (let n = walk.nextNode(); n; n = walk.nextNode()) if (n.textContent.trim()) nodes.push(n);
    const crossing = nodes.map(n => [textBox(n), n.textContent.trim().slice(0, 24)]).filter(([r]) => r.width > 0 && r.bottom > box.top && r.top < box.bottom
        && ((r.left < box.left && r.right > box.left) || (r.left < box.right && r.right > box.right)));
    if (crossing.length) {
      return { error: `texts cross the frame's sides (frame ${Math.round(box.left)}-${Math.round(box.right)}): `
        + crossing.map(([r, t]) => `'${t}' ${Math.round(r.left)}-${Math.round(r.right)} at ${Math.round(r.top)}`).join(', ') };
    }
    const shown = e => {
      const r = e.getBoundingClientRect();
      if (r.height <= 0 || r.top < box.top || r.bottom > box.bottom || r.left < box.left || r.right > box.right) return false;
      for (let a = e.parentElement; a && a !== document.body; a = a.parentElement) {
        if (getComputedStyle(a).overflowY === 'visible' && getComputedStyle(a).overflowX === 'visible') continue;
        const c = a.getBoundingClientRect();
        if (r.top < c.top || r.bottom > c.bottom || r.left < c.left || r.right > c.right) return false;
      }
      return true;
    };
    const readShown = reads.filter(shown).length, searchShown = search.filter(shown).length;
    return { readShown, searchShown, rect: window.__cam.fromClient(box) };
  }, BOTTOM);
  if (lanes.error) throw new Error(`the Compare view's timelines: ${lanes.error}`);
  if (lanes.readShown < 3 || lanes.searchShown < 1) {
    throw new Error(`the timelines frame ${lanes.readShown} read_file rows of Trace A and ${lanes.searchShown} search_code row of Trace B`);
  }
  rec.note('timelines', { read_file_rows: lanes.readShown, search_code_rows: lanes.searchShown });
  const r = lanes.rect;
  await cam.region('compare_timelines', r.x, r.y, r.w, r.h, { pad: 0, kmax: 1.4 },
    'the two timelines: read_file again and again, one search');
  // the pointer rests in the gap between the two lanes, low in the frame, on neither lane's rows (measured once the
  // camera has stopped: the frame shows client pixels)
  await page.waitForTimeout(1600);
  const rest = await page.evaluate(() => {
    const norm = e => e.textContent.trim().replace(/\s+/g, ' ');
    const host = document.querySelector('[data-testid=trace-compare-host-view]'), h = host.getBoundingClientRect();
    const mid = (h.left + h.right) / 2;
    const leaf = re => [...host.querySelectorAll('*')].find(e => re.test(norm(e)) && ![...e.children].some(c => re.test(norm(c))));
    // a lane: the largest box around its row that stays on its own side of the view's middle (with a little slack)
    const lane = (e, side) => {
      let a = e;
      while (a.parentElement && a.parentElement !== host) {
        const r = a.parentElement.getBoundingClientRect();
        if (side < 0 ? r.right > mid + 160 : r.left < mid - 160) break;
        a = a.parentElement;
      }
      return a.getBoundingClientRect();
    };
    const a = lane(leaf(/^execute_tool ?read_file$/), -1), b = lane(leaf(/^execute_tool ?search_code$/), 1);
    return [Math.round((a.right + b.left) / 2) - 4, Math.round(Math.min(innerHeight, h.bottom) - 70)];
  });
  rec.note('pointer_rest', { x: rest[0], y: rest[1] });
  await rec.pointerTo(rest);
  await rec.text('compare_timelines');
  await cam.hold(9000);
}
