// The state a take needs (lib/take_state.py, which reads the operator's working copy and CloudWatch Omni), checked
// before the take's first frame:
//   import { needState } from '../lib/state.mjs';
//   await needState({ deployed: true, code_state: 'before', slow_before_within: 45 });
// The script prints no account number, ARN or Omni space or profile ID; the error carries only its lines.
import { execFile } from 'node:child_process';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const LIB = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(LIB, '..', '..', '..');
const SCRIPT = path.join(LIB, 'take_state.py');

function takeState(args) {
  return new Promise(resolve => {
    execFile('uv', ['run', '--quiet', '--project', REPO, 'python', SCRIPT, ...args],
      { cwd: REPO, timeout: 300000, maxBuffer: 4 << 20 },
      (error, stdout, stderr) => resolve({ code: error ? (typeof error.code === 'number' ? error.code : 2) : 0,
        out: String(stdout).trim(),
        // a crash prints its traceback to stderr: its last line says what went wrong (account numbers masked)
        err: String(stderr).trim().split('\n').pop()
          .replace(/(?<![0-9])[0-9]{12}(?![0-9])/g, '<account>').replace(/(?<![0-9])[0-9]{4}-[0-9]{4}-[0-9]{4}(?![0-9])/g, '<account>') }));
  });
}

/** The state as take_state.py reads it (deployed, code_state, code_version, alert, slow_sessions). */
export async function demoState() {
  const { code, out, err } = await takeState([]);
  if (code !== 0) throw new Error(`take_state.py failed (exit ${code}): ${out || err}`);
  return JSON.parse(out);
}

/** Stop the take unless the state is what it needs, with take_state.py's lines, e.g. "code_state: want before, is
 * modified". */
export async function needState(want) {
  const { code, out, err } = await takeState(['--need', JSON.stringify(want)]);
  if (code === 0) return;
  if (code === 1) throw new Error(`the take needs another state: ${out.split('\n').join('; ')}`);
  throw new Error(`take_state.py failed (exit ${code}): ${out || err}`);   // not a difference: a crash or a bad want
}
