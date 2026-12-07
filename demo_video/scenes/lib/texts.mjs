// Adapted from agent-hosting-hub (demo_video/scenes/lib/texts.mjs).
// Every text a take types or waits for, by language (record.sh passes --lang; only ko is recorded). An English
// version needs new takes only where these texts show on the frame. The requests to Claude Code are the repository's
// prompts/ files.
export const TEXTS = {
  ko: {
    // the operator's terminal prints this prompt (its PS1, set by demo_video/tools/operator_pc/run.sh)
    prompt: '운영자 $',
  },
};

/** The texts of the take's language (the storyboard's --lang option, ko when absent). */
export function texts(option) {
  const lang = option('--lang', 'ko');
  const t = TEXTS[lang];
  if (!t) throw new Error(`no texts for the language '${lang}' (there are: ${Object.keys(TEXTS).join(', ')})`);
  return t;
}
