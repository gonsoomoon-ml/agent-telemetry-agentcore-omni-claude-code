// Adapted from agent-hosting-hub (demo_video/scenes/lib/claude.mjs).
// Claude Code in the operator's terminal, driven like a person at the keyboard. What it prints is untrusted: the text
// of a permission question is chosen by another agent, so the storyboard does not judge it by its text. It answers
// "Yes" (this time only) to two kinds of question: Claude Code asks to run a shell command, the transcript holds that
// exact command, and mayApprove allows it (reading commands, the tests and the repo's deploy, invoke and alert
// scripts); or it asks to write a file, the transcript names it, and mayWrite allows it (under the working copy's
// agents/ or tests/, as settings.json's Edit rules). Any other question is framed for the camera, answered with Escape (No), Claude Code is left, and the take
// stops. Text is pasted, and Enter pressed (to send what was pasted, or to start claude at the shell), only when the
// look just before found no option row of a dialog anywhere on the screen; the one other Enter is the "Yes" above, on
// a dialog whose marked row is "1. Yes".
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { term } from './plugin.mjs';

// the operator's home (demo_video/tools/operator_pc/run.sh makes it): the working copy, and the transcripts of its
// Claude Code
const HOME = path.join(process.env.DEMO_VIDEO_OUT || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'out'),
  'operator-pc', 'home');
const COPY = path.join(HOME, 'agent-telemetry-agentcore-omni-claude-code');
const PROJECTS = path.join(HOME, '.claude', 'projects');

const BUSY = 'esc to interrupt';
const ASKS = 'Do you want to';
// The option rows of a dialog: a marked numbered row, whatever its text ("❯ 1. Yes", and the options of a question
// Claude Code draws itself, whose texts the other agent writes), and an unmarked numbered row that reads Yes or No
// ("  2. No", "  2. Yes, and don't ask again …"). A plain numbered list in an answer (no marker, other text) is not one.
const MARKED = /^\s*❯\s*\d+\.\s/;
const YES_NO = /^\s*\d+\.\s+(Yes|No)\b/;
const NUMBERED = /^\s*(❯\s*)?\d+\.\s/;
const TITLES = { 'Bash command': 'shell', 'Create file': 'file', 'Edit file': 'file', 'Write file': 'file' };

