// Probe take (in no reel): the console's two screens, Agent Observability and Model Invocations, five seconds each, wide,
// with the top bar hidden. Recorded again whenever the sign-in or the hiding may have changed:
//   demo_video/scenes/record.sh 00-probe-console 90
import { openPrivately, stillPrivate, CONSOLE } from '../lib/private.mjs';
import { kit } from '../lib/take.mjs';

export const surfaces = ['console'];

export default async function storyboard({ page, rec, option }) {
  await openPrivately(page, 'console', CONSOLE.agents);
  await page.getByText('Agents (', { exact: false }).first().waitFor({ timeout: 30000 });
  await rec.install();
  const cam = kit({ page, rec, option });
  await cam.reset('agents', 'Agent Observability, wide');
  await cam.hold(5000);
  await page.evaluate(hash => { location.hash = hash; }, CONSOLE.models);
  await page.waitForTimeout(8000);
  await stillPrivate(page, 'console');
  await cam.reset('models', 'Model Invocations, wide');
  await cam.hold(5000);
}
