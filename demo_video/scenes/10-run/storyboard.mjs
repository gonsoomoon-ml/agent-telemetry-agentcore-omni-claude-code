// Take 10-run: the real deployment and the nine questions, typed in the operator's terminal (nothing of the demo is
// deployed before it; the Runtimes stay up after it for the takes that follow):
//   demo_video/tools/operator_pc/run.sh term
//   demo_video/scenes/record.sh 10-run 1500
// Notes (caption anchors): deploy_typed, deploy_ready, invoke_typed, invoke_done. Shots: wide, deploy_ready (the two
// READY lines and done), invoke_done (every answer line), slow_row (the last line: the slow question).
import { term } from '../lib/plugin.mjs';
import { openShell, command, idle } from '../lib/shell.mjs';
import { needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';
import { texts } from '../lib/texts.mjs';

export const surfaces = ['shell'];

const DEPLOY = 'uv run python scripts/deploy.py';
const INVOKE = 'uv run python scripts/invoke.py --all';
const DEPLOY_SECONDS = 900;
const INVOKE_SECONDS = 600;

/** The screen as one line per terminal row, and as one string with the wrapped rows joined. */
async function screen(page) {
  const rows = (await term.screenText(page)).split('\n');
  return { rows, joined: rows.join('') };
}

export default async function storyboard({ page, rec, option }) {
  const t = texts(option);
  await needState({ deployed: false });
  await openShell(page, rec, t);
  const cam = kit({ page, rec, option });
  await cam.reset('wide', 'the operator terminal in the working copy');
  await cam.hold(2000);

  await command(page, DEPLOY);
  rec.note('deploy_typed');
  if (!(await idle(page, t.prompt, DEPLOY_SECONDS * 1000))) throw new Error(`the deployment did not end within ${DEPLOY_SECONDS} s`);
  const deployed = await screen(page);
  if (/FAILED/.test(deployed.joined)) throw new Error('the deployment printed FAILED: take again after scripts/destroy.py');
  for (const ready of ['agenttelemetry_code_agent READY', 'agenttelemetry_doc_agent READY']) {
    if (!deployed.joined.includes(ready)) throw new Error(`the deployment did not print '${ready}'`);
  }
  rec.note('deploy_ready');
  await cam.rows('deploy_ready', 'agenttelemetry_code_agent READY', 'done', { kmax: 1.5 }, 'both Runtimes READY');
  await rec.text('deploy_ready');
  await cam.hold(5000);
  await cam.reset('wide', 'the operator terminal');
  await cam.hold(1500);

  await command(page, INVOKE);
  rec.note('invoke_typed');
  if (!(await idle(page, t.prompt, INVOKE_SECONDS * 1000))) throw new Error(`the questions did not end within ${INVOKE_SECONDS} s`);
  const asked = await screen(page);
  if (/FAILED/.test(asked.joined)) throw new Error('a question printed FAILED: take again after scripts/destroy.py');
  if (!asked.joined.includes('slow session=')) throw new Error('the slow question printed no line');
  const answered = (asked.joined.match(/points_found=/g) || []).length;
  if (answered < 9) console.warn(`invoke_done: ${answered} answer lines on the screen (the others scrolled away)`);
  rec.note('invoke_done', { answered });
  await cam.reset('invoke_done', 'nine answers');
  await rec.text('invoke_done');
  await cam.hold(4000);
  // the slow question is the last line: from its first row to the row before the prompt (a wrapped line spans rows)
  const { rows } = await screen(page);
  const first = rows.findIndex(r => r.includes('slow session='));
  let last = rows.length - 1;
  while (last > first && (!rows[last].trim() || rows[last].trim() === t.prompt)) last--;
  await cam.lines('slow_row', first, last, { kmax: 1.7 }, 'the slow question');
  await rec.text('slow_row');
  await cam.hold(8000);
}
