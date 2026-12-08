#!/usr/bin/env bash
# Publish the web deck (deck/web) on S3 + CloudFront with the deck-web skill's deploy script, and upload the video files
# from deck/web/video/ to the same bucket. The output is masked: the bucket name holds the account number.
#
# usage: DECK_WEB=<deck-web skill folder> bash deck/publish.sh
# The first run creates the bucket and the CloudFront distribution (a public address); later runs upload and invalidate.
set -euo pipefail
if [ -z "${DECK_WEB:-}" ] || [ ! -d "$DECK_WEB" ]; then
  echo "DECK_WEB is not set or not a folder: point it at the deck-web skill folder (DECK_WEB=... bash deck/publish.sh)" >&2
  exit 2
fi
DECK_WEB=$(cd "$DECK_WEB" && pwd)      # absolute before the cd below, so a relative path still works
SITE=agenttelemetry-deck
REGION=us-west-2
cd "$(dirname "$0")/.."

publish() {
  bash "$DECK_WEB/scripts/deploy-s3-cloudfront.sh" "$SITE" deck/web "$REGION"

  shopt -s nullglob
  videos=(deck/web/video/*)
  mp4s=(deck/web/video/*.mp4)
  if grep -q '<video' deck/web/index.html && [ ${#mp4s[@]} -eq 0 ]; then
    echo "warning: slide 3 plays video/*.mp4 but deck/web/video/ holds no .mp4: the published player has no file (see deck/README.md)"
  fi
  if [ ${#videos[@]} -gt 0 ]; then
    BUCKET="$SITE-$(aws sts get-caller-identity --query Account --output text)"
    for f in "${videos[@]}"; do
      case "$f" in
        *.mp4) type=video/mp4 ;;
        *.vtt) type=text/vtt ;;
        *) continue ;;
      esac
      aws s3 cp "$f" "s3://$BUCKET/video/$(basename "$f")" --content-type "$type" --region "$REGION" --only-show-errors
      echo "uploaded video/$(basename "$f")"
    done
    # The deploy script invalidated /* before these uploads: invalidate the videos again so a rebuilt video is not served from the cache.
    DIST=$(aws cloudfront list-distributions --output text \
      --query "DistributionList.Items[?Origins.Items[0].DomainName=='$BUCKET.s3.$REGION.amazonaws.com'].Id | [0]")
    aws cloudfront create-invalidation --distribution-id "$DIST" --paths "/video/*" --query Invalidation.Id --output text
  fi
}

# Everything publish prints, stdout and stderr (an AWS error names the caller's ARN), passes through sed before it is shown.
# pipefail gives the script publish's exit status; the pipeline ends before the script does, so no line comes late.
publish 2>&1 | sed -E 's/[0-9]{12}/<ACCOUNT>/g'
