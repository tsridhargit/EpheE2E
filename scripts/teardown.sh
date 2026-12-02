#!/usr/bin/env bash
# Remove everything this demo created in the AWS account.
#   ./scripts/teardown.sh          # preview stacks + pulse-demo
#   ./scripts/teardown.sh --all    # ...and the bootstrap stack (OIDC role, artifacts bucket)
set -euo pipefail
REGION="${AWS_REGION:-eu-north-1}"

STACKS=$(aws cloudformation list-stacks --region "$REGION" \
  --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE UPDATE_ROLLBACK_COMPLETE ROLLBACK_COMPLETE \
  --query "StackSummaries[?starts_with(StackName,'preview-pr-') || StackName=='pulse-demo'].StackName" --output text)

for s in $STACKS; do
  echo "Deleting $s"; aws cloudformation delete-stack --region "$REGION" --stack-name "$s"
done
for s in $STACKS; do aws cloudformation wait stack-delete-complete --region "$REGION" --stack-name "$s"; done

if [ "${1:-}" = "--all" ]; then
  BUCKET="pulse-demo-artifacts-$(aws sts get-caller-identity --query Account --output text)-$REGION"
  aws s3 rm "s3://$BUCKET" --recursive >/dev/null 2>&1 || true
  aws cloudformation delete-stack --region "$REGION" --stack-name pulse-demo-bootstrap
  aws cloudformation wait stack-delete-complete --region "$REGION" --stack-name pulse-demo-bootstrap
fi
echo "Done."
