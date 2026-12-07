// Take 20-console: the run of 10-run in the CloudWatch console, top bar hidden. Agent Observability over the last hour
// (the agents table), then Model Invocations with only Sonnet 5.5 chosen (the token graphs). Needs the deployment of
// 10-run, its slow run less than 45 minutes old, and a console sign-in less than 50 minutes old:
//   python3 demo_video/tools/console_login.py && node demo_video/tools/omni_session.mjs
//   demo_video/scenes/record.sh 20-console 180
// Shots (each with its rec.text): agents, agents_table, models, tokens_graph.
import { openPrivately, stillPrivate, CONSOLE } from '../lib/private.mjs';
import { needState } from '../lib/state.mjs';
import { kit } from '../lib/take.mjs';

export const surfaces = ['console'];

const MODEL = 'us.anthropic.claude-sonnet-5-5';
const RANGE = /^1h$/;

const INVOCATIONS = '[data-testid="model-invocation-table"]';   // the console's own test id
const AGENTS_TABLE = '[data-testid="agents-table-component"]';   // the console's own test id

/** Press the 1h range button unless it is pressed already, and wait for the page to load again. */
async function oneHour(page, rec) {
  const button = page.locator('button[aria-pressed]', { hasText: RANGE }).first();
  await button.waitFor({ timeout: 30000 });
  if ((await button.getAttribute('aria-pressed')) !== 'true') {
    await rec.tap(button, { key: 'range_1h', label: 'the last hour' });
    await page.waitForTimeout(6000);
  }
}

export default async function storyboard({ page, rec, option }) {
  await needState({ deployed: true, code_state: 'before', slow_before_within: 45 });
  await openPrivately(page, 'console', CONSOLE.agents);
  await page.getByText('Agents (', { exact: false }).first().waitFor({ timeout: 30000 });
  // Model Invocations lists every call below its graphs (never filmed): its request IDs are UUIDs whose last group can
  // be 12 digits, which the text check takes for an account number. Hidden as the top bar is, in this single-page app
  // the style stays when the take moves to Model Invocations.
  await page.addStyleTag({ content: `${INVOCATIONS}, ${INVOCATIONS} * { visibility: hidden !important; }` });
  await rec.install();
  const cam = kit({ page, rec, option });

  // Agent Observability over the last hour
  await oneHour(page, rec);
  await page.getByText('agenttelemetry_code_agent', { exact: true }).first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(2000);
  await stillPrivate(page, 'console');
  await cam.reset('agents', 'Agent Observability, the last hour');
  await rec.text('agents');
  await cam.hold(5000);
  if (!(await page.locator(AGENTS_TABLE).count())) throw new Error(`the agents table (${AGENTS_TABLE}) was not found`);
  await cam.focus('agents_table', AGENTS_TABLE, { pad: 12, kmax: 1.6 }, 'the agents table');
  await rec.text('agents_table');
  await cam.hold(7000);
  await cam.reset('wide');

  // Model Invocations, Sonnet 5.5 only
  await rec.tap(page.getByRole('link', { name: 'Model Invocations', exact: true }).first(), { key: 'model_invocations' });
  await page.getByText('Select the model', { exact: true }).first().waitFor({ timeout: 30000 });
  await page.waitForTimeout(3000);
  await stillPrivate(page, 'console');
  const how = page.locator('[role=button][aria-expanded=true]', { hasText: /^How it works$/ });
  if (await how.count()) { await rec.tap(how.first(), { key: 'how_it_works', label: 'fold the introduction' }); await page.waitForTimeout(1000); }
  await oneHour(page, rec);
  await rec.tap(page.locator('button[aria-haspopup=dialog][id^="trigger"]').first(), { key: 'models', label: 'the model list' });
  await page.locator('[role=option]').first().waitFor({ timeout: 15000 });
  const others = page.locator('[role=option][aria-selected=true]').filter({ hasNotText: MODEL });
  for (let i = 0; i < 12 && await others.count(); i++) {
    await rec.tap(others.first(), { key: 'model_off' });
    await page.waitForTimeout(400);
  }
  if (await others.count()) throw new Error('a model other than Sonnet 5.5 is still chosen');
  if (!(await page.locator('[role=option][aria-selected=true]', { hasText: MODEL }).count())) throw new Error(`${MODEL} is not chosen`);
  await page.keyboard.press('Escape');
  rec.note('sonnet_only');
  const chart = page.locator('[data-testid=widget-container]', { hasText: 'Input and Output Token Usage' });
  await chart.locator('.highcharts-series path, .highcharts-graph').first().waitFor({ timeout: 60000 });
  await page.waitForTimeout(3000);
  await stillPrivate(page, 'console');
  await cam.reset('models', 'Model Invocations, Sonnet 5.5, the last hour');
  await rec.text('models');
  await cam.hold(5000);
  // the first two graphs side by side: input and output tokens, total tokens
  const graphs = await page.evaluate(() => {   // in the camera's page coordinates (window.__cam.rect)
    const widgets = [...document.querySelectorAll('[data-testid=widget-container]')].slice(0, 2);
    if (widgets.length < 2) return null;
    widgets.forEach((e, i) => e.setAttribute('data-demo', `graph-${i}`));
    const [a, b] = [0, 1].map(i => window.__cam.rect(`[data-demo="graph-${i}"]`));
    return a && b ? { x: a.x, y: a.y, w: b.x + b.w - a.x, h: Math.max(a.h, b.h) } : null;
  });
  if (!graphs) throw new Error('the token graphs were not found');
  await cam.region('tokens_graph', graphs.x, graphs.y, graphs.w, graphs.h, { pad: 10, kmax: 1.8 }, 'the token graphs');
  await rec.text('tokens_graph');
  await cam.hold(8000);
}
