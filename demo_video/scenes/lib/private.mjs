// What a console or Omni take must not show, hidden before the first frame and checked before the first shot.
//   import { openPrivately, CONSOLE } from '../lib/private.mjs';
//   await openPrivately(page, 'console', CONSOLE.models);   // or (page, 'omni'): Omni's home
//   await rec.install();
// The console's top bar (header#awsc-nav-header) holds the account tile (the owner's name, the account number, the
// role and session) and the three steps of the console's tour; Omni's sidebar, expanded (hidden whole until it is
// collapsed), and its space selector show
// the space name, which holds the account number. They are hidden with `visibility: hidden` (the layout stays as it
// is) by a style put into every document of the page before the page's own scripts run, so no frame of the raw take
// shows them either. The selectors are an element id and data-testid attributes, which the apps keep for their own
// tests, not their generated class names. Then the page's text is searched for the private words, a 12-digit number
// and NNNN-NNNN-NNNN: a hit stops the take before its first shot, naming only the kind.
import fs from 'node:fs';
import path from 'node:path';
import { restore, needSignedIn, omniOrigin, OUT } from './session.mjs';

export const CONSOLE = { agents: '#/gen-ai-observability/agent-core/agents', models: '#/gen-ai-observability/model-invocation' };
const CONSOLE_HOME = 'https://us-west-2.console.aws.amazon.com/cloudwatch/home?region=us-west-2';
const OMNI_HOME = '/home/';
const TOP_BAR = '#awsc-nav-header';
const TOUR = `${TOP_BAR} [role="dialog"]`;
const ACCOUNT_TILE = '[data-testid="awsc-account-info-tile"]';
const SIDEBAR = '[data-testid="app-sidebar"], [data-testid="expanded-sidebar"]';
const EXPANDED = '[data-testid="expanded-sidebar"]';
const COLLAPSE = '[data-testid="sidebar-collapse-button"]';
const SPACE = '[data-testid="space-switcher-trigger"]';
// an element and everything in it (a descendant may set its own visibility: visible)
const hidden = selectors => selectors.map(s => `${s}, ${s} *`).join(', ') + ' { visibility: hidden !important; }';
// Omni: the expanded sidebar as a whole (recent threads, the space selector with the space name, the account menu),
// blank from the first frame until it is collapsed, and the space selector of the collapsed rail
const CSS = { console: hidden([TOP_BAR]), omni: hidden([EXPANDED, SPACE]) };
const STYLE_ID = '__demo-private';
const WORDS_FILE = process.env.DEMO_PRIVATE_WORDS_FILE
  || path.join(OUT, 'session', 'private-words.txt');

const styled = new WeakSet();   // the pages that load the style into every document already

/** The style that hides, put into the document now and (from here on) into every document the page loads. */
async function hideFromTheStart(page, css) {
  const put = ([css, id]) => {
    const add = () => {
      if (document.getElementById(id)) return;
      const style = document.createElement('style');
      style.id = id;
      style.textContent = css;
      (document.head || document.documentElement).appendChild(style);
    };
    if (document.documentElement) add();
    document.addEventListener('DOMContentLoaded', add);
  };
  if (!styled.has(page)) { styled.add(page); await page.addInitScript(put, [css, STYLE_ID]); }
  if (page.url().startsWith('http')) await page.evaluate(put, [css, STYLE_ID]);
}

/** Whether an element matching `selector` is drawn (visibility counted); false when none matches. */
const drawn = (page, selector) => page.evaluate(sel => [...document.querySelectorAll(sel)].some(e =>
  e.checkVisibility({ visibilityProperty: true, opacityProperty: true })), selector);

/** Whether an element matching `selector` takes room on the page (drawn or hidden by visibility). */
const laidOut = (page, selector) => page.evaluate(sel => [...document.querySelectorAll(sel)].some(e => {
  const r = e.getBoundingClientRect(); return r.width > 1 && r.height > 1;
}), selector);

/** Hide the console's top bar and close the console's tour ("Service menu", then two more steps). */
export async function hideConsoleChrome(page) {
  await hideFromTheStart(page, CSS.console);
  await page.waitForSelector(TOP_BAR, { state: 'attached', timeout: 30000 }).catch(() => {
    throw new Error(`the console shows no top bar (${TOP_BAR}): its page has changed, see lib/private.mjs`);
  });
  // the tour shows a few seconds after the page, one step a time, each in the (hidden) top bar: Next, Next, Done
  for (let step = 0, waitMs = 6000; step < 6; step++, waitMs = 2500) {
    const open = await page.waitForSelector(TOUR, { state: 'attached', timeout: waitMs }).then(() => true, () => false);
    if (!open) break;
    await page.evaluate(sel => {
      const button = [...document.querySelectorAll(`${sel} button`)].find(b => /^(Next|Done|Close)$/.test(b.textContent.trim()));
      if (button) button.click(); else document.querySelector(sel)?.remove();   // a step without its buttons: out of the way
    }, TOUR);
    await page.waitForTimeout(800);
  }
  await needConsoleChromeHidden(page);
}

