#!/usr/bin/env bash
# One-time setup of the AWS demo account for GitHub -> AWS deploys (OIDC, no stored keys).
#
#   AWS_PROFILE=demo AWS_REGION=eu-north-1 ./scripts/bootstrap.sh <github-org-or-user> <repo-name>
#
# Optionally sets the GitHub repo variables for you if `gh` is logged in and SET_GH_VARS=1.
set -euo pipefail

ORG="${1:?usage: bootstrap.sh <github-org> <repo>}"
REPO="${2:?usage: bootstrap.sh <github-org> <repo>}"
REGION="${AWS_REGION:-eu-north-1}"
STACK="pulse-demo-bootstrap"
cd "$(dirname "$0")/.."

echo "Account: $(aws sts get-caller-identity --query Account --output text)   Region: $REGION"

# Reuse an existing GitHub OIDC provider if the account already has one (only one is allowed per account).
PROVIDER_ARN=$(aws iam list-open-id-connect-providers \
  --query "OpenIDConnectProviderList[?contains(Arn,'token.actions.githubusercontent.com')].Arn | [0]" --output text)
if [ "$PROVIDER_ARN" = "None" ] || [ -z "$PROVIDER_ARN" ]; then
  CREATE=true; PROVIDER_ARN=""
else
  CREATE=false; echo "Reusing existing OIDC provider: $PROVIDER_ARN"
fi

# GitHub may use "immutable" OIDC subjects (repo:owner@id/repo@id); trust whatever this repo really sends.
SUB_PREFIX=$(gh api "repos/$ORG/$REPO/actions/oidc/customization/sub" --jq '.sub_claim_prefix // ""' 2>/dev/null || true)
EXTRA=(); [ -n "$SUB_PREFIX" ] && { EXTRA=("SubjectPrefix=$SUB_PREFIX"); echo "OIDC subject prefix: $SUB_PREFIX"; }

aws cloudformation deploy \
  --region "$REGION" \
  --stack-name "$STACK" \
  --template-file infra/bootstrap/ci-role.yaml \
  --capabilities CAPABILITY_NAMED_IAM \
  --parameter-overrides "GitHubOrg=$ORG" "GitHubRepo=$REPO" \
      "CreateOidcProvider=$CREATE" "ExistingOidcProviderArn=$PROVIDER_ARN" "${EXTRA[@]}"

out() { aws cloudformation describe-stacks --region "$REGION" --stack-name "$STACK" \
        --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
ROLE_ARN=$(out DeployerRoleArn); BUCKET=$(out ArtifactsBucketName)

echo
echo "Set these GitHub repository variables (Settings > Secrets and variables > Actions > Variables):"
echo "  AWS_ROLE_ARN         = $ROLE_ARN"
echo "  SAM_ARTIFACT_BUCKET  = $BUCKET"
echo "  AWS_REGION           = $REGION"

if [ "${SET_GH_VARS:-0}" = "1" ]; then
  gh variable set AWS_ROLE_ARN --repo "$ORG/$REPO" --body "$ROLE_ARN"
  gh variable set SAM_ARTIFACT_BUCKET --repo "$ORG/$REPO" --body "$BUCKET"
  gh variable set AWS_REGION --repo "$ORG/$REPO" --body "$REGION"
  echo "GitHub variables set on $ORG/$REPO."
fi
