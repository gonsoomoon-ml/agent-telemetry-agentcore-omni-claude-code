#!/usr/bin/env bash
# Adapted from agent-hosting-hub (demo_video/scenes/record.sh).
# Record one take of the demo video with the video plugin's record_demo.mjs.
#   demo_video/scenes/record.sh <take> [max seconds] [--lang ko]
# <take> is a folder of demo_video/scenes/ with a storyboard.mjs. The storyboard names the surfaces it films in one
# line, `export const surfaces = ['shell'];`: shell (the operator's terminal, ttyd on 127.0.0.1:7681), console (the AWS
# console in us-west-2) and omni (CloudWatch Omni, its host given only in OMNI_HOST). The shell must answer; console and
# omni need the saved sign-in session demo_video/out/session/state.json, for the console written less than 50 minutes
# ago, and at least one private word (the names lib/private.mjs hides: DEMO_PRIVATE_WORDS, comma-separated, or the
# file DEMO_PRIVATE_WORDS_FILE, default demo_video/out/session/private-words.txt, mode 600, one word a line), so that
# the text check can tell when the hiding failed; the words file also holds the account number (a line of 12 digits,
# and its NNNN-NNNN-NNNN form). The recorder opens the first surface the storyboard names (for omni a placeholder URL:
# the storyboard opens the session's own Omni origin, and no host reaches the camlog).
# The recorder films into a run folder of its own, demo_video/out/raw/<take>.run.XXXXXX (it names its video only at the
# end); its named files then move to demo_video/out/raw/<take>.webm with its camlog (<take>.camlog.json), the text of
# the screen at each shot and of every screen a Claude Code session showed (<take>.texts.txt) and the recorder's text
# of every frame it kept (<take>.frametext.txt), and the run folder goes, with anything unnamed a stopped or killed
# recorder left in it; a take recorded before is moved to demo_video/out/raw/old/ first. What the recorder prints and
# its camlog are masked: the Omni hosts, 12-digit numbers, NNNN-NNNN-NNNN and the private words (a camlog that cannot
# be masked is deleted, and the take fails). The words file must have mode 600. Then this
# prints the shots, the notes and any shot whose selector matched nothing, and looks for an account number, an e-mail
# address, an access key ID or a private word in both text files (lib/check_texts.sh, which prints only the line
# numbers and kinds; it looks for the host's name too); a console or omni take without texts.txt, and any take without
# frametext.txt, fails. Exit 0 when the storyboard ended well, nothing was missing and nothing was found; else 1. A
# console or omni take that fails keeps no video, no error picture and no text file (they may show a sign-in page with
# the account number; the check's findings are printed first), and neither does a take of any surface whose text check
# failed; a shell take that fails for another reason keeps its files (the storyboard is mended with them).
# Every file of an earlier run of the take is moved to raw/old/ before the recorder starts. On every exit, an interrupt
# or a kill (SIGINT, SIGTERM, SIGHUP) included, the run folder is removed.
# Everything it reads and writes under demo_video/out/ (raw/, session/) is under DEMO_VIDEO_OUT when that is set
# (the tests point it at a temporary folder); the messages name the default paths.
# Needs DEMO_VIDEO_PLUGIN (the plugin's scripts folder) and PLAYWRIGHT_ROOT (a folder with node_modules/playwright).
set -euo pipefail

USAGE="usage: demo_video/scenes/record.sh <take> [max seconds] [--lang ko]"
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
repo="$(cd "$here/../.." && pwd)"
take="" max="" lang=ko
while [ $# -gt 0 ]; do
  case "$1" in
    --lang) [ $# -ge 2 ] || { echo "$USAGE"; exit 2; }; lang="$2"; shift 2 ;;
    *) if [ -z "$take" ]; then take="$1"; elif [ -z "$max" ] && [[ "$1" =~ ^[0-9]+$ ]]; then max="$1"; else
         echo "$USAGE"; exit 2; fi; shift ;;
  esac
done
max="${max:-150}"
[ -n "$take" ] || { echo "$USAGE"; exit 2; }
[[ "$take" =~ ^[0-9]{2}-[a-z][a-z-]*$ ]] && [ -f "$here/$take/storyboard.mjs" ] ||
  { echo "no take '$take' (a folder of demo_video/scenes/ with a storyboard.mjs)"; exit 2; }
[[ "$lang" =~ ^[a-z]{2}$ ]] || { echo "$USAGE"; exit 2; }
plugin="${DEMO_VIDEO_PLUGIN:-}"
[ -n "$plugin" ] && [ -f "$plugin/record_demo.mjs" ] || {
  echo "DEMO_VIDEO_PLUGIN must name the scripts folder of the demo-video plugin (record_demo.mjs, term.mjs):" \
       "https://github.com/gonsoomoon-ml/claude-extensions/tree/main/plugins/demo-video"; exit 2; }
