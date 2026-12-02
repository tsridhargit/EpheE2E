#!/usr/bin/env bash
# One command to start a clean demo sandbox in the AWS account, and one to remove all of it.
#   AWS_PROFILE=turas ./scripts/sandbox.sh up      # bootstrap + deploy main + print the URL
#   AWS_PROFILE=turas ./scripts/sandbox.sh down    # close demo PRs, delete every stack, bootstrap, ECR, OIDC role
set -euo pipefail
cd "$(dirname "$0")/.."
export AWS_PROFILE="${AWS_PROFILE:-turas}" AWS_REGION="${AWS_REGION:-eu-north-1}"
GH_REPO="${GH_REPO:-tsridhargit/EpheE2E}"

case "${1:-}" in
  up)
    ./scripts/run-all.sh ;;
  down)
    echo "== Closing open demo pull requests (their previews are deleted by the pipeline)"
    for pr in $(gh pr list --repo "$GH_REPO" --state open --json number,headRefName \
                  --jq '.[] | select(.headRefName|startswith("demo/")) | .number'); do
      gh pr close "$pr" --repo "$GH_REPO" --delete-branch || true
    done
    echo "== Deleting all stacks, the bootstrap stack and the image repository"
    ./scripts/teardown.sh --all
    echo "== Removing the repo's AWS variables"
    for v in AWS_ROLE_ARN AWS_REGION SAM_ARTIFACT_BUCKET; do gh variable delete "$v" --repo "$GH_REPO" 2>/dev/null || true; done
    echo "Sandbox removed. Run './scripts/sandbox.sh up' to start a fresh one." ;;
  *) echo "usage: sandbox.sh up|down"; exit 1 ;;
esac
