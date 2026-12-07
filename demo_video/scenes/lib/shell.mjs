// Adapted from agent-hosting-hub (demo_video/scenes/lib/shell.mjs).
// Terminal takes: the operator's terminal (ttyd on 127.0.0.1:7681, the surface 'shell' of record.sh), whose prompt
// texts.mjs gives.
import { term } from './plugin.mjs';

export const TERMINAL = 'http://127.0.0.1:7681';

/** The last row of the screen that holds text. */
export async function lastRow(page) {
  const rows = (await term.screenText(page)).split('\n').filter(r => r.trim());
  return rows.length ? rows[rows.length - 1] : '';
}

/** Wait until the shell is back at its prompt (the last row is the prompt alone); false on a timeout. */
export async function idle(page, prompt, timeoutMs = 60000) {
  const t0 = Date.now();
  while (Date.now() - t0 < timeoutMs) {
    if ((await lastRow(page)).trim() === prompt) return true;
    await page.waitForTimeout(300);
  }
  console.warn(`idle: no '${prompt}' prompt after ${timeoutMs} ms`);
  return false;
}

/** Open the operator's terminal at 28 px and 100 columns (or `fontSize` and `cols`), wait for its prompt, clear it,
 * put the camera in. `check`: a shell test run before the screen is cleared (before the first shot, so it is cut from
 * every clip); the take stops when it does not print `ready`. */
export async function openShell(page, rec, t, { check, fontSize = 28, cols = 100 } = {}) {
  await term.openTerminal(page, TERMINAL, { fontSize, cols });
  if (!(await idle(page, t.prompt, 20000))) throw new Error(`the terminal shows no '${t.prompt}' prompt`);
  if (check) {
    await term.run(page, `if ${check}; then echo ready; else echo not-ready; fi`);
    await idle(page, t.prompt, 15000);
    const rows = (await term.screenText(page)).split('\n').map(r => r.trim());
    if (!rows.includes('ready')) throw new Error(`the terminal is not ready for this take: ${check}`);
  }
  await term.run(page, 'clear');
  await idle(page, t.prompt, 5000);
  await rec.install();
}

/** Type one command like a person (ASCII), then Enter. */
export async function command(page, line) {
  await term.type(page, line, 45);
  await page.waitForTimeout(500);
  await page.keyboard.press('Enter');
}

/** Wait for a text on the screen; a timeout stops the take with one line. */
export async function need(page, text, timeoutMs, what) {
  if (!(await term.waitFor(page, text, timeoutMs))) throw new Error(`${what}: '${text}' did not show within ${timeoutMs / 1000} s`);
}
