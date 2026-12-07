// Take 72-claude-alert: Claude Code goes on with 50-claude's conversation (claude -c; the rehearsal sent the three
// prompts in one conversation) and creates the Omni alert of prompts/3-create-alert.md, as the working copy holds it.
// Then Claude Code is left and the alert's status asked at the shell with the repo's script. When Claude Code made the
// alert with the plugin's tool (so scripts/alert.py does not know it), the take ends on Claude Code's answer instead.
//   demo_video/scenes/record.sh 72-claude-alert 600
// Notes (caption anchors): alert_asked, alert_done (seconds, how: script or plugin, continued: whether claude -c went
// on with the conversation), status_typed, status_shown (the status), and permission_yes for each shell command
// answered "Yes" (lib/claude.mjs). Shots (each with its rec.text): wide, alert_answer (Claude Code's answer: the
// alert's name and threshold), status_row (the status line).
import { term } from '../lib/plugin.mjs';
import { startClaude, quitClaude, request, rows, bufferRows, lastRowWith } from '../lib/claude.mjs';
import { openShell, command, idle } from '../lib/shell.mjs';
import { needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';
import { texts } from '../lib/texts.mjs';
import { prompt } from '../50-claude/storyboard.mjs';

export const surfaces = ['shell'];

const ALERT_SECONDS = 300;
const STATUS = 'uv run python scripts/alert.py status';
const FONT = 22;               // as 50-claude: Claude Code's answers and tables get the screen's width

export default async function storyboard({ page, rec, option }) {
  const t = texts(option);
  await needState({ deployed: true, code_state: 'modified', alert: false });
  await openShell(page, rec, t, { fontSize: FONT, cols: 0 });
  const cam = kit({ page, rec, option });
  await cam.reset('wide', 'the operator terminal');
  await cam.hold(2000);
  await startClaude(page, '-c');
  // claude -c shows the conversation it goes on with: 50-claude's second request is on the screen or above it
  const fix = prompt('2-fix-and-redeploy.md').split('\n')[0].slice(0, 20);
  const continued = lastRowWith((await bufferRows(page)).all, fix) >= 0;
  rec.note('claude_ready', { continued });
  await cam.hold(1500);

  const text = prompt('3-create-alert.md');
  rec.note('alert_asked');
  const { prompts, seconds } = await request(page, rec, cam, text, { limitMs: ALERT_SECONDS * 1000 });
  // how the alert was made: the transcript's commands (the last request's) and the screen
  const { all } = await bufferRows(page);
  const from = lastRowWith(all, `❯ ${text.split('\n')[0].slice(0, 20)}`);
  const answer = all.slice(Math.max(0, from)).join('\n');
  const byScript = /scripts\/alert\.py create/.test(answer);
  rec.note('alert_done', { seconds: Math.round(seconds), how: byScript ? 'script' : 'plugin', continued, permissions: prompts.length });
  // Claude Code's last answer: from its last text row (● not followed by a tool's name) to the row above the box
  const r = await rows(page);
  let box = r.length - 1;
  while (box > 0 && !r[box].startsWith('❯')) box--;
  let end = box - 1;
  while (end > 0 && (!r[end].trim() || /^[\s─]*$/.test(r[end]) || /^✻ /.test(r[end].trim()))) end--;
  let first = end;
  while (first > 0 && !(/^● /.test(r[first]) && !/^● [A-Za-z_-]+\(/.test(r[first]))) first--;
  await cam.lines('alert_answer', first, end, { pad: 20, kmax: 1.6 }, "Claude Code's answer: the alert");
  await rec.text('alert_answer');
  await cam.hold(9000);
  await cam.reset('wide');
  if (!byScript) return;   // made with the plugin's tool: scripts/alert.py would not know it

  await quitClaude(page);
  if (!(await idle(page, t.prompt, 15000))) throw new Error('the shell did not come back after Claude Code');
  await term.run(page, 'clear');
  await idle(page, t.prompt, 5000);
  await cam.reset('wide');
  await cam.hold(1000);
  await command(page, STATUS);
  rec.note('status_typed');
  if (!(await idle(page, t.prompt, 60000))) throw new Error('the status did not come within 60 s');
  const shown = (await term.screenText(page)).split('\n');
  const k = shown.findIndex(l => /^alert \S+: /.test(l.trim()));
  if (k < 0 || /Traceback|Error|denied/i.test(shown.join('\n'))) throw new Error('the status printed no alert line, or an error');
  rec.note('status_shown', { status: shown[k].trim().split(': ').pop() });
  await cam.lines('status_row', Math.max(0, k - 1), k, { kmax: 1.7 }, 'the alert and its status');
  await rec.text('status_row');
  await cam.hold(8000);
}
