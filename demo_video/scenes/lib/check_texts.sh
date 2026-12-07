#!/usr/bin/env bash
# Adapted from agent-hosting-hub (demo_video/scenes/lib/check_texts.sh).
# The text check of a take: every screen kept in <take>.texts.txt (one per shot, and every screen a Claude Code session
# showed) is searched for a 12-digit number (an account ID), an account number written NNNN-NNNN-NNNN, an e-mail
# address, the shape of an AWS access key ID (AKIA, a long-term key, or ASIA, a temporary one, and 16 capitals or
# digits) and the private words: the names the console's top bar and Omni's space selector show, hidden in every take.
#   demo_video/scenes/lib/check_texts.sh <take>.texts.txt
# The private words come from DEMO_PRIVATE_WORDS (comma-separated) and the file DEMO_PRIVATE_WORDS_FILE (default
# demo_video/out/session/private-words.txt, git-ignored, one word a line); a word matches whatever its case.
# Prints one line for each line found, "<line number>: <kinds>", never the text found, and exits 1; else one line and
# exit 0.
set -euo pipefail
[ $# -eq 1 ] && [ -f "$1" ] || { echo "usage: demo_video/scenes/lib/check_texts.sh <take>.texts.txt"; exit 2; }
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
words_file="${DEMO_PRIVATE_WORDS_FILE:-$here/../../out/session/private-words.txt}"
[ -f "$words_file" ] || words_file=/dev/null
# the words reach perl through the environment and a file, not its command line (where ps would show them)
found="$(perl -CSD -e '
  my @words = grep { length } map { s/^\s+|\s+$//gr } split(/,/, $ENV{DEMO_PRIVATE_WORDS} // "");
  open(my $w, "<:encoding(UTF-8)", $ARGV[1]) or die "cannot read the private words\n";
  push @words, grep { length } map { s/^\s+|\s+$//gr } <$w>;
  my @kinds = (
    ["12-digit number", qr/(?<![0-9])[0-9]{12}(?![0-9])/],
    ["account number NNNN-NNNN-NNNN", qr/(?<![0-9])[0-9]{4}-[0-9]{4}-[0-9]{4}(?![0-9])/],
    ["e-mail address", qr/[\w.+-]+@[\w-]+(\.[\w-]+)*\.[A-Za-z]{2,}/],
    ["access key ID", qr/(AKIA|ASIA)[A-Z0-9]{16}/],
  );
  push @kinds, ["private word", qr/(?:@{[join "|", map { quotemeta } @words]})/i] if @words;
  open(my $t, "<:encoding(UTF-8)", $ARGV[0]) or die "cannot read $ARGV[0]\n";
  while (my $line = <$t>) {
    my @hit = map { $_->[0] } grep { $line =~ $_->[1] } @kinds;
    print "$.: ", join(", ", @hit), "\n" if @hit;
  }' "$1" "$words_file")"
if [ -n "$found" ]; then
  printf '%s\n' "$found"
  exit 1
fi
echo "texts: no account number, e-mail address, access key ID or private word in $(grep -c '^== ' "$1") screens"
