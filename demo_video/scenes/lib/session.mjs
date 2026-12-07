// The saved sign-in session of the console and CloudWatch Omni (demo_video/out/session/state.json, written by
// demo_video/tools/omni_session.mjs), put back into a take's page, and the check that the page is still signed in.
// The session is a credential: nothing here prints a cookie, a value of localStorage, a host or a URL.
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

// the output folder: DEMO_VIDEO_OUT when set (record.sh sets it), else demo_video/out
export const OUT = process.env.DEMO_VIDEO_OUT || path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..', '..', 'out');
export const STATE = path.join(OUT, 'session', 'state.json');
const AGAIN = 'run console_login.py and omni_session.mjs';
const ENDED = `the session has ended: ${AGAIN}`;

function state() {
  if (!fs.existsSync(STATE)) throw new Error(`no saved session (demo_video/out/session/state.json): ${AGAIN}`);
  return JSON.parse(fs.readFileSync(STATE, 'utf8'));
}

/** The origin of Omni where the saved session signed in (the endpoint Omni's sign-in handed it to). */
export function omniOrigin() {
  const { omni } = state();
  if (!omni) throw new Error(`the saved session names no Omni origin: ${AGAIN}`);
  return omni;
}

/** Put the cookies and localStorage of the saved session into the page's context, before its first navigation: the
 * cookies now, localStorage by a script that runs before the page's own on every document of a saved origin. */
export async function restore(page) {
  const { cookies = [], origins = [] } = state();
  await page.context().addCookies(cookies);
  const stores = Object.fromEntries(origins.map(o => [o.origin, o.localStorage]));
  await page.addInitScript(stores => {
    const mine = stores[location.origin];
    if (!mine || sessionStorage.getItem('__demoSessionRestored')) return;
    for (const { name, value } of mine) if (localStorage.getItem(name) === null) localStorage.setItem(name, value);
    sessionStorage.setItem('__demoSessionRestored', '1');
  }, stores);
}

/** Stop the take when the page shows a sign-in screen (the AWS sign-in site, Omni's /login, or Omni's sign-in
 * choices) instead of the signed-in app. */
export async function needSignedIn(page) {
  let url;
  try { url = new URL(page.url()); } catch { throw new Error(ENDED); }
  if (/(^|\.)signin\.aws\.amazon\.com$/.test(url.host) || /^\/(login|oauth)/.test(url.pathname)) throw new Error(ENDED);
  const signIn = page.getByText(/^Sign in via AWS console$|^Sign in with IAM Identity Center$/).first();
  if (await signIn.isVisible().catch(() => false)) throw new Error(ENDED);
}
