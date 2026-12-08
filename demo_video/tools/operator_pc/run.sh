#!/usr/bin/env bash
# The operator's terminal of the demo video: a shell in a clean clone of this repo, shown through ttyd, with Claude Code
# on Amazon Bedrock and the aws-core plugin. Run it from anywhere, as the person who records.
#   demo_video/tools/operator_pc/run.sh prepare   the operator's home (<out>/operator-pc/home) with the working copy
#                                                 ~/agent-telemetry-agentcore-omni-claude-code (demo/fix removed and
#                                                 that removal committed in the clone, uv sync run) and ~/.claude
#                                                 (settings.json, the aws-core plugin) and ~/.claude.json (Claude
#                                                 Code's first-start questions answered); does nothing when all is there
#   demo_video/tools/operator_pc/run.sh fresh     the working copy made again as prepare makes it (make_copy); its
#                                                 .demo-state.json and build/site are carried over
#   demo_video/tools/operator_pc/run.sh check     three lines: claude -p answers through Bedrock; the plugin is listed;
#                                                 prompt 1 returns a span table ("skipped: nothing deployed" when the
#                                                 working copy has no state file)
#   demo_video/tools/operator_pc/run.sh term      ttyd on 127.0.0.1:7681: a shell in the working copy, prompt "운영자 $ "
#   demo_video/tools/operator_pc/run.sh stop      stop ttyd
#   demo_video/tools/operator_pc/run.sh forget    delete <out>/operator-pc (refused while a state file is there)
# <out> is DEMO_VIDEO_OUT when set, else demo_video/out (git-ignored); made absolute, so that HOME and the trust entry
# of the working copy are the paths Claude Code sees.
# Every command in the operator's home runs with an environment made by env -i (operator_env): PATH, HOME=<the
# operator's home>, LANG, TERM, PS1 and the paths of this PC's AWS files, nothing else: no AWS key is ever passed by
# value (it would show in ttyd's command line, its log and env on screen), so run.sh stops when one is set. So neither
# the environment nor the prompt holds this PC's user name or host name, and Claude Code reads only the operator's
# ~/.claude, never the recording person's. This is no guarantee for the screen: the operator's home lies under the real
# home folder, so a full path that a program prints still holds that folder's name (the text check of record.sh notes
# such a line without failing the take; each take's text is to be read). The deploys, the state file and Claude Code's change all happen in the working copy;
# the repo itself stays as it is.
set -euo pipefail

USAGE="usage: demo_video/tools/operator_pc/run.sh prepare | fresh | check | term | stop | forget"
[ $# -eq 1 ] || { echo "$USAGE"; exit 2; }
case "$1" in
  prepare | fresh | check | term | stop | forget) ;;
  *) echo "$USAGE"; exit 2 ;;
esac

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
repo="$(cd "$here/../../.." && pwd -P)"
base="${DEMO_VIDEO_OUT:-$repo/demo_video/out}"
mkdir -p "$base"
out="$(cd "$base" && pwd -P)/operator-pc"
made="$out/copy-made"                     # written by make_copy as its last step (outside the copy: git status stays clean)
home="$out/home"
name=agent-telemetry-agentcore-omni-claude-code
copy="$home/$name"
shown_copy="~/$name"                      # how the operator's shell shows the working copy
prompt='운영자 $ '
port=7681
marketplace=claude-plugins-official
plugin="aws-core@$marketplace"
prompt_1=prompts/1-find-cause.md

# What a program printed: control characters dropped (tab and newline kept), every 12-digit number and every
# NNNN-NNNN-NNNN masked (after the controls, which could split a number), each line cut after 300 characters.
shown() {
  perl -ne 'my $u = utf8::decode($_);
    s/[\x00-\x08\x0b-\x1f\x7f-\x9f]//g;
    s/(?<![0-9])[0-9]{12}(?![0-9])/<ACCOUNT>/g;
    s/(?<![0-9])[0-9]{4}-[0-9]{4}-[0-9]{4}(?![0-9])/<ACCOUNT>/g;
    s/^(.{300}).+/$1 [cut]/;
    utf8::encode($_) if $u; print'
}

