// Take 50-claude: Claude Code in the operator's terminal finds the cause in CloudWatch Omni (the aws-core plugin) and
// answers with a table of spans, then replaces the code agent's tool, runs the tests and deploys the code agent again.
// The two requests are the working copy's prompts/1-find-cause.md and prompts/2-fix-and-redeploy.md, pasted as they
// are. Needs a slow run before the fix inside the last 45 minutes (prompt 1 asks for the last hour):
//   demo_video/tools/operator_pc/run.sh term
//   demo_video/scenes/record.sh 50-claude 1500
// Notes (caption anchors): claude_ready, cause_asked, cause_done, fix_asked, tests_passed, deploy_started,
// deploy_ready, fix_done.
// Shots (each with its rec.text): wide, cause_table (the answer's table of spans), cause_answer (the answer below the
// table: why it is slow), tests_line (the row that says the tests passed), ready_line (the row with READY), fix_answer
// (Claude Code's last answer).
import fs from 'node:fs';
import path from 'node:path';
import { startClaude, quitClaude, request, rows, bufferRows, scrollTo, scrollDown, lastTable, lastRowWith } from '../lib/claude.mjs';
import { openShell } from '../lib/shell.mjs';
import { OUT } from '../lib/session.mjs';
import { demoState, needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';
import { texts } from '../lib/texts.mjs';

export const surfaces = ['shell'];

const COPY = path.join(OUT, 'operator-pc', 'home', 'agent-telemetry-agentcore-omni-claude-code');
const CAUSE_SECONDS = 300;
const FONT = 22;               // 172 columns: Claude Code draws the answer's table as a table (at 100 it stacks it)
const FIX_SECONDS = 900;

/** A prompt of the working copy, as the file holds it (its last line end dropped: Enter sends it). */
export const prompt = name => fs.readFileSync(path.join(COPY, 'prompts', name), 'utf8').replace(/\s+$/, '');

/** The buffer row where the request that starts with `text` was sent (Claude Code shows it after its ❯). */
const requestRow = (all, text) => lastRowWith(all, `❯ ${text.split('\n')[0].slice(0, 30)}`);

/** Frame buffer rows [first, last]: scrolled so that they are on the screen (the first row at the top when they do
 * not fit below the screen's top), then framed by their screen rows, `cells` terminal cells wide from the left (all of
 * the row's width when not given). */
async function frameBufferRows(page, cam, key, first, last, opts, label, cells) {
  const { all, top, height } = await bufferRows(page);
  if (first < top || last >= top + height) await scrollTo(page, Math.min(first, all.length - height));
  await page.waitForTimeout(800);
  const now = (await bufferRows(page)).top;
  const a = first - now, b = Math.min(last - now, height - 1);
  if (!cells) return cam.lines(key, a, b, opts, label);
  const r = await page.evaluate(([a, b, cells]) => {
    const top = window.__cam.rect(`.xterm-rows > div:nth-child(${a + 1})`);
    const bottom = window.__cam.rect(`.xterm-rows > div:nth-child(${b + 1})`);
    return top && bottom ? { x: top.x, y: top.y, w: Math.min(top.w, cells * window.__termCols.cw), h: bottom.y + bottom.h - top.y } : null;
  }, [a, b, cells + 1]);
  if (!r) return cam.lines(key, a, b, opts, label);
  return cam.region(key, r.x, r.y, r.w, r.h, { pad: opts.pad ?? 20, kmax: opts.kmax ?? 1.6, anchorTop: true }, label);
}

/** Prompt 1, sent and followed until the answer ends; then the answer's table framed, and the rows below it. */
export async function askCause(page, rec, cam) {
  const text = prompt('1-find-cause.md');
  rec.note('cause_asked');
  const { seconds } = await request(page, rec, cam, text, { limitMs: CAUSE_SECONDS * 1000 });
  rec.note('cause_done', { seconds: Math.round(seconds) });
  const { all } = await bufferRows(page);
  const from = requestRow(all, text);
  if (from < 0) throw new Error("prompt 1's row is not in the terminal's buffer");
  const answer = all.slice(from).join('\n');
  const table = lastTable(all, from);
  if (!table) throw new Error("prompt 1's answer has no table of spans");
  if (!answer.includes('read_file')) throw new Error("prompt 1's answer does not name read_file");
  await cam.reset('wide');
  await cam.hold(1500);
  // the table's top border (┌──┬──┐: one cell a character) is as wide as the table
  await frameBufferRows(page, cam, 'cause_table', table[0], table[1], { pad: 20, kmax: 1.8 }, 'the table of spans',
    all[table[0]].replace(/\s+$/, '').length);
  await rec.text('cause_table');
  await cam.hold(9000);
  // the answer below the table (why it is slow), up to the row above the input box
  const { all: after } = await bufferRows(page);
  let end = lastRowWith(after, '❯');
  while (end > table[1] && (!after[end].trim() || /^[\s─❯]*$/.test(after[end]) || after[end].includes('❯'))) end--;
  if (end > table[1] + 1) {
    await frameBufferRows(page, cam, 'cause_answer', table[1] + 1, end, { pad: 20, kmax: 1.6 }, 'why it is slow');
    await rec.text('cause_answer');
    await cam.hold(9000);
  }
  await scrollDown(page);
  await cam.reset('wide');
  await cam.hold(1500);
  return { seconds };
}

export default async function storyboard({ page, rec, option }) {
  const t = texts(option);
  await needState({ deployed: true, code_state: 'before', alert: false, slow_before_within: 45 });
  const start = (await demoState()).code_version;
  await openShell(page, rec, t, { fontSize: FONT, cols: 0 });
  const cam = kit({ page, rec, option });
  await cam.reset('wide', 'the operator terminal in the working copy');
  await cam.hold(2000);
  await startClaude(page);
  rec.note('claude_ready');
  await cam.hold(1500);

  await askCause(page, rec, cam);

  // prompt 2: the fix, the tests and the deployment; notes and short shots as their rows show
  const seen = {};
  const watch = async r => {
    if (!seen.tests_passed) {
      const k = r.findIndex(l => /\b\d+ passed\b/.test(l) && !/\bfailed\b|\berror/.test(l));
      if (k >= 0) {
        seen.tests_passed = true;
        rec.note('tests_passed');
        await cam.lines('tests_line', Math.max(0, k - 1), k, { pad: 24, kmax: 1.6 }, 'the tests passed');
        await rec.text('tests_line');
        await cam.hold(3500);
        await cam.reset('wide');
      }
    }
    // the deployment itself (the tool's row, not deploy.py --help and not Claude Code's words about it), and the first row after it that says READY other than the script's
    // "waiting for READY" (its own "Runtime … READY (223s)", or Claude Code's words when the shell ran in the background)
    if (!seen.deploy_started && r.some(l => /Bash\(uv run python scripts\/deploy\.py/.test(l) && !/--help/.test(l))) {
      seen.deploy_started = true; rec.note('deploy_started');
    }
    if (seen.deploy_started && !seen.deploy_ready) {
      const k = r.findIndex(l => /\bREADY\b/.test(l) && !/waiting for READY/.test(l));
      if (k >= 0) {
        seen.deploy_ready = true;
        rec.note('deploy_ready');
        await cam.lines('ready_line', Math.max(0, k - 1), k, { pad: 24, kmax: 1.6 }, 'the code agent is READY');
        await rec.text('ready_line');
        await cam.hold(3500);
        await cam.reset('wide');
      }
    }
  };
  const fix = prompt('2-fix-and-redeploy.md');
  rec.note('fix_asked');
  const { seconds } = await request(page, rec, cam, fix, { limitMs: FIX_SECONDS * 1000, watch });
  rec.note('fix_done', { seconds: Math.round(seconds) });
  // Claude Code's last answer: from its last text row (● not followed by a tool's name) to the row above the box
  const r = await rows(page);
  let box = r.length - 1;
  while (box > 0 && !r[box].startsWith('❯')) box--;
  let end = box - 1;
  while (end > 0 && (!r[end].trim() || /^[\s─]*$/.test(r[end]) || /^✻ /.test(r[end].trim()))) end--;
  let first = end;
  while (first > 0 && !(/^● /.test(r[first]) && !/^● [A-Za-z_-]+\(/.test(r[first]))) first--;
  await cam.lines('fix_answer', first, end, { pad: 20, kmax: 1.6 }, "Claude Code's answer");
  await rec.text('fix_answer');
  await cam.hold(9000);
  await cam.reset('wide');
  for (const kind of ['tests_passed', 'deploy_started', 'deploy_ready']) {
    if (!seen[kind]) throw new Error(`prompt 2 ended without the note ${kind}`);
  }
  await needState({ code_state: 'modified', min_code_version: start + 1 });
  await quitClaude(page);   // the shell again, for the takes that follow (72-claude-alert goes on with claude -c)
}
