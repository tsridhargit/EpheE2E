#!/usr/bin/env bash
# Fast demo path that does NOT depend on GitHub: creates/deletes a preview environment straight from
# CloudFormation, reusing the image that main is running. About 1 minute. Shows on the dashboard like any other.
#   AWS_PROFILE=turas ./scripts/quick-env.sh create [N]    # default N: 91..99
#   AWS_PROFILE=turas ./scripts/quick-env.sh delete N
#   AWS_PROFILE=turas ./scripts/quick-env.sh list
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_PROFILE="${AWS_PROFILE:-turas}" AWS_REGION="${AWS_REGION:-eu-north-1}" AWS_DEFAULT_REGION="${AWS_REGION:-eu-north-1}"

param() { aws cloudformation describe-stacks --stack-name pulse-demo \
          --query "Stacks[0].Parameters[?ParameterKey=='$1'].ParameterValue" --output text; }
url()   { aws cloudformation describe-stacks --stack-name "$1" \
          --query "Stacks[0].Outputs[?OutputKey=='ApiUrl'].OutputValue" --output text; }

case "${1:-}" in
  create)
    N="${2:-$((91 + RANDOM % 9))}"; STACK="preview-pr-$N"
    IMG=$(param ImageUri); SHA=$(param GitSha)
    [ -n "$IMG" ] && [ "$IMG" != "None" ] || { echo "Cannot read main's image; is pulse-demo deployed?"; exit 1; }
    echo "Creating $STACK from main's image ($SHA)..."
    aws cloudformation deploy --template-file infra/template.yaml --stack-name "$STACK" \
      --capabilities CAPABILITY_IAM --no-fail-on-empty-changeset \
      --tags "Project=pulse-demo" "ephemeral=true" "pr=$N" "source=quick" \
      --parameter-overrides "EnvName=$STACK" "PrNumber=$N" "GitSha=$SHA" "ImageUri=$IMG"
    echo; echo "Ready: $(url "$STACK")"
    echo "Remove with: ./scripts/quick-env.sh delete $N" ;;
  delete)
    N="${2:?usage: quick-env.sh delete N}"; STACK="preview-pr-$N"
    aws cloudformation delete-stack --stack-name "$STACK"
    aws cloudformation wait stack-delete-complete --stack-name "$STACK" && echo "$STACK deleted" ;;
  list)
    aws cloudformation list-stacks --stack-status-filter CREATE_IN_PROGRESS CREATE_COMPLETE UPDATE_COMPLETE DELETE_IN_PROGRESS \
      --query "StackSummaries[?starts_with(StackName,'preview-pr-')||StackName=='pulse-demo'].[StackName,StackStatus]" --output text ;;
  *) echo "usage: quick-env.sh create [N] | delete N | list"; exit 1 ;;
esac