# The operator's environment, as the command prefix OP_ENV (env -i ...). PATH holds the folders of the tools the
# terminal needs (claude and the node it runs on, uv and uvx, git, aws) and the system's. AWS credentials come from
# this PC's files, passed by path only (never copied, never by value); a profile name (AWS_PROFILE) may pass. The
# demo's own settings are passed only when the calling shell has them.
operator_env() {
  local path="" tool dir var keys=()
  for var in AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN; do
    [ -z "${!var:-}" ] || keys+=("$var")
  done
  if [ "${#keys[@]}" -gt 0 ]; then
    echo "${keys[*]} set in this shell: run.sh passes no AWS key by value (ttyd's command line, its log and env on" \
      "screen would show it); the terminal uses the AWS files (AWS_SHARED_CREDENTIALS_FILE, AWS_CONFIG_FILE)." \
      "Unset them and run again"
    exit 1
  fi
  for tool in claude node uv uvx git aws; do
    dir="$(dirname "$(command -v "$tool" 2>/dev/null || echo /)")"
    case ":$path:" in *":$dir:"*) ;; *) [ "$dir" = / ] || path="${path:+$path:}$dir" ;; esac
  done
  path="$path:/usr/local/bin:/usr/bin:/bin"
  OP_ENV=(env -i "PATH=$path" "HOME=$home" LANG=C.UTF-8 TERM=xterm-256color "PS1=$prompt"
    "AWS_SHARED_CREDENTIALS_FILE=${AWS_SHARED_CREDENTIALS_FILE:-$HOME/.aws/credentials}"
    "AWS_CONFIG_FILE=${AWS_CONFIG_FILE:-$HOME/.aws/config}")
  for var in AWS_PROFILE OMNI_SPACE_ID OMNI_PROFILE_ID DEMO_REGION DEMO_MODEL_ID; do
    [ -z "${!var:-}" ] || OP_ENV+=("$var=${!var}")
  done
}
case "$1" in prepare | fresh | check | term) operator_env ;; esac

# A command in the working copy, in the operator's environment.
in_copy() { (cd "$copy" && "${OP_ENV[@]}" "$@"); }

# The folders run.sh writes: refused when one of them is a symbolic link.
refuse_links() {
  local p
  for p in "$out" "$home" "$copy"; do
    [ ! -L "$p" ] || { echo "${p#"$repo"/} is a symbolic link: run.sh does not follow it"; exit 1; }
  done
}

# The ttyd that term started: ttyd.pid names a live process whose command line is ttyd on this port (a pid reused
# after a reboot names another program, which stop must never kill).
ttyd_running() {
  local pid args
  [ -f "$out/ttyd.pid" ] || return 1
  pid="$(<"$out/ttyd.pid")"
  [[ "$pid" =~ ^[0-9]+$ ]] && [ -r "/proc/$pid/cmdline" ] || return 1
  args="$(tr '\0' ' ' <"/proc/$pid/cmdline")"
  [[ "$args" =~ ^([^ ]*/)?ttyd\  ]] && [[ "$args" == *" -p $port "* ]]
}

# Every state file under operator-pc (the working copy's, or one a failed fresh left in a carry folder), relative to
# operator-pc: something may be deployed while there is one.
state_files() {
  local f
  for f in "$copy/.demo-state.json" "$out"/carry.*/.demo-state.json; do
    if [ -f "$f" ]; then echo "${f#"$out"/}"; fi
  done
}

# The working copy, made again: a clone of the repo's current commit on a branch main, with no remote and no other
# branch; demo/fix (the reference fix, when the repo has it) removed and that removal committed in the clone only, so
# that git status is clean and a later git diff shows only Claude Code's change; then uv sync, so that the first
# command of a take prints only its own lines.
make_copy() {
  local head branch
  head="$(git -C "$repo" rev-parse HEAD)"
  rm -f "$made"
  rm -rf "$copy"
  "${OP_ENV[@]}" git clone -q --no-hardlinks "$repo" "$copy"
  in_copy git checkout -q -B main "$head"
  in_copy git remote remove origin
  for branch in $(in_copy git for-each-ref --format='%(refname:short)' refs/heads); do
    [ "$branch" = main ] || in_copy git branch -q -D "$branch"
  done
  if [ -e "$copy/demo/fix" ]; then
    in_copy git rm -r -q demo/fix
    in_copy git -c user.name=operator -c user.email=operator@example.com \
      commit -q -m "demo: the reference fix (demo/fix) is not in the operator's copy"
  fi
  in_copy uv sync --locked --quiet 2>&1 | shown
  [ -z "$(in_copy git status --porcelain)" ] || { echo "the working copy is not clean after make_copy"; exit 1; }
  : >"$made"
}

