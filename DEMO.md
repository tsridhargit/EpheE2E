# Demo runbook: ephemeral environments (about 8 minutes live)

**Story:** "Normally a reviewer reads a diff. Here they open a link and use the change, on real AWS,
with its own database, and it disappears when we're done."

## Prep (do ahead, about 10 minutes, spec validation steps 1-2)

1. `SET_GH_VARS=1 ./scripts/bootstrap.sh <org> <repo>` (once per AWS account)
2. `./scripts/run-all.sh` pushes the repo and lets `deploy_main.yml` build and deploy `pulse-demo`
3. Open the main URL in a browser tab. Post one note ("Hello from main"). The banner is **green / MAIN**.
4. Have ready: the repo's *Pull requests* page, the *Actions* tab, and the CloudFormation console
   (stacks list, filtered by `preview-pr`).

## Live (spec validation steps 3-6)

| # | Do | Say / point at |
|---|---|---|
| 1 | Show the **main** tab | "One stack, `pulse-demo`: App Runner service + DynamoDB + two scoped IAM roles. All from `infra/template.yaml`." |
| 2 | Edit `TAGLINE` in `src/pulse/branding.py`, push a new branch | "A one-line visible change." |
| 3 | Open a PR | "That's all a developer does." |
| 4 | Show **Actions**: tests, image build, deploy, smoke test | "It tests, builds the PR's image, deploys a brand-new stack named after the PR, then smoke-tests the live URL." |
| 5 | Wait for the bot comment (about 4-7 min); click the link | Banner is **orange / PREVIEW** with `preview-pr-<N>`, the commit SHA, the new tagline. |
| 6 | Post a note on the preview; switch to the main tab | "Preview has its own table, so the main app's data is untouched. The change is isolated." |
| 7 | CloudFormation console | Two stacks: `pulse-demo` and `preview-pr-<N>`. Tags show `ephemeral=true`. |
| 8 | Merge or close the PR | "Now the cleanup." |
| 9 | Watch the comment flip to 🧹 and the stack vanish from CloudFormation | "No orphaned resources, no cost left behind." |

Or let the script drive steps 2-9 while you narrate: `./scripts/demo.sh`

## Talking points

- **Infra as code:** nothing was clicked together; the template is in the repo and reviewed like code.
- **Least privilege:** the app's role can only touch its own table; the CI role can only
  manage stacks named `preview-pr-*` / `pulse-demo` (see `infra/`), via short-lived OIDC credentials, with no stored keys.
- **Guard rails in the pipeline:** unit tests gate the deploy; a smoke test hits the *deployed* URL.
- **Concurrency-safe:** one workflow run per PR at a time, so a push mid-deploy never corrupts the stack.

## If something goes wrong

| Symptom | Likely cause |
|---|---|
| Job fails at "configure credentials" | `AWS_ROLE_ARN` variable missing, or repo name in bootstrap doesn't match |
| `AccessDenied` on a CloudFormation action | Stack name outside `preview-pr-*` / `pulse-demo`; re-run bootstrap after editing the policy |
| No bot comment | PR is from a fork (no OIDC), or the workflow is not on the base branch yet |
| Job queued forever on `cloud-workspace` | Org-level GitHub App / runner group prerequisites (CAP-2091) not done |
| Preview URL returns 5xx right after deploy | Wait 10-20 seconds; the smoke test already retries |
| `AccessDenied` creating a resource | The org policy for that service; paste the CloudFormation event reason |
