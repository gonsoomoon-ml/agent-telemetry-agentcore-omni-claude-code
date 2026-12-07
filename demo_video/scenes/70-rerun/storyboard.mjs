// Take 70-rerun: the slow question sent again in the operator's terminal, after Claude Code's fix is deployed.
//   demo_video/scenes/record.sh 70-rerun 120
// Notes (caption anchors): rerun_typed, rerun_done (with what the line says: session, seconds, code tool calls,
// tokens, points found). Shots (each with its rec.text): wide, rerun_row (the result line).
import { term } from '../lib/plugin.mjs';
import { openShell, command, idle } from '../lib/shell.mjs';
import { needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';
import { texts } from '../lib/texts.mjs';

export const surfaces = ['shell'];

const INVOKE = 'uv run python scripts/invoke.py --id slow';
const INVOKE_SECONDS = 90;

/** The values of the slow question's line (session=… seconds=… code_tool_calls=…), from the joined screen. */
export function lineValues(joined) {
  const m = joined.match(/slow session=(\S+)\s+seconds=([\d.]+)\s+doc_tokens=(\d+)\s+code_tool_calls=(\d+)\s+code_tokens=(\d+)\s+points_found=(\d+)/);
  if (!m) return null;
  const [, session, seconds, doc_tokens, code_tool_calls, code_tokens, points_found] = m;
  return { session, seconds: Number(seconds), doc_tokens: Number(doc_tokens), code_tool_calls: Number(code_tool_calls),
    code_tokens: Number(code_tokens), points_found: Number(points_found) };
}

export default async function storyboard({ page, rec, option }) {
  const t = texts(option);
  await needState({ deployed: true, code_state: 'modified' });
  await openShell(page, rec, t);
  const cam = kit({ page, rec, option });
  await cam.reset('wide', 'the operator terminal');
  await cam.hold(2000);

  await command(page, INVOKE);
  rec.note('rerun_typed');
  if (!(await idle(page, t.prompt, INVOKE_SECONDS * 1000))) throw new Error(`the question did not end within ${INVOKE_SECONDS} s`);
  const rows = (await term.screenText(page)).split('\n');
  const joined = rows.join('');
  if (/FAILED|Traceback|Error/.test(joined)) throw new Error('the question printed an error: take it again');
  const values = lineValues(joined);
  if (!values) throw new Error('the slow question printed no line');
  rec.note('rerun_done', values);
  // the line from its first row to the row before the prompt (a wrapped line spans rows)
  const first = rows.findIndex(r => r.includes('slow session='));
  let last = rows.length - 1;
  while (last > first && (!rows[last].trim() || rows[last].trim() === t.prompt)) last--;
  await cam.lines('rerun_row', first, last, { kmax: 1.7 }, 'the slow question, after the fix');
  await rec.text('rerun_row');
  await cam.hold(8000);
}
