#!/usr/bin/env bash
# Automates the live part of the demo (validation walkthrough steps 2-6):
# change -> branch -> PR -> preview URL -> compare with main -> close PR -> auto cleanup.
#
# Prereqs: repo pushed to GitHub, `gh` logged in, AWS creds available, main already deployed.
#   AWS_PROFILE=demo ./scripts/demo.sh
set -euo pipefail
cd "$(dirname "$0")/.."

REGION="${AWS_REGION:-eu-north-1}"
BRANCH="demo/change-$(date +%H%M%S)"
STAMP="$(date '+%H:%M:%S')"
say() { printf '\n\033[1;36m== %s\033[0m\n' "$*"; }
cf_url() { aws cloudformation describe-stacks --region "$REGION" --stack-name "$1" \
           --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text; }

say "1. The already-deployed main app"
MAIN_URL=$(cf_url pulse-demo); echo "$MAIN_URL"
curl -s "${MAIN_URL}api/health"; echo

say "2. Make a small, visible change on a new branch ($BRANCH)"
git checkout -q -b "$BRANCH"
sed -i.bak -E "s|^TAGLINE = .*|TAGLINE = \"Hello from a preview environment! Changed at $STAMP.\"|" src/pulse/branding.py
rm -f src/pulse/branding.py.bak
git commit -qam "demo: change tagline ($STAMP)"
git push -q -u origin "$BRANCH"

say "3. Open a pull request"
PR_URL=$(gh pr create --fill --base main --head "$BRANCH")
PR=$(basename "$PR_URL"); echo "$PR_URL"

say "4. Waiting for the bot comment with the preview link (usually 4-7 min)"
PREVIEW=""
for i in $(seq 1 60); do
  PREVIEW=$(gh pr view "$PR" --json comments \
    --jq '[.comments[].body | select(contains("ephemeral-env")) | capture("(?<u>https://[^ |]+)").u][0] // empty' || true)
  [ -n "$PREVIEW" ] && break; sleep 10
done
[ -n "$PREVIEW" ] || { echo "No preview comment appeared; check the Actions tab."; exit 1; }
echo "Preview: $PREVIEW"

say "5. Preview shows the change; main is untouched"
echo "preview tagline:"; curl -s "$PREVIEW" | grep -o 'class="tag">[^<]*' || true
echo "main tagline:";    curl -s "$MAIN_URL" | grep -o 'class="tag">[^<]*' || true
echo "preview env:"; curl -s "${PREVIEW}api/health"; echo
echo "main env:   "; curl -s "${MAIN_URL}api/health"; echo

read -r -p $'\nPress Enter to close the PR and watch the preview get cleaned up... '
say "6. Close the PR -> preview stack should be deleted"
gh pr close "$PR" --delete-branch
STACK="preview-pr-$PR"
for i in $(seq 1 60); do
  if ! aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" >/dev/null 2>&1; then
    echo "Stack $STACK is gone. Cleanup confirmed."; break
  fi
  echo "  ...still deleting"; sleep 10
done
git checkout -q main
