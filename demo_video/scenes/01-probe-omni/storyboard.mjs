// Probe take (in no reel): CloudWatch Omni's Agent traces and Agent cost, five seconds each, wide, with the sidebar
// collapsed and the space selector hidden. Each opens from Omni's home ("Recently opened"). Recorded again whenever the
// sign-in or the hiding may have changed:
//   demo_video/scenes/record.sh 01-probe-omni 90
import { openPrivately, stillPrivate } from '../lib/private.mjs';
import { omniOrigin } from '../lib/session.mjs';
import { kit } from '../lib/take.mjs';

export const surfaces = ['omni'];

/** From Omni's home, open one of its views by its name and wait for `ready` to show. */
async function openView(page, rec, name, ready) {
  await rec.tap(page.getByText(name, { exact: true }).first(), { key: name.toLowerCase().replace(/\s+/g, '-') });
  await page.getByText(ready, { exact: true }).first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(4000);
  await stillPrivate(page, 'omni');
}

export default async function storyboard({ page, rec, option }) {
  await openPrivately(page, 'omni');
  await page.getByText('Agent traces', { exact: true }).first().waitFor({ timeout: 30000 });
  await rec.install();
  const cam = kit({ page, rec, option });
  await openView(page, rec, 'Agent traces', 'Total traces');
  await cam.reset('traces', 'Agent traces, wide');
  await cam.hold(5000);
  await page.goto(`${omniOrigin()}/home/`, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.getByText('Agent cost', { exact: true }).first().waitFor({ timeout: 30000 });
  await stillPrivate(page, 'omni');
  await rec.install();
  await openView(page, rec, 'Agent cost', 'Agent cost');
  await cam.reset('cost', 'Agent cost, wide');
  await cam.hold(5000);
}
