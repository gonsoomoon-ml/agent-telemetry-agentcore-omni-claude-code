// Adapted from agent-hosting-hub (demo_video/scenes/lib/claude.mjs).
// Claude Code in the operator's terminal, driven like a person at the keyboard. The operator's Claude Code runs in the
// permission mode dontAsk (demo_video/tools/operator_pc/settings.json): a call not on the allow list is refused without
// a question and Claude Code goes on another way, as -p did in the rehearsal. So a take answers no question: a dialog
// on the screen (whatever its text, which another agent chooses) is framed for the camera, answered with Escape (No),
// Claude Code is left with /exit, and the take stops with the dialog's text. Text is pasted, and Enter pressed (to send
// what was pasted, or to start claude at the shell), only when the look just before found no option row of a dialog
// anywhere on the screen.
import { term } from './plugin.mjs';

const BUSY = 'esc to interrupt';
// a shell Claude Code moved to the background (its tool's timeout) is still running: when it ends, Claude Code goes on
// by itself, so its footer ("· 1 shell ·", "1 shell still running") counts as busy too
const SHELL_RUNNING = /\b\d+ shells? still running\b|· \d+ shells? ·/;
const ASKS = 'Do you want to';
// The option rows of a dialog: a marked numbered row, whatever its text ("❯ 1. Yes", and the options of a question
// Claude Code draws itself, whose texts the other agent writes), and an unmarked numbered row that reads Yes or No
// ("  2. No", "  2. Yes, and don't ask again …"). A plain numbered list in an answer (no marker, other text) is not one.
const MARKED = /^\s*❯\s*\d+\.\s/;
const YES_NO = /^\s*\d+\.\s+(Yes|No)\b/;
const NUMBERED = /^\s*(❯\s*)?\d+\.\s/;
const TITLES = { 'Bash command': 'shell', 'Create file': 'file', 'Edit file': 'file', 'Write file': 'file' };

export async function rows(page) { return (await term.screenText(page)).split('\n').map(r => r.replace(/\s+$/, '')); }

/** Whether a row is an option row of a dialog (the one test for it, used by question() and before every paste and
 * Enter). */
export const isOption = l => MARKED.test(l) || YES_NO.test(l);

/** Whether any row of the screen is an option row of a dialog. */
export const optionOnScreen = r => r.some(isOption);

/** The dialog on the screen, or null: found from its option rows (the last option row on the screen, then up to the
 * dialog's first option), then a few rows upward for the asking row ("Do you want to", which may wrap over two rows);
 * a dialog without one (a question Claude Code draws itself) is still a dialog, its text the row above the options.
 * For the camera and the notes: the rows to frame [top, end] and the kind (shell, file, or unknown, from the title
 * above). */
export function question(r) {
  let n = -1;
  for (let k = r.length - 1; k >= 0; k--) if (isOption(r[k])) { n = k; break; }
  if (n < 0) return null;
  while (n > 0 && !/^\s*(❯\s*)?1\.\s/.test(r[n]) && (NUMBERED.test(r[n - 1]) || /^ {4,}\S/.test(r[n - 1]))) n--;
  let end = n;
  while (end + 1 < r.length && (NUMBERED.test(r[end + 1]) || /^ {4,}\S/.test(r[end + 1]))) end++;
  let row = -1, seen = 0;
  for (let j = n - 1; j >= 0 && seen < 4; j--) {
    if (!r[j].trim()) continue;
    seen++;
    if (r[j].includes(ASKS)) { row = j; break; }
  }
  if (row < 0) { row = n - 1; while (row > 0 && !r[row].trim()) row--; }
  row = Math.max(row, 0);
  let top = Math.max(0, row - 10), kind = 'unknown';
  for (let j = row - 1; j >= 0; j--) {
    const title = TITLES[r[j].trim()];
    if (title) { kind = title; top = j > 0 && /^─{8,}$/.test(r[j - 1]) ? j - 1 : j; break; }
  }
  const text = r.slice(row, n).map(l => l.trim()).filter(Boolean).join(' ');
  return { row, top, end, kind, text };
}

/** Look at the screen before text is pasted or Enter pressed: when an option row of a dialog is on it, press Escape
 * and look again, and stop the take with one line when it is still there. */
async function clear(page, look) {
  if (!optionOnScreen(await look())) return;
  await page.keyboard.press('Escape');
  await page.waitForTimeout(1500);
  const again = await look();
  if (optionOnScreen(again)) {
    throw new Error(`an option row stays on the screen, so nothing is pasted or sent: ${again.find(isOption).trim()}`);
  }
}

/** Press Enter (to send what was pasted, or to start claude at the shell) after a look that finds no dialog. */
async function send(page, look) {
  await clear(page, look);
  await page.keyboard.press('Enter');
}

/** Start Claude Code from the shell (`claude`, or `claude -c` to go on with the last conversation in this folder) and
 * wait for its input prompt. */
export async function startClaude(page, args = '') {
  await term.type(page, args ? `claude ${args}` : 'claude', 60);
  await page.waitForTimeout(400);
  await send(page, () => rows(page));
  if (!(await term.waitPrompt(page, 30000))) throw new Error('Claude Code did not show its prompt within 30 s');
  await page.waitForTimeout(1500);
}

