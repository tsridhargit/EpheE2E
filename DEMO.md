# Demo runbook: ephemeral environments (about 6 minutes live)

**Story:** "Normally a reviewer reads a diff. Here they open a link and use the change, on real AWS,
with its own database, and it disappears when we're done."

## Prep (do ahead, about 10 minutes)

1. `AWS_PROFILE=turas ./scripts/sandbox.sh up` starts a clean setup (OIDC role, image repo, `pulse-demo`).
2. Open the portal, then **📊 Environments Dashboard** on one screen and **♻️ Ephemeral Environments** (Pulse) on another.
3. In Pulse (main): banner is **green / MAIN**. Post one note ("Hello from main").
4. Have ready: the repo's *Pull requests* page and the *Actions* tab.

## Live (two screens: dashboard + GitHub)

| # | Do | Say / point at |
|---|---|---|
| 1 | Dashboard: show the single `pulse-demo` row (Ready) | "One CloudFormation stack: Lambda + DynamoDB + a scoped IAM role, all from `infra/template.yaml`." |
| 2 | Click **+ New environment** | "That opens a real pull request with a one-line change. This is all a developer does." |
| 3 | GitHub *Actions* tab | "Tests, image build, deploy a brand-new stack named after the PR, then a smoke test against the live URL." |
| 4 | Dashboard: `preview-pr-N` appears as **Deploying**, then **Ready** (about 2 minutes) | "A whole environment, created on demand." |
| 5 | Click **Open app** | Banner is **orange / PREVIEW** with the stack name, commit and the new tagline. |
| 6 | Post a note on the preview, then open main | "The preview has its own table. Main's data is untouched." |
| 7 | Dashboard: click **Close** on the preview (twice to confirm), or **End demo** | "Closing the PR is the only cleanup step." |
| 8 | Watch the row go **Deleting**, then **Deleted** (faded) | "No orphaned resources, no cost left behind." |

Terminal alternative: `AWS_PROFILE=turas ./scripts/demo.sh` drives steps 2-8 and narrates each one.

## After the demo

`AWS_PROFILE=turas ./scripts/sandbox.sh down` closes demo PRs and removes every stack, the deployer role and the
image repository. Also revoke the GitHub token and remove temporary AWS admin rights.

## Talking points

- **Infra as code:** nothing was clicked together; the template is in the repo and reviewed like code.
- **Least privilege:** the app's role can only touch its own table (and read CloudFormation for the dashboard); the CI role can only
  manage stacks named `preview-pr-*` / `pulse-demo`, via short-lived OIDC credentials, with no stored keys.
- **Guard rails in the pipeline:** unit tests gate the deploy; a smoke test hits the *deployed* URL.
- **Concurrency-safe:** one workflow run per PR at a time, so a push mid-deploy never corrupts the stack.
- **Cost-safe demo controls:** buttons only touch `demo/*` branches, capped at 3 open environments, behind the portal login.

## If something goes wrong

| Symptom | Likely cause |
|---|---|
| Job fails at "configure credentials" | `AWS_ROLE_ARN` repo variable missing, or the bootstrap was not run for this account |
| `AccessDenied` on a CloudFormation action | Stack name outside `preview-pr-*` / `pulse-demo`; re-run the bootstrap after editing the policy |
| No bot comment | PR is from a fork (no OIDC), or the workflow is not on the base branch yet |
| Dashboard shows no buttons | Portal has no GitHub token yet: run `deploy/aws/enable-controls.sh` |
| Dashboard says "CloudFormation not available" | Main stack not redeployed since the dashboard was added; push to `main` |
| "Pulse is not reachable" in the portal | Portal's `EPHEMERAL_DEMO_URL` is wrong; re-run `update-portal.ps1 -EphemeralUrl <url>` |
| `AccessDenied` creating a resource | The account's own policies; paste the CloudFormation event reason |
