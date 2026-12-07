// CloudWatch Omni's views as the takes use them: open one from Omni's home, narrow its time range, and the range that
// holds the newest slow run before the fix (take_state.py's slow_sessions, kind "before") and nothing earlier.
//   import { openView, narrow, newestBefore, rangeMinutes } from '../lib/omni.mjs';
import { stillPrivate } from './private.mjs';
import { demoState } from './state.mjs';

/** From Omni's home, open one of its views by its name and wait for `ready` to show. */
export async function openView(page, rec, name, ready) {
  await page.getByText(name, { exact: true }).first().waitFor({ timeout: 30000 });
  await rec.tap(page.getByText(name, { exact: true }).first(), { key: name.toLowerCase().replace(/\s+/g, '_') });
  await page.getByText(ready, { exact: true }).first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(3000);
  await stillPrivate(page, 'omni');
}

/** Narrow the view's range to the past `minutes` minutes (the picker's time expression). The picker's button keeps
 * the focus when its dialog closes, and a focused button shows its tooltip (the range's start and end, over the
 * view's top right corner): the focus is taken off it and the tooltip waited out, and the mouse rests on the empty
 * rail on the left, where it lies over no chart. */
export async function narrow(page, rec, minutes) {
  const trigger = page.locator('button[aria-haspopup=dialog]', { hasText: /^Past / }).first();
  await rec.tap(trigger, { key: 'range' });
  const expression = page.locator('input[aria-label="Time expression"]');
  await expression.waitFor({ timeout: 10000 });
  await expression.fill('');
  await page.keyboard.type(`${minutes}m`, { delay: 120 });
  await page.waitForTimeout(600);
  await page.keyboard.press('Enter');
  rec.note('range', { minutes });
  await page.getByText(`Past ${minutes} minutes`, { exact: true }).first().waitFor({ timeout: 15000 });
  await page.mouse.move(24, 600);
  await page.evaluate(() => document.activeElement?.blur());
  const tooltip = page.getByText(/^UTC$/).first();
  await tooltip.waitFor({ state: 'hidden', timeout: 8000 }).catch(() => {
    throw new Error("the range picker's tooltip did not close (lib/omni.mjs)");
  });
  await page.waitForTimeout(8000);
  await stillPrivate(page, 'omni');
}

/** The newest slow session of kind "before" (take_state.py decides the kind); the take stops when there is none. */
export async function newestBefore() {
  const newest = (await demoState()).slow_sessions.find(s => s.kind === 'before');
  if (!newest) throw new Error('no slow run before the fix in Omni (take_state.py: no session of kind "before")');
  return newest;
}

/** Minutes of a range that holds that run and the questions sent just before it (--all sends eight in the minute or
 * two before the slow one): its age rounded up, plus 4. */
export const rangeMinutes = newest => Math.ceil(newest.minutes_ago) + 4;

/** Minutes of a range that holds every run of this deployment and nothing earlier: from the oldest slow run before the
 * fix of the last `withinMinutes` minutes (10-run's), as rangeMinutes counts it. The runs of earlier deployments are
 * hours older. */
export async function deploymentRangeMinutes(withinMinutes = 60) {
  const runs = (await demoState()).slow_sessions.filter(s => s.kind === 'before' && s.minutes_ago <= withinMinutes);
  if (!runs.length) throw new Error(`no slow run before the fix in the last ${withinMinutes} minutes`);
  return rangeMinutes(runs[runs.length - 1]);   // newest first: the last is the oldest
}

/** The union of the rectangles of `elements` (element handles' selectors, marked data-demo=`name`-<i>) in the
 * camera's page coordinates, cut at `bottom`; null when none is drawn. For shots that hold several parts of a view. */
export const unionRect = (page, name, selectors, { bottom = 1080 } = {}) =>
  page.evaluate(([name, selectors, bottom]) => {
    const found = selectors.flatMap(s => [...document.querySelectorAll(s)]).filter(e => e.getBoundingClientRect().height > 0);
    const rects = found.map((e, i) => { e.setAttribute('data-demo', `${name}-${i}`); return window.__cam.rect(`[data-demo="${name}-${i}"]`); }).filter(Boolean);
    if (!rects.length) return null;
    const x = Math.min(...rects.map(r => r.x)), y = Math.min(...rects.map(r => r.y));
    const x2 = Math.max(...rects.map(r => r.x + r.w)), y2 = Math.min(bottom, Math.max(...rects.map(r => r.y + r.h)));
    return { x, y, w: x2 - x, h: y2 - y };
  }, [name, selectors, bottom]);