// The shell commands a take may answer "Yes" (this time only) when Claude Code asks: every part of the command, split
// at ; && || | & and line ends (outside quotes), is a plain assignment (ASSIGNS) or starts with one of these (a whole word: "catx" is not cat); and the command holds
// nothing that writes, removes, runs as root, substitutes a command, calls the AWS CLI or destroys the demo.
const MAY_RUN = [
  'cd', 'ls', 'cat', 'head', 'tail', 'grep', 'wc', 'diff', 'sed -n', 'git ls-files', 'git diff', 'git status', 'git log',
  'echo', 'find',                  // added after dry runs of prompt 1: a separator line, a search for the plugin's files
  'uv run pytest', 'REQUIRE_FIX=1 uv run pytest',
  'uv run python scripts/deploy.py', 'uv run python scripts/invoke.py', 'uv run python scripts/alert.py',
];
const NEVER = [/>/, /<\(/, /\$\(/, /`/, /\bsudo\b/, /\brm\b/, /aws /, /scripts\/destroy\.py/,
  /(^|\s)<(\s|$)/,                 // input from a file: not one of the shapes asked for
  /\bsed\b.*\s(-i|--in-place)/,    // sed -n with -i writes the file
  /--output\b/,                    // git diff --output writes a file
  /\bfind\b.*\s-(exec|execdir|ok|okdir|delete|fprint|fprint0|fprintf|fls)\b/];   // find that runs or writes

/** The parts of a shell command, split at ; & | and line ends outside quotes ('a|b' is one word of grep); null when a
 * quote is left open. */
function parts(command) {
  const out = [];
  let part = '', quote = null;
  for (const c of command) {
    if (quote) { if (c === quote) quote = null; part += c; continue; }
    if (c === "'" || c === '"') { quote = c; part += c; continue; }
    if (';&|\n'.includes(c)) { out.push(part); part = ''; continue; }
    part += c;
  }
  if (quote) return null;
  out.push(part);
  return out.map(p => p.trim()).filter(Boolean);
}

// A part that only names a value for the parts after it (F=<a path>; grep ... $F): a plain value (no $, no space), and
// no name the shell or a tool reads (PATH, HOME, IFS, LD_*, PYTHON*, UV_* and the like).
const ASSIGNS = /^[A-Za-z_][A-Za-z0-9_]*=[\w./:@%+,=~-]*$/;
const SPECIAL = /^(PATH|HOME|IFS|ENV|BASH_ENV|CDPATH|SHELL|PS\d|PROMPT_COMMAND|LD_\w+|DYLD_\w+|PYTHON\w*|UV_\w+|VIRTUAL_ENV|AWS_\w+|GIT_\w+)=/;

/** Whether a shell command that Claude Code asks to run may be answered "Yes" (this time only) by a take. */
export function mayApprove(command) {
  if (typeof command !== 'string' || !command.trim()) return false;
  // stderr dropped or merged into the output writes no file: these two exact redirects are taken out first
  const bare = command.replace(/(^|\s)2>(\/dev\/null|&1)(?=\s|$|[;&|])/g, '$1');
  if (NEVER.some(re => re.test(bare))) return false;
  const all = parts(bare);
  return !!all && all.length > 0 && all.every(part => (ASSIGNS.test(part) && !SPECIAL.test(part))
    || MAY_RUN.some(start => part === start || part.startsWith(`${start} `)));
}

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

/** The tool calls Claude Code has asked for and that have no result yet, from the newest transcript of the operator's
 * Claude Code (<out>/operator-pc/home/.claude/projects/<folder>/<session>.jsonl): [{ name, input }], exact (the screen
 * shows a command wrapped and a file by its name only). */
export function pendingTools(projects = PROJECTS) {
  let newest = null;
  for (const dir of fs.existsSync(projects) ? fs.readdirSync(projects) : []) {
    const folder = path.join(projects, dir);
    if (!fs.statSync(folder).isDirectory()) continue;
    for (const f of fs.readdirSync(folder).filter(f => f.endsWith('.jsonl'))) {
      const file = path.join(folder, f), t = fs.statSync(file).mtimeMs;
      if (!newest || t > newest.t) newest = { file, t };
    }
  }
  if (!newest) return [];
  const asked = new Map(), answered = new Set();
  for (const line of fs.readFileSync(newest.file, 'utf8').split('\n')) {
    let entry;
    try { entry = JSON.parse(line); } catch { continue; }
    const content = entry?.message?.content;
    if (!Array.isArray(content)) continue;
    for (const c of content) {
      if (c.type === 'tool_use') asked.set(c.id, { name: c.name, input: c.input || {} });
      if (c.type === 'tool_result') answered.add(c.tool_use_id);
    }
  }
  return [...asked].filter(([id]) => !answered.has(id)).map(([, use]) => use);
}

/** The shell commands of pendingTools. */
export const pendingCommands = (projects = PROJECTS) =>
  pendingTools(projects).filter(u => u.name === 'Bash' && typeof u.input.command === 'string').map(u => u.input.command);

/** Whether a file Claude Code asks to write may be answered "Yes" (this time only): an absolute path, with no "..",
 * of a file under the working copy's agents/ or tests/ (the folders settings.json's Edit rules allow; Claude Code still
 * asks before it overwrites a file it read with cat instead of its Read tool). */
export function mayWrite(file, copy = COPY) {
  if (typeof file !== 'string' || !path.isAbsolute(file) || file.split('/').includes('..') || path.normalize(file) !== file) return false;
  return ['agents', 'tests'].some(dir => file.startsWith(`${copy}/${dir}/`) && file.length > `${copy}/${dir}/`.length);
}

/** The file of a file question ("Do you want to overwrite code_tools.py?", "… make this edit to …", "… create …"):
 * the one pending Write or Edit of the transcript whose file has the name the question shows; null when none or more
 * than one fits. */
export function askedFile(questionText, pending) {
  const m = questionText.match(/Do you want to (?:overwrite|make this edit to|create) (.+?)\?/);
  if (!m) return null;
  const files = [...new Set(pending.filter(u => ['Write', 'Edit', 'MultiEdit'].includes(u.name) && typeof u.input.file_path === 'string')
    .map(u => u.input.file_path).filter(f => path.basename(f) === m[1].trim()))];
  return files.length === 1 ? files[0] : null;
}

/** The command a shell dialog shows: the rows between the two dashed rules under its title (a command over several
 * rows has a │ border on their left, which is not part of it), as one string. */
export function dialogCommand(r, q) {
  const rules = [];
  for (let j = q.top; j < q.row; j++) if (/^\s*╌{8,}\s*$/.test(r[j])) rules.push(j);
  return rules.length >= 2 ? r.slice(rules[0] + 1, rules[1]).map(l => l.replace(/^\s*│ ?/, '').trim()).join(' ') : null;
}

/** The exact command of a shell dialog: the one pending command of the transcript that is, spaces aside, what the
 * dialog shows; null when none or more than one different command fits. */
export function askedCommand(shown, pending) {
  if (!shown) return null;
  const bare = s => s.replace(/\s+/g, '');
  const fits = [...new Set(pending.filter(c => bare(c) === bare(shown)))];
  return fits.length === 1 ? fits[0] : null;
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
 * Claude Code works). A permission question is answered "Yes" (this time only, never "don't ask again" or a mode
 * switch) only when its tool is Bash and mayApprove holds for its exact command (askedCommand), or it asks to write a
 * file that mayWrite allows (askedFile): the question is framed and held for the camera, then Enter on the marked
 * "1. Yes" row (note `permission_yes` { command } or { file }). Any other question stops the take (Escape, Claude Code
 * left with /exit) with the question's text. Returns { prompts: [{ command or file, answer: 'yes' }], seconds }. */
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
  const prompts = [];
  let busy = false, lastBusy = 0;
  while (Date.now() - t0 < limitMs) {
    const r = await look();
    const q = question(r);
    if (q) {
      // a shell command (mayApprove) or a file to write (mayWrite), exact from the transcript, which is written a moment
      // after the dialog shows: looked at again for up to 10 s
      const asksFile = /Do you want to (?:overwrite|make this edit to|create) /.test(q.text);
      let command = null, file = null, pending = [];
      for (let i = 0; (q.kind === 'shell' || asksFile) && i < 20 && !command && !file; i++) {
        pending = pendingTools();
        if (q.kind === 'shell') command = askedCommand(dialogCommand(r, q), pending.filter(u => u.name === 'Bash').map(u => u.input.command));
        else file = askedFile(q.text, pending);
        if (!command && !file) await page.waitForTimeout(500);
      }
      const n = prompts.length + 1;
      await cam.lines(`ask${n}`, q.top, q.end, { pad: 24, kmax: 1.5 }, `permission question ${n}`);
      await cam.hold(2500);
      const marked = r.find(l => MARKED.test(l)) || '';
      const yes = /^\s*❯\s*1\.\s+Yes\s*$/.test(marked);
      const allowed = command ? mayApprove(command) : file ? mayWrite(file) : false;
      if (!allowed || !yes) {
        const shown = q.kind === 'shell' ? (dialogCommand(r, q) || '(no command found)') : r.slice(q.top, q.row).map(l => l.trim()).filter(Boolean).join(' ').slice(0, 300);
        await leaveClaude(page);
        const why = q.kind !== 'shell' && !asksFile ? 'neither a shell command nor a file to write'
          : !command && !file ? `no pending call of the transcript fits (${pending.length} pending)`
          : !allowed ? (command ? 'mayApprove says no' : `mayWrite says no: ${file}`) : `the marked row is not "1. Yes": ${marked.trim()}`;
        throw new Error(`Claude Code asked a question the take does not answer (${q.kind}; ${why}): ${q.text} | ${shown}`);
      }
      await page.keyboard.press('Enter');
      const what = command ? { command } : { file: path.relative(COPY, file) };
      rec.note('permission_yes', what);
      prompts.push({ ...what, answer: 'yes' });
      await page.waitForTimeout(1500);
      await cam.reset(`work${n}`);
      busy = true; lastBusy = Date.now();
      continue;
    }
    if (r.join('\n').includes(BUSY)) { busy = true; lastBusy = Date.now(); }
    else if (busy && Date.now() - lastBusy >= idleMs) return { prompts, seconds: (Date.now() - t0) / 1000 };
    await page.waitForTimeout(400);
  }
  await leaveClaude(page);
  throw new Error(`Claude Code did not finish within ${limitMs / 1000} s`);
}

/** The rows of Claude Code's last answer: from the row of the request (or a marker) to the row above its input box. */
export function answerRows(r, fromNeedle) {
  let box = r.length - 1;
  for (let k = r.length - 1; k >= 0; k--) { if (r[k].includes('❯')) { box = k; break; } }
  let end = box - 1;
  while (end > 0 && (/^\s*[─━]+\s*$/.test(r[end]) || !r[end].trim())) end--;
  let start = -1;
  for (let k = end; k >= 0; k--) { if (r[k].includes(fromNeedle)) { start = k; break; } }
  return start < 0 ? null : [start, end];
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