async function needConsoleChromeHidden(page) {
  if (await drawn(page, `${TOP_BAR}, ${ACCOUNT_TILE}`)) throw new Error("the console's top bar is not hidden (lib/private.mjs)");
}

/** Collapse Omni's sidebar and hide the space selector: both show the account number and the space name. */
export async function collapseOmniSidebar(page) {
  await hideFromTheStart(page, CSS.omni);
  await page.waitForSelector(SIDEBAR, { state: 'attached', timeout: 30000 }).catch(() => {
    throw new Error(`Omni shows no sidebar (${SIDEBAR}): its page has changed, see lib/private.mjs`);
  });
  // the expanded sidebar is laid out but blank (hidden by the style): collapse it through the DOM, as its button is
  // hidden too
  if (await laidOut(page, EXPANDED)) {
    await page.evaluate(sel => document.querySelector(sel)?.click(), `${EXPANDED} ${COLLAPSE}, ${COLLAPSE}`);
    await page.waitForTimeout(800);
  }
  if (await laidOut(page, EXPANDED)) throw new Error("Omni's sidebar did not collapse (lib/private.mjs)");
  if (await drawn(page, EXPANDED)) throw new Error("Omni's expanded sidebar is not hidden (lib/private.mjs)");
  if (await drawn(page, SPACE)) throw new Error("Omni's space selector is not hidden (lib/private.mjs)");
}

/** The private words: DEMO_PRIVATE_WORDS (comma-separated) and the words file, as lib/check_texts.sh reads them. */
export function privateWords() {
  const words = (process.env.DEMO_PRIVATE_WORDS || '').split(',');
  if (fs.existsSync(WORDS_FILE)) words.push(...fs.readFileSync(WORDS_FILE, 'utf8').split('\n'));
  return [...new Set(words.map(w => w.trim()).filter(Boolean))];
}

/** Stop the take when the text the page shows holds a private word, a 12-digit number or NNNN-NNNN-NNNN (only the
 * kind is said). */
export async function needNothingPrivate(page) {
  const words = privateWords();
  if (!words.length) throw new Error('no private word: write them to demo_video/out/session/private-words.txt (mode 600)');
  const kinds = await page.evaluate(words => {
    const text = document.body.innerText.toLowerCase();
    // trace and span IDs (hex, 16 or more, a letter a-f among them) left out of the 12-digit rule, as in check_texts.sh
    const bare = document.body.innerText.replace(/(?<![0-9A-Za-z])(?=[0-9a-f]*[a-f])[0-9a-f]{16,}(?![0-9A-Za-z])/g, ' ');
    const found = [];
    if (/(?<![0-9])[0-9]{12}(?![0-9])/.test(bare)) found.push('a 12-digit number');
    if (/(?<![0-9])[0-9]{4}-[0-9]{4}-[0-9]{4}(?![0-9])/.test(text)) found.push('an account number NNNN-NNNN-NNNN');
    if (words.some(w => text.includes(w.toLowerCase()))) found.push('a private word');
    return found;
  }, words);
  if (kinds.length) throw new Error(`the page shows ${kinds.join(', ')}: not filmed (lib/private.mjs)`);
}

/** Open a surface for a take: the saved session, then its first page (console: CONSOLE_HOME + a CONSOLE hash,
 * agents by default; omni: a path of the signed-in Omni origin, its home by default), the sign-in check, then the
 * hiding and the text check. Every console or omni storyboard starts with it. */
export async function openPrivately(page, surface, where) {
  if (!['console', 'omni'].includes(surface)) throw new Error(`openPrivately: no surface '${surface}' (console, omni)`);
  await restore(page);
  await hideFromTheStart(page, CSS[surface]);
  const url = surface === 'console' ? CONSOLE_HOME + (where ?? CONSOLE.agents) : omniOrigin() + (where ?? OMNI_HOME);
  await page.goto(url, { waitUntil: 'domcontentloaded', timeout: 90000 }).catch(error => {
    throw new Error(`the ${surface} did not open: ${String(error.message).split('\n')[0].replace(/https?:\/\/\S+/g, '<url>')}`);
  });
  await page.waitForLoadState('load', { timeout: 30000 }).catch(() => {});
  await page.waitForTimeout(3000);
  await needSignedIn(page);
  await (surface === 'console' ? hideConsoleChrome(page) : collapseOmniSidebar(page));
  await needSignedIn(page);
  await needNothingPrivate(page);
}

/** After a take moves to another page of the same surface: the sign-in, the hiding (the style stays; the console's
 * tour, closed once, does not come back; Omni's sidebar is collapsed again if it opened) and the text, checked again. */
export async function stillPrivate(page, surface) {
  await needSignedIn(page);
  await (surface === 'console' ? needConsoleChromeHidden(page) : collapseOmniSidebar(page));
  await needNothingPrivate(page);
}
