// Sign in to the AWS console and to CloudWatch Omni with the recording role, and save the session for the takes.
//   python3 demo_video/tools/console_login.py && node demo_video/tools/omni_session.mjs
// Opens the console sign-in link that console_login.py wrote (demo_video/out/session/console-login.txt), then
// $OMNI_HOST/login -> "Sign in via AWS console" -> "Existing federated identity session" -> Continue: Omni takes the
// console's federated session. Continue opens a tab that may land on another endpoint of the same Omni domain (a
// custom endpoint, whose name is a private word): the session holds there, so that origin is where the takes go.
// Writes demo_video/out/session/state.json (cookies and localStorage of both, and `omni`, the signed-in Omni origin;
// mode 600) for lib/session.mjs and deletes the link, on every way out of its own (a missing setting or a failure too:
// a link is used once). A kill signal while the browser is open leaves the link file: delete it by hand then. Prints
// no link, token, cookie, host or account; on a failure one line with the page's path. The role session lasts one
// hour: run both tools again when it ends.
// Needs OMNI_HOST and PLAYWRIGHT_ROOT (a folder with node_modules/playwright).
import fs from 'node:fs';
import path from 'node:path';
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';

const folder = path.join(process.env.DEMO_VIDEO_OUT || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', 'out'), 'session');
const linkFile = path.join(folder, 'console-login.txt');
const stateFile = path.join(folder, 'state.json');
const AGAIN = 'run demo_video/tools/console_login.py first';

function stop(message) { console.log(message); process.exitCode = 1; }
/** The sign-in link is a credential: it goes on every way out of this script's own, used or not. */
const forget = () => fs.rmSync(linkFile, { force: true });
function quit(message, code) { stop(message); forget(); process.exit(code); }

const host = process.env.OMNI_HOST;
const root = process.env.PLAYWRIGHT_ROOT;
if (!host) quit('OMNI_HOST must name the CloudWatch Omni host', 2);
if (!root || !fs.existsSync(path.join(root, 'node_modules', 'playwright'))) {
  quit('PLAYWRIGHT_ROOT must name a folder with node_modules/playwright', 2);
}
if (!fs.existsSync(linkFile)) { stop(`no console sign-in link (demo_video/out/session/console-login.txt): ${AGAIN}`); process.exit(1); }
const omniUrl = /^https?:\/\//.test(host) ? host.replace(/\/+$/, '') : `https://${host}`;
let omniHost = '';
try { omniHost = new URL(omniUrl).host; } catch { quit('OMNI_HOST is not a host name', 2); }
const omniParent = omniHost.split('.').slice(1).join('.');
const isOmni = u => u.host === omniHost || u.host.endsWith(`.${omniParent}`);

/** Where a page is, without its host, query or fragment (they may hold the account, a code or a token). */
function where(page) {
  try {
    const u = new URL(page.url());
    const site = isOmni(u) ? 'omni' : u.host.endsWith('signin.aws.amazon.com') ? 'sign-in'
      : u.host.endsWith('console.aws.amazon.com') ? 'console' : 'another site';
    return `${site} ${u.pathname.replace(/[0-9]{12}/g, '<account>').slice(0, 80)}`;
  } catch { return 'no page'; }
}

let browser = null;
try {
  const { chromium } = createRequire(path.join(path.resolve(root), 'noop.js'))('playwright');
  browser = await chromium.launch({ headless: true });
  const context = await browser.newContext({ viewport: { width: 1920, height: 1080 } });
  const page = await context.newPage();
  // 1) the console, signed in through the federation link
  const link = fs.readFileSync(linkFile, 'utf8').trim();
  await page.goto(link, { waitUntil: 'domcontentloaded', timeout: 90000 }).catch(() => {});
  const inConsole = await page.waitForURL(u => u.host.endsWith('console.aws.amazon.com'), { timeout: 60000 })
    .then(() => true, () => false);
  if (!inConsole) throw new Error(`the console did not open (at ${where(page)}): the link is used or expired, ${AGAIN}`);
  await page.waitForTimeout(5000);
  // 2) Omni, signed in with the console's session
  await page.goto(`${omniUrl}/login`, { waitUntil: 'domcontentloaded', timeout: 60000 });
  await page.waitForTimeout(3000);
  for (const label of ['Decline', 'Accept']) {   // the cookie notice, when it shows
    const button = page.getByRole('button', { name: label, exact: true }).first();
    if (await button.isVisible().catch(() => false)) { await button.click().catch(() => {}); break; }
  }
  const step = async (what, locator, timeout = 10000) => {
    await locator.click({ timeout }).catch(() => { throw new Error(`no '${what}' on Omni's sign-in page (at ${where(page)})`); });
    await page.waitForTimeout(1500);
  };
  await step('Sign in via AWS console', page.getByText('Sign in via AWS console').first());
  await step('Existing federated identity session', page.getByText('Existing federated identity session').first());
  await step('Continue', page.getByRole('button', { name: /Continue/ }).first());
  // the tab (this one or one that Continue opened) where Omni shows a page other than its sign-in page
  const signedIn = () => context.pages().find(p => {
    try { const u = new URL(p.url()); return isOmni(u) && !/\/login/.test(u.pathname); } catch { return false; }
  });
  let omni;
  for (const t0 = Date.now(); !(omni = signedIn()) && Date.now() - t0 < 60000;) await page.waitForTimeout(500);
  if (!omni) throw new Error(`Omni did not sign in within 60 s (at ${where(page)})`);
  await omni.waitForTimeout(8000);   // the app writes its own session facts to localStorage once it has loaded
  if (/\/login/.test(new URL(omni.url()).pathname)) throw new Error(`Omni went back to its sign-in page (at ${where(omni)})`);
  // 3) the session, for the takes
  const state = await context.storageState();
  fs.mkdirSync(folder, { recursive: true, mode: 0o700 });
  const fd = fs.openSync(stateFile, 'w', 0o600);
  fs.fchmodSync(fd, 0o600);
  fs.writeSync(fd, JSON.stringify({ ...state, omni: new URL(omni.url()).origin }));
  fs.closeSync(fd);
  console.log(`ok, the session is saved (demo_video/out/session/state.json, ${state.cookies.length} cookies); `
    + 'it ends with the role session, an hour after console_login.py');
} catch (error) {
  stop(`no session saved: ${String(error.message).split('\n')[0].replace(new RegExp(`[\\w.-]*${omniParent.replaceAll('.', '\\.')}`, 'g'), '<omni>').replace(/[0-9]{12}/g, '<account>').slice(0, 300)}`);
} finally {
  await browser?.close();
  forget();                                // the link is a credential: used once, then gone
}
