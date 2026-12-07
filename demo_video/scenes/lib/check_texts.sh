#!/usr/bin/env bash
# Adapted from agent-hosting-hub (demo_video/scenes/lib/check_texts.sh).
# The text check of a take: every screen kept in <take>.texts.txt (one per shot, and every screen a Claude Code session
# showed) is searched for a 12-digit number (an account ID), an account number written NNNN-NNNN-NNNN, an e-mail
# address, the shape of an AWS access key ID (AKIA, a long-term key, or ASIA, a temporary one, and 16 capitals or
# digits), the name of the host that runs the check (`hostname`, only when it has 4 or more characters; whatever its
# case) and the private words: the names the console's top bar and Omni's space selector show, hidden in every take.
#   demo_video/scenes/lib/check_texts.sh <take>.texts.txt
# The 12-digit rule skips a digit run inside a trace or span ID: a lowercase hex token of 16 or more characters with
# at least one letter a-f (Omni shows W3C trace IDs, 32 hex, and span IDs, 16 hex; an X-Ray ID 1-<8 hex>-<24 hex> is
# skipped through its 24-hex part). The account number itself is a private word, in both of its forms, so it is
# found inside such a token too; every other rule runs on the whole line.
# The private words come from DEMO_PRIVATE_WORDS (comma-separated) and the file DEMO_PRIVATE_WORDS_FILE (default
# demo_video/out/session/private-words.txt, or under DEMO_VIDEO_OUT when set; git-ignored, one word a line); a word matches whatever its case.
# The home folder path of the user who runs the check ($HOME and its real path; nothing when it is empty or /) is not
# a failure: a line that shows it is counted, and one line "note: <n> line(s) show the home folder path" says so (a
# home folder is not always a person's name; one that is goes in the private words, and fails). The host name and the
# paths reach perl through the environment, like the private words, and are never printed.
# Prints one line for each line found, "<line number>: <kinds>", never the text found, and exits 1; else one line and
# exit 0. The note line, when there is one, comes before the last line.
set -euo pipefail
[ $# -eq 1 ] && [ -f "$1" ] || { echo "usage: demo_video/scenes/lib/check_texts.sh <take>.texts.txt"; exit 2; }
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
words_file="${DEMO_PRIVATE_WORDS_FILE:-${DEMO_VIDEO_OUT:-$here/../../out}/session/private-words.txt}"
[ -f "$words_file" ] || words_file=/dev/null
host_name="$(hostname 2>/dev/null || true)"
[ "${#host_name}" -ge 4 ] || host_name=""
home_paths=""
for h in "${HOME:-}" "$(cd "${HOME:-/}" 2>/dev/null && pwd -P || true)"; do
  { [ -z "$h" ] || [ "$h" = / ]; } || home_paths="$home_paths$h"$'\n'
done
# the words reach perl through the environment and a file, not its command line (where ps would show them)
result="$(DEMO_HOST_NAME="$host_name" DEMO_HOME_PATHS="$home_paths" perl -CSD -e '
  my @words = grep { length } map { s/^\s+|\s+$//gr } split(/,/, $ENV{DEMO_PRIVATE_WORDS} // "");
  open(my $w, "<:encoding(UTF-8)", $ARGV[1]) or die "cannot read the private words\n";
  push @words, grep { length } map { s/^\s+|\s+$//gr } <$w>;
  my @kinds = (
    ["12-digit number", qr/(?<![0-9])[0-9]{12}(?![0-9])/],
    ["account number NNNN-NNNN-NNNN", qr/(?<![0-9])[0-9]{4}-[0-9]{4}-[0-9]{4}(?![0-9])/],
    ["e-mail address", qr/[\w.+-]+@[\w-]+(\.[\w-]+)*\.[A-Za-z]{2,}/],
    ["access key ID", qr/(AKIA|ASIA)[A-Z0-9]{16}/],
  );
  my $hex = qr/(?<![0-9A-Za-z])(?=[0-9a-f]*[a-f])[0-9a-f]{16,}(?![0-9A-Za-z])/;
  my $host = $ENV{DEMO_HOST_NAME} // "";
  push @kinds, ["host name", qr/\Q$host\E/i] if length $host;
  my @homes = grep { length } split /\n/, $ENV{DEMO_HOME_PATHS} // "";
  my $home = @homes ? qr/(?:@{[join "|", map { quotemeta } @homes]})/ : undef;
  my $at_home = 0;
  push @kinds, ["private word", qr/(?:@{[join "|", map { quotemeta } @words]})/i] if @words;
  open(my $t, "<:encoding(UTF-8)", $ARGV[0]) or die "cannot read $ARGV[0]\n";
  while (my $line = <$t>) {
    (my $bare = $line) =~ s/$hex/ /g;   # the line without its trace and span IDs, for the 12-digit rule only
    my @hit = map { $_->[0] } grep { ($_->[0] eq "12-digit number" ? $bare : $line) =~ $_->[1] } @kinds;
    print "$.: ", join(", ", @hit), "\n" if @hit;
    $at_home++ if $home && $line =~ $home;
  }
  print "note: $at_home line(s) show the home folder path\n" if $at_home;' "$1" "$words_file")"
found="$(printf '%s\n' "$result" | grep -v '^note: ' || true)"
note="$(printf '%s\n' "$result" | grep '^note: ' || true)"
if [ -n "$found" ]; then
  printf '%s\n' "$found"
  [ -z "$note" ] || printf '%s\n' "$note"
  exit 1
fi
[ -z "$note" ] || printf '%s\n' "$note"
echo "texts: no account number, e-mail address, access key ID, host name or private word in $(grep -c '^== ' "$1") screens"
