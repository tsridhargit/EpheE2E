# Pulse: ephemeral PR environments on AWS

Pulse is a tiny guestbook app. It exists to demonstrate one thing end to end:
**every pull request gets its own live, isolated copy of the app on AWS, and that copy
is deleted when the PR closes.** It follows the *General Spec: Build and Deploy an AWS App
Using Claude Code*.

```
 devcontainer ──► Git repo ──► GitHub Actions ──► PR preview (stack preview-pr-<N>)
 (Claude Code)   app + infra    ephemeral_env.yml   own Lambda + DynamoDB table
                 + workflows    deploy_main.yml  ──► main env (stack pulse-demo)
```

## What gets deployed (per environment)

| Resource | Purpose |
|---|---|
| Lambda function (container image) + HTTPS function URL | Runs the app; public URL `https://<id>.lambda-url.<region>.on.aws/` |
| DynamoDB table (on-demand) | Guestbook entries, one table per environment |
| Function IAM role | Least privilege: `PutItem`/`Query` on its own table, read-only CloudFormation for the dashboard |
| CloudWatch log group | 7-day retention, deleted with the stack |

Shared, created once by the bootstrap: an ECR repository `pulse-demo` (one image tag per commit) and a
GitHub OIDC deployer role that can only manage stacks named `preview-pr-*` / `pulse-demo`.

One CloudFormation stack = one environment. The same `infra/template.yaml` makes `pulse-demo` (main)
and `preview-pr-<N>` (each PR). Deleting the stack removes everything.

The app also serves `/envs`, a live **Environments Dashboard** that lists the stacks from CloudFormation. Behind a portal
login it can create demo PRs and close them (see `DEMO.md`).

## Repo layout

```
.devcontainer/devcontainer.json     environment Claude Code builds in
.github/workflows/ephemeral_env.yml PR open/update -> build image, deploy preview, comment; PR close -> delete
.github/workflows/deploy_main.yml   push to main -> deploy pulse-demo
infra/template.yaml                 CloudFormation for one environment
infra/bootstrap/ci-role.yaml        one-time: OIDC trust, scoped deployer role, ECR repository
Dockerfile                          container image (python:3.12-slim, port 8080)
src/                                app code (server.py entrypoint, app.py handler, pulse/ logic)
tests/                              unit tests (run before every deploy)
scripts/                            run-all, sandbox (up/down), bootstrap, demo, smoke_test, run_local, teardown
DEMO.md                             presenter runbook
```

## Run it locally (no AWS needed)

```bash
pip install -r requirements-dev.txt
pytest -q                          # 32 tests
python scripts/run_local.py        # http://localhost:8080
bash scripts/smoke_test.sh http://localhost:8080 local
```

## Deploy to the AWS demo account

From Git Bash, with `aws`, `gh`, `git` and `curl` installed (no Docker, SAM or Python needed):

```bash
./scripts/run-all.sh
```

It signs in to GitHub and AWS SSO, runs the one-time bootstrap (sets the GitHub repo variables), pushes the
repo, and lets GitHub Actions build the image and deploy `pulse-demo`; then it updates the portal menu link.
`./scripts/deploy.sh` is an optional manual path for machines that have Docker.

### GitHub repository variables (set by the bootstrap)

| Variable | Value |
|---|---|
| `AWS_ROLE_ARN` | deployer role created by the bootstrap |
| `AWS_REGION` | e.g. `us-east-1` |

## Cleanup

`./scripts/teardown.sh` deletes `pulse-demo` and any leftover `preview-pr-*` stacks; add `--all` to remove
the bootstrap stack and ECR repository too. Previews normally clean themselves up when the PR closes.

## Not covered (per spec)

Authentication/authorization, multi-tenant data isolation, production monitoring/alerting and cost controls
beyond the scoped IAM roles. PRs from forks cannot assume the AWS role (GitHub issues no OIDC token to them).
