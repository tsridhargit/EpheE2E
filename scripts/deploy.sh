#!/usr/bin/env bash
# OPTIONAL manual deploy from a machine that has Docker. (run-all.sh does this in GitHub Actions instead.)
#   AWS_PROFILE=demo ./scripts/deploy.sh                 # long-lived env: stack "pulse-demo"
#   ./scripts/deploy.sh preview-pr-999 999               # hand-made preview, for testing
set -euo pipefail
cd "$(dirname "$0")/.."

STACK="${1:-pulse-demo}"
PR="${2:-none}"
export AWS_REGION="${AWS_REGION:-us-east-1}" AWS_DEFAULT_REGION="${AWS_REGION:-us-east-1}"
SHA="$(git rev-parse HEAD 2>/dev/null || echo local)"
ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
REGISTRY="$ACCOUNT.dkr.ecr.$AWS_REGION.amazonaws.com"
IMAGE="$REGISTRY/pulse-demo:$SHA"

command -v docker >/dev/null || { echo "Docker not found. Use ./scripts/run-all.sh (builds in GitHub Actions)."; exit 1; }
aws ecr get-login-password | docker login --username AWS --password-stdin "$REGISTRY"
docker build -t "$IMAGE" .
docker push "$IMAGE"

STATUS=$(aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].StackStatus' --output text 2>/dev/null || true)
if [ "$STATUS" = "ROLLBACK_COMPLETE" ]; then
  aws cloudformation delete-stack --stack-name "$STACK"
  aws cloudformation wait stack-delete-complete --stack-name "$STACK"
fi
aws cloudformation deploy \
  --template-file infra/template.yaml \
  --stack-name "$STACK" \
  --capabilities CAPABILITY_IAM \
  --no-fail-on-empty-changeset \
  --tags Project=pulse-demo \
  --parameter-overrides "EnvName=$STACK" "PrNumber=$PR" "GitSha=$SHA" "ImageUri=$IMAGE"

URL=$(aws cloudformation describe-stacks --stack-name "$STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text)
echo "URL: $URL"
bash scripts/smoke_test.sh "$URL" "$STACK"
echo "$URL" > ".last-url-$STACK"