[ -n "${PLAYWRIGHT_ROOT:-}" ] && [ -d "$PLAYWRIGHT_ROOT/node_modules/playwright" ] || {
  echo "PLAYWRIGHT_ROOT must name a folder with node_modules/playwright"; exit 2; }

# the surfaces the storyboard films: the shell answers; the console and Omni have a saved sign-in session
line="$(grep -E "^export const surfaces = \[[^]]*\];$" "$here/$take/storyboard.mjs" || true)"
read -r -a surfaces <<<"$(printf '%s' "$line" | sed -E "s/^[^[]*\[//; s/\].*$//; s/[',]/ /g")"
[ ${#surfaces[@]} -gt 0 ] || { echo "$take/storyboard.mjs names no surface (export const surfaces = [...];)"; exit 2; }
out="${DEMO_VIDEO_OUT:-$repo/demo_video/out}"
export DEMO_VIDEO_OUT="$out"   # the storyboard's session and words, and check_texts.sh, read the same folder
session="$out/session/state.json"
again="run demo_video/tools/console_login.py and demo_video/tools/omni_session.mjs again"
words_file="${DEMO_PRIVATE_WORDS_FILE:-$out/session/private-words.txt}"
declare -A url=([shell]=http://127.0.0.1:7681 [console]=https://us-west-2.console.aws.amazon.com)
for s in "${surfaces[@]}"; do
  case "$s" in
    shell)
      curl -fsS -m 5 -o /dev/null "${url[shell]}/" 2>/dev/null || {
        echo "the surface 'shell' does not answer on ${url[shell]}: start it with demo_video/tools/operator_pc/run.sh term"
        exit 1; } ;;
    console|omni)
      if [ -z "$(printf '%s' "${DEMO_PRIVATE_WORDS:-}" | tr -d ', \t')" ] &&
         ! { [ -f "$words_file" ] && grep -q '[^[:space:]]' "$words_file"; }; then
        echo "the surface '$s' is not filmed with no private word: write the names the console's top bar and Omni's" \
             "space selector show, one a line, to demo_video/out/session/private-words.txt (mode 600)"; exit 1
      fi
      grep -qxE '[0-9]{12}' "$words_file" 2>/dev/null || {
        echo "the surface '$s' is not filmed: the private words file has no line with the account number (12 digits);" \
             "add it, and its NNNN-NNNN-NNNN form, to demo_video/out/session/private-words.txt (mode 600)"; exit 1; }
      [ "$(stat -c %a "$words_file")" = 600 ] || {
        echo "the surface '$s' is not filmed: the private words file must have mode 600 (only its owner reads it):" \
             "chmod 600 demo_video/out/session/private-words.txt"; exit 1; }
      [ -f "$session" ] || {
        echo "the surface '$s' needs the saved sign-in session (demo_video/out/session/state.json): $again"; exit 1; }
      if [ "$s" = console ] && [ -z "$(find "$session" -mmin -50)" ]; then
        echo "the console's sign-in session is older than 50 minutes: $again"; exit 1
      fi
      if [ "$s" = omni ]; then
        [ -n "${OMNI_HOST:-}" ] || { echo "OMNI_HOST must name the CloudWatch Omni host for the surface 'omni'"; exit 2; }
        # the recorder only writes --url into the camlog (the storyboard opens the session's own Omni origin): a
        # placeholder, so the host is in no file
        url[omni]=https://omni.invalid
      fi ;;
    *) echo "$take/storyboard.mjs names an unknown surface '$s' (shell, console, omni)"; exit 2 ;;
  esac
done
private=false
for s in "${surfaces[@]}"; do [ "$s" = shell ] || private=true; done

raw="$out/raw"
mkdir -p "$raw"
# every file of an earlier run of this take goes aside first, whether or not it left a video: a check of this run
# looks only at files this run wrote
EXTS="webm camlog.json texts.txt frametext.txt error.png"
earlier=false
for ext in $EXTS; do [ -e "$raw/$take.$ext" ] && earlier=true; done
if $earlier; then
  mkdir -p "$raw/old"
  stamp="$(date -u +%Y%m%dT%H%M%SZ)"
  for ext in $EXTS; do
    [ -e "$raw/$take.$ext" ] && mv "$raw/$take.$ext" "$raw/old/$take-$stamp.$ext"
  done
  echo "the take recorded before is in demo_video/out/raw/old/ ($take-$stamp.*)"
fi

# One mask for what the recorder prints and for the camlog it writes (which logs every page it loads): the Omni hosts
# (OMNI_HOST and the endpoint the saved session signed in to), 12-digit numbers, NNNN-NNNN-NNNN and the private words.
hosts="$(printf '%s' "${OMNI_HOST:-}" | sed -E 's#^[a-z]+://##; s#/.*$##')"
[ ! -f "$session" ] || hosts="$hosts $(jq -r '.omni // empty' "$session" | sed -E 's#^[a-z]+://##; s#/.*$##')"
mask() {
  DEMO_MASK_HOSTS="$hosts" DEMO_MASK_WORDS_FILE="$words_file" perl -pe 'BEGIN {
      @h = grep { length } split " ", $ENV{DEMO_MASK_HOSTS};
      @w = grep { length } map { s/^\s+|\s+$//gr } split /,/, ($ENV{DEMO_PRIVATE_WORDS} // "");
      if (open my $f, "<", $ENV{DEMO_MASK_WORDS_FILE}) { push @w, grep { length } map { s/^\s+|\s+$//gr } <$f> }
      @w = sort { length $b <=> length $a } @w }
    for my $h (@h) { s/\Q$h\E/<omni>/gi }
    for my $w (@w) { s/\Q$w\E/<private>/gi }
    s/(?<![0-9])[0-9]{12}(?![0-9])/<12 digits>/g; s/(?<![0-9])[0-9]{4}-[0-9]{4}-[0-9]{4}(?![0-9])/<account>/g'
}
# A console or Omni take that does not end well may have filmed a sign-in page (Omni's shows the account number):
# on every exit from here with a status other than 0 (a jq or any other failure included), what holds the screen's
# content goes: the video, the error picture and the two text files (the check has printed its findings, kinds only,
# before). The same for a take of any surface whose text check failed (text_failed): its screens showed something
# private. The camlog stays: it is masked.
text_failed=false
run=""
forget_failed_take() {
  local rc=$?
  [ -z "$run" ] || rm -rf "$run"                  # what a stopped or killed recorder left: unnamed, never kept
  if [ "$rc" -ne 0 ] && { $private || $text_failed; }; then
    for ext in webm error.png texts.txt frametext.txt; do
      if [ -e "$raw/$take.$ext" ]; then
        rm -f "$raw/$take.$ext"
        if $private; then echo "deleted $take.$ext: a failed console or Omni take is not kept"
        else echo "deleted $take.$ext: a take that failed its text check is not kept"; fi
      fi
    done
  fi
  return "$rc"
}
trap forget_failed_take EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
trap 'exit 129' HUP
run="$(mktemp -d "$raw/$take.run.XXXXXX")"
status=0
node "$plugin/record_demo.mjs" --url "${url[${surfaces[0]}]}" --storyboard "$here/$take/storyboard.mjs" --name "$take" \
  --out "$run" --max-seconds "$max" --playwright-root "$PLAYWRIGHT_ROOT" --lang "$lang" 2>&1 | mask || status=$?

# the camlog masked in the run folder (a camlog that cannot be masked goes, and the take fails), then the take's named
# files into raw/ and the run folder away
if [ -f "$run/$take.camlog.json" ]; then
  if mask <"$run/$take.camlog.json" >"$run/$take.camlog.masked"; then
    mv "$run/$take.camlog.masked" "$run/$take.camlog.json"
  else
    rm -f "$run/$take.camlog.json" "$run/$take.camlog.masked"
    echo "the camlog could not be masked: deleted, and the take fails"; exit 1
  fi
fi
for ext in $EXTS; do
  [ ! -e "$run/$take.$ext" ] || mv "$run/$take.$ext" "$raw/$take.$ext"
done
rm -rf "$run"; run=""

camlog="$raw/$take.camlog.json"
if [ -f "$camlog" ]; then
  if summary="$(jq -r '"\(.duration_s | floor) s, ok \(.ok), page errors \(.errors | length)"' "$camlog")" &&
     shots="$(jq -r '.log[] | if .kind == "shot" then "\(.t)\tshot \(.key)\(if .label then "\t" + .label else "" end)\(if .missing then "\tMISSING: the selector matched nothing" else "" end)"
                     else "\(.t)\t\(.kind)\(if .message then "\t" + .message else "" end)" end' "$camlog")" &&
     missing="$(jq -r '[.log[] | select(.missing) | .key] | join(" ")' "$camlog")" &&
     ok="$(jq -r .ok "$camlog")"; then
    echo "== $take: $summary"
    [ -z "$shots" ] || printf '%s\n' "$shots"
    [ -z "$missing" ] || { echo "missing: $missing"; status=1; }
    [ "$ok" = true ] || status=1
  else
    echo "the camlog cannot be read: the recorder did not finish well"; status=1
  fi
else
  echo "no camlog: the recorder did not finish"; status=1
fi
# the text check: the storyboard's texts (one per shot and every Claude Code screen) and the recorder's frame text;
# a console or Omni take needs both; every take needs the frame text (the recorder always writes it)
for kind in texts frametext; do
  f="$raw/$take.$kind.txt"
  if [ -f "$f" ]; then "$here/lib/check_texts.sh" "$f" || { status=1; text_failed=true; }
  elif [ "$kind" = frametext ]; then echo "no $take.$kind.txt: a take is not checked without it"; status=1
  elif $private; then echo "no $take.$kind.txt: a console or Omni take is not checked without it"; status=1
  fi
done
exit "$status"   # forget_failed_take runs on the way out