plugin_listed() { in_copy claude plugin list 2>/dev/null | grep -q "$plugin"; }

do_stop() {
  if ttyd_running; then kill "$(<"$out/ttyd.pid")" 2>/dev/null || true; fi
  rm -f "$out/ttyd.pid"
  echo "stopped: ttyd"
}

case "$1" in
  prepare)
    refuse_links
    mkdir -p "$home"
    chmod 700 "$out" "$home"
    if [ -f "$made" ] && [ -d "$copy/.git" ]; then
      echo "kept: the working copy $shown_copy"
    elif [ -f "$copy/.demo-state.json" ]; then
      echo "the working copy is not complete but holds .demo-state.json: run.sh fresh makes it again and carries it"
      exit 1
    else
      make_copy
      echo "made: the working copy $shown_copy"
    fi
    # settings.json: this folder's keys over what is there (the plugin install adds enabledPlugins)
    mkdir -p "$home/.claude"
    settings="$home/.claude/settings.json"
    [ -f "$settings" ] || echo '{}' >"$settings"
    merged="$(jq -s '.[0] * .[1]' "$settings" "$here/settings.json")"
    if [ "$merged" = "$(jq . "$settings")" ]; then
      echo "kept: ~/.claude/settings.json"
    else
      printf '%s\n' "$merged" >"$settings"
      echo "written: ~/.claude/settings.json"
    fi
    # Claude Code's first-start questions, answered the way this version records them (the theme and the security
    # notes, the offer to make the automatic mode the default, the trust of the working copy and of nothing else),
    # so that claude opens on its prompt; the other keys of the operator's own ~/.claude.json are kept
    answers="$home/.claude.json"
    [ -f "$answers" ] || install -m 600 <(echo '{}') "$answers"
    merged="$(jq --arg copy "$copy" '. * {hasCompletedOnboarding: true, hasSeenAutoDefaultNudge: true,
      projects: {($copy): {hasTrustDialogAccepted: true}}}' "$answers")"
    if [ "$merged" = "$(jq . "$answers")" ]; then
      echo "kept: ~/.claude.json"
    else
      printf '%s\n' "$merged" >"$answers"
      echo "written: ~/.claude.json (first-start questions answered)"
    fi
    if plugin_listed; then
      echo "kept: the plugin $plugin"
    else
      in_copy claude plugin marketplace list 2>&1 | grep -q "$marketplace" ||
        in_copy claude plugin marketplace add "anthropics/$marketplace" 2>&1 | shown
      in_copy claude plugin install "$plugin" 2>&1 | shown
      plugin_listed || { echo "the plugin $plugin is not listed after its install"; exit 1; }
      echo "installed: the plugin $plugin"
    fi
    ;;

  fresh)
    refuse_links
    ! ttyd_running || { echo "ttyd is running in the working copy: run.sh stop first"; exit 1; }
    mkdir -p "$home"
    chmod 700 "$out" "$home"
    for old in "$out"/carry.*; do
      [ ! -e "$old" ] || { echo "operator-pc/${old##*/} is left from a fresh that failed: move its files back into" \
        "the working copy (.demo-state.json, site as build/site) or remove it, then run.sh fresh"; exit 1; }
    done
    # set aside while the copy is made again; kept (and named) if that fails, removed when empty
    carry="$(mktemp -d "$out/carry.XXXXXX")"
    trap 'if [ -n "$(ls -A "$carry" 2>/dev/null)" ]; then echo "kept aside: operator-pc/${carry##*/}";
      else rmdir "$carry" 2>/dev/null || true; fi' EXIT
    [ ! -e "$copy/.demo-state.json" ] || mv "$copy/.demo-state.json" "$carry/"
    [ ! -e "$copy/build/site" ] || mv "$copy/build/site" "$carry/site"
    make_copy
    [ ! -e "$carry/.demo-state.json" ] || mv "$carry/.demo-state.json" "$copy/"
    if [ -e "$carry/site" ]; then mkdir -p "$copy/build" && mv "$carry/site" "$copy/build/site"; fi
    echo "made again: the working copy $shown_copy (.demo-state.json and build/site carried over when there)"
    ;;

  check)
    [ -d "$copy/.git" ] || { echo "no working copy: run.sh prepare first"; exit 1; }
    failed=0
    model="$(jq -r '.env.ANTHROPIC_MODEL' "$here/settings.json")"
    if answer="$(in_copy timeout 180 claude -p "Answer with the single word: ready" </dev/null 2>&1)" &&
       grep -qi ready <<<"$answer"; then
      echo "ok: claude -p answers through Amazon Bedrock ($model)"
    else
      echo "failed: claude -p did not answer ready: $(tail -n 3 <<<"$answer" | tr '\n' ' ' | shown)"
      failed=1
    fi
    listed="$(in_copy claude plugin list 2>&1 | shown)" || true
    if grep -q "$plugin" <<<"$listed"; then
      version="$(grep -A3 "$plugin" <<<"$listed" | sed -nE 's/.*[Vv]ersion:? *([0-9][^ ]*).*/\1/p' | head -n 1)"
      echo "ok: the plugin $plugin ${version:+$version }is listed"
    else
      echo "failed: the plugin $plugin is not listed: run.sh prepare"
      failed=1
    fi
    aside="$(state_files | grep '^carry\.' || true)"
    if [ -n "$aside" ]; then
      echo "failed: the state file is in operator-pc/${aside%%$'\n'*}, left aside by a fresh that failed: move it back"
      failed=1
    elif [ ! -f "$copy/.demo-state.json" ]; then
      echo "skipped: nothing deployed"
    elif [ ! -f "$copy/$prompt_1" ]; then
      echo "failed: a state file but no $prompt_1 in the working copy (prompts/ arrives with the agents' merge)"
      failed=1
    else
      # the answer kept masked for a look: <out>/operator-pc/check-prompt-1.txt
      status=0
      answer="$(in_copy timeout 600 claude -p "$(<"$copy/$prompt_1")" </dev/null 2>&1)" || status=$?
      shown <<<"$answer" >"$out/check-prompt-1.txt"
      rows="$(grep -cE '^[[:space:]]*\|.*\|[[:space:]]*$' <<<"$answer" || true)"
      if [ "$status" -eq 0 ] && grep -qE '^[[:space:]]*\|?[[:space:]]*:?-{3,}' <<<"$answer" && [ "$rows" -ge 3 ]; then
        echo "ok: prompt 1 returns a span table ($((rows - 2)) rows)"
      else
        echo "failed: prompt 1 returned no span table (exit $status; the answer, masked: operator-pc/check-prompt-1.txt)"
        failed=1
      fi
    fi
    [ "$failed" -eq 0 ] || exit 1
    ;;

  term)
    refuse_links
    [ -d "$copy/.git" ] || { echo "no working copy: run.sh prepare first"; exit 1; }
    if ttyd_running; then
      echo "ttyd is running: http://127.0.0.1:$port"
      exit 0
    fi
    if ss -Hltn "sport = :$port" | grep -q .; then
      echo "port $port is taken by a program run.sh did not start: nothing is started"
      exit 1
    fi
    # Loopback only (-i lo); only pages served by ttyd itself may open the terminal (-O); a fixed tab title (ttyd's
    # own names the host). ttyd 1.7 and later serve a read-only terminal unless -W; 1.6 has no -W and writes anyway.
    writable=()
    ! ttyd --help 2>&1 | grep -qE -- '^ +-W,' || writable=(-W)
    nohup ttyd -i lo -p "$port" "${writable[@]}" -O -t titleFixed=operator -t disableLeaveAlert=true -w "$copy" \
      "${OP_ENV[@]}" bash --noprofile --norc -i >"$out/ttyd.log" 2>&1 &
    echo $! >"$out/ttyd.pid"
    for _ in $(seq 1 20); do
      curl -fsS -o /dev/null "http://127.0.0.1:$port/" 2>/dev/null && break
      sleep 0.5
    done
    ttyd_running || { echo "ttyd did not start (see operator-pc/ttyd.log)"; rm -f "$out/ttyd.pid"; exit 1; }
    echo "ttyd: http://127.0.0.1:$port (this PC only), a shell in $shown_copy"
    ;;

  stop)
    refuse_links
    do_stop
    ;;

  forget)
    refuse_links
    held="$(state_files)"
    if [ -n "$held" ]; then
      echo "operator-pc holds a state file (something may be deployed): ${held//$'\n'/, }. Run destroy in the" \
        "working copy first (it deletes the state file; move a carried one back first), then run.sh forget"
      exit 1
    fi
    do_stop
    rm -rf "$out"
    echo "deleted: operator-pc"
    ;;
esac
