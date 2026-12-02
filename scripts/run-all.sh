#!/usr/bin/env bash
# One command: logins -> AWS account bootstrap -> push to GitHub -> GitHub Actions builds the image and
# deploys Pulse on AWS Lambda -> (optional) point the portal menu at it.
# No Docker, SAM or Python needed on this laptop: the build runs in GitHub Actions.
#
# Run from Git Bash:   ./scripts/run-all.sh
# Then the live demo:  ./scripts/demo.sh
set -euo pipefail
cd "$(dirname "$0")/.."

GH_OWNER="${GH_OWNER:-tsridhargit}"
GH_REPO="${GH_REPO:-EpheE2E}"
export AWS_PROFILE="${AWS_PROFILE:-turas}"
export AWS_REGION="${AWS_REGION:-eu-north-1}" AWS_DEFAULT_REGION="${AWS_REGION:-eu-north-1}"
EC2_IP="${EC2_IP:-52.23.223.23}"
STACK="pulse-demo"
step() { printf '\n\033[1;36m=== %s\033[0m\n' "$*"; }
die()  { printf '\033[1;31mERROR: %s\033[0m\n' "$*" >&2; exit 1; }

step "0. Preflight"
for c in aws gh git curl; do command -v "$c" >/dev/null || die "'$c' not found on PATH"; done
for f in .github/workflows/ephemeral_env.yml .github/workflows/deploy_main.yml .devcontainer/devcontainer.json; do
  [ -f "$f" ] || die "$f is missing. Copy the workflow files into place first."
done
grep -q "amazon-ecr-login" .github/workflows/deploy_main.yml .github/workflows/ephemeral_env.yml \
  || die "The workflow files are the OLD (old version. Replace them with the new ones I sent (Lambda version)."

step "1. GitHub login"
gh auth status >/dev/null 2>&1 || gh auth login
gh repo view "$GH_OWNER/$GH_REPO" >/dev/null 2>&1 || die "Cannot see $GH_OWNER/$GH_REPO with this gh login"

step "2. AWS SSO login (profile: $AWS_PROFILE)"
aws sts get-caller-identity >/dev/null 2>&1 || aws sso login --profile "$AWS_PROFILE"
aws sts get-caller-identity --query '[Account,Arn]' --output text

step "3. One-time bootstrap (OIDC deploy role, ECR repository, GitHub repo variables)"
SET_GH_VARS=1 ./scripts/bootstrap.sh "$GH_OWNER" "$GH_REPO"

step "4. Clear any failed earlier attempt of $STACK"
STATUS=$(aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].StackStatus' --output text 2>/dev/null || true)
echo "current status: ${STATUS:-none}"
if [ "$STATUS" = "ROLLBACK_COMPLETE" ] || [ "$STATUS" = "ROLLBACK_FAILED" ] || [ "$STATUS" = "DELETE_FAILED" ]; then
  aws cloudformation delete-stack --stack-name "$STACK"
  aws cloudformation wait stack-delete-complete --stack-name "$STACK"
  echo "deleted failed stack"
fi

step "5. Push to GitHub (main)"
[ -d .git ] || git init -b main
git remote get-url origin >/dev/null 2>&1 || git remote add origin "https://github.com/$GH_OWNER/$GH_REPO.git"
git add -A && { git diff --cached --quiet || git commit -m "Pulse ephemeral environments demo (Lambda)"; }
git branch -M main
git push -u origin main || die "Push failed (repo may already have commits). Run: git pull --rebase origin main --allow-unrelated-histories, then re-run."

step "6. GitHub Actions: build image + deploy to Lambda (about 5-8 minutes)"
SHA=$(git rev-parse HEAD); RUN=""
for _ in $(seq 1 12); do
  RUN=$(gh run list --repo "$GH_OWNER/$GH_REPO" --workflow deploy_main.yml --branch main \
        --json databaseId,headSha --jq ".[] | select(.headSha==\"$SHA\") | .databaseId" | head -1)
  [ -n "$RUN" ] && break; sleep 5
done
if [ -z "$RUN" ]; then   # nothing new was pushed, so trigger it by hand
  gh workflow run deploy_main.yml --repo "$GH_OWNER/$GH_REPO" --ref main; sleep 10
  RUN=$(gh run list --repo "$GH_OWNER/$GH_REPO" --workflow deploy_main.yml --limit 1 --json databaseId --jq '.[0].databaseId')
fi
echo "Watching run $RUN  (https://github.com/$GH_OWNER/$GH_REPO/actions/runs/$RUN)"
gh run watch "$RUN" --repo "$GH_OWNER/$GH_REPO" --exit-status \
  || die "Deploy workflow failed. Open the run URL above; paste the failing step's log to me."

URL=$(aws cloudformation describe-stacks --stack-name "$STACK" \
      --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text)
echo "Pulse is live: $URL"
echo "$URL" > ".last-url-$STACK"
echo "Running the full smoke test from this laptop (waits up to 6 min for the app to come up)..."
bash scripts/smoke_test.sh "$URL" "$STACK" || echo "WARNING: smoke test from this laptop failed. If it timed out, your current IP may not be allowed by the shared security group on port 48080."

step "7. Point the portal menu at this URL (optional)"
if [ "${UPDATE_PORTAL:-0}" = "1" ]; then
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "../deploy/aws/update-portal.ps1" -EphemeralUrl "$URL" -PublicIp "$EC2_IP"
else
  echo "Skipped. To point the portal menu at this URL later:"
  echo "  powershell.exe -NoProfile -ExecutionPolicy Bypass -File ./deploy/aws/update-portal.ps1 -EphemeralUrl \"$URL\""
fi

printf '\n\033[1;32mDONE\033[0m\n  Pulse (main): %s\n  Live demo:    ./scripts/demo.sh\n' "$URL"