/** Leave Claude Code with /exit (pasted, then Enter after a look that finds no dialog) and wait for the shell. */
export async function quitClaude(page) {
  await clear(page, () => rows(page));
  await term.paste(page, '/exit');
  await page.waitForTimeout(800);
  await send(page, () => rows(page));
  await page.waitForTimeout(3000);
}

/** Leave Claude Code after a take stopped in the middle: Escape (No to a question, or an interrupt of its work; once
 * more only while a dialog stays, since a second Escape at the idle prompt opens its rewind menu), then /exit, so that
 * the next take finds the shell. */
export async function leaveClaude(page) {
  await page.keyboard.press('Escape');
  await page.waitForTimeout(1500);
  if (optionOnScreen(await rows(page))) { await page.keyboard.press('Escape'); await page.waitForTimeout(1500); }
  if (optionOnScreen(await rows(page))) return;
  await quitClaude(page);
}

/** Send one request (pasted: Korean survives) and follow Claude Code until it is done. Every screen not seen before
 * is kept for the take's text check (cam.keep), and given to `watch(rows)` (the storyboard's notes and shots while
 * Claude Code works). A dialog on the screen is framed and held for the camera, noted (`question` { text }), answered
 * with Escape, Claude Code is left with /exit, and the take stops with the dialog's text: in dontAsk no question is
 * expected, and none is answered. Returns { seconds }. */
export async function request(page, rec, cam, text, { limitMs = 600000, idleMs = 5000, watch } = {}) {
  const seen = new Set();
  const look = async () => {
    const r = await rows(page);
    const screen = r.join('\n');
    if (!seen.has(screen)) { seen.add(screen); cam.keep(screen); if (watch) await watch(r); }
    return r;
  };
  await clear(page, look);
  await term.paste(page, text);
  await page.waitForTimeout(1200);
  await send(page, look);
  const t0 = Date.now();
  let busy = false, lastBusy = 0;
  while (Date.now() - t0 < limitMs) {
    const r = await look();
    const q = question(r);
    if (q) {
      const shown = r.slice(q.top, q.end + 1).map(l => l.trim()).filter(Boolean).join(' ').slice(0, 400);
      rec.note('question', { text: shown });
      await cam.lines('question', q.top, q.end, { pad: 24, kmax: 1.5 }, 'a question of Claude Code');
      await cam.hold(2500);
      await leaveClaude(page);
      throw new Error(`Claude Code asked a question (${q.kind}), which a take does not answer: ${shown}`);
    }
    const screen = r.join('\n');
    if (screen.includes(BUSY) || SHELL_RUNNING.test(screen)) { busy = true; lastBusy = Date.now(); }
    else if (busy && Date.now() - lastBusy >= idleMs) return { seconds: (Date.now() - t0) / 1000 };
    await page.waitForTimeout(400);
  }
  await leaveClaude(page);
  throw new Error(`Claude Code did not finish within ${limitMs / 1000} s`);
}

/** Claude Code's last answer on the screen's rows r: [first, end], from its last text row ("● " not followed by a
 * tool's name and "(") to the last row above the end line ("✻ … for Ns") and the input box; null when there is none. */
export function lastAnswer(r) {
  let box = r.length - 1;
  while (box > 0 && !r[box].startsWith('❯')) box--;
  let end = box - 1;
  while (end > 0 && (!r[end].trim() || /^[\s─]*$/.test(r[end]) || /^✻ /.test(r[end].trim()))) end--;
  let first = end;
  while (first >= 0 && !(/^● /.test(r[first]) && !/^● [A-Za-z_-]+\(/.test(r[first]))) first--;
  return first < 0 ? null : [first, end];
}

/** Every row of the terminal's buffer (the screen and what scrolled above it), and the buffer row at the top of the
 * screen. */
export const bufferRows = page => page.evaluate(() => {
  const b = window.term.buffer.active, all = [];
  for (let i = 0; i < b.length; i++) all.push(b.getLine(i)?.translateToString(true) ?? '');
  return { all, top: b.viewportY, height: window.term.rows };
});

/** Scroll the screen so that buffer row `line` is its top row (the last screenful at most). */
export const scrollTo = (page, line) => page.evaluate(l => window.term.scrollToLine(l), line);

/** Back to the bottom of the buffer (where Claude Code draws). */
export const scrollDown = page => page.evaluate(() => window.term.scrollToBottom());

const TABLE_ROW = /^\s*[┌│├└|]/;

/** The last table of the rows from `from` on (a markdown table as Claude Code draws it: box rows ┌ │ ├ └, or | rows),
 * as [first, last] buffer rows; null when there is none. */
export function lastTable(all, from = 0) {
  let last = -1;
  for (let k = all.length - 1; k >= from; k--) if (TABLE_ROW.test(all[k])) { last = k; break; }
  if (last < 0) return null;
  let first = last;
  while (first - 1 >= from && TABLE_ROW.test(all[first - 1])) first--;
  return last - first >= 2 ? [first, last] : null;
}

/** The last buffer row (from the end) that holds `needle`, or -1. */
export function lastRowWith(all, needle) {
  for (let k = all.length - 1; k >= 0; k--) if (all[k].includes(needle)) return k;
  return -1;
}
