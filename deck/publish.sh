#!/usr/bin/env bash
# Publish the web deck (deck/web) on S3 + CloudFront with the deck-web skill's deploy script, and upload the video files
# from deck/web/video/ to the same bucket. The output is masked: the bucket name holds the account number.
#
# usage: DECK_WEB=<deck-web skill folder> bash deck/publish.sh
# The first run creates the bucket and the CloudFront distribution (a public address); later runs upload and invalidate.
set -euo pipefail
if [ -z "${DECK_WEB:-}" ]; then
  echo "DECK_WEB is not set: point it at the deck-web skill folder (DECK_WEB=... bash deck/publish.sh)" >&2
  exit 2
fi
SITE=agenttelemetry-deck
REGION=us-west-2
cd "$(dirname "$0")/.."

bash "$DECK_WEB/scripts/deploy-s3-cloudfront.sh" "$SITE" deck/web "$REGION" 2>&1 | sed -E 's/[0-9]{12}/<ACCOUNT>/g'

shopt -s nullglob
videos=(deck/web/video/*)
if [ ${#videos[@]} -gt 0 ]; then
  BUCKET="$SITE-$(aws sts get-caller-identity --query Account --output text)"      # never printed
  for f in "${videos[@]}"; do
    case "$f" in
      *.mp4) type=video/mp4 ;;
      *.vtt) type=text/vtt ;;
      *) continue ;;
    esac
    aws s3 cp "$f" "s3://$BUCKET/video/$(basename "$f")" --content-type "$type" --region "$REGION" --only-show-errors 2>&1 \
      | sed -E 's/[0-9]{12}/<ACCOUNT>/g'
    echo "uploaded video/$(basename "$f")"
  done
fi
