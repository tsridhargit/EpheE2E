# Pulse: ephemeral PR environments on AWS

Pulse is a tiny guestbook app. It exists to demonstrate one thing end to end:
**every pull request gets its own live, isolated copy of the app on AWS, and that copy
is deleted when the PR closes.** It follows the *General Spec: Build and Deploy an AWS App
Using Claude Code*.

```
 devcontainer ──► Git repo ──► GitHub Actions ──► PR preview (stack preview-pr-<N>)
 (Claude Code)   app + infra    ephemeral_env.yml   own EC2 instance + DynamoDB table
                 + workflows    deploy_main.yml  ──► main env (stack pulse-demo)
```

## What gets deployed (per environment)

| Resource | Purpose |
|---|---|
| EC2 instance (t3.xlarge, existing subnet and security group) | Runs the container image; public URL `http://<ip>:48080/` (shared, pre-approved security group) |
| DynamoDB table (on-demand) | Guestbook entries, one table per environment |
| Instance IAM role | Least privilege: `PutItem`/`Query` on its own table, and pull from the one Pulse ECR repository |

Shared, created once by the bootstrap: an ECR repository `pulse-demo` (one image tag per commit) and a
GitHub OIDC deployer role that can only manage stacks named `preview-pr-*` / `pulse-demo`.

One CloudFormation stack = one environment. The same `infra/template.yaml` makes `pulse-demo` (main)
and `preview-pr-<N>` (each PR). Deleting the stack removes everything.

> Design note: the first versions used Lambda and then App Runner, but AWS reports the demo account as
> "temporarily restricted" for those services, so compute is a small EC2 instance (the spec allows swapping
> resources). The AWS org SCP requires Owner/Project/Application/Environment tags and existing networking, so the
> template reuses the account's subnet, security group and AMI; only IPs allowed on port 48080 can open the app.
> The workflow shape and the preview/cleanup behavior are unchanged.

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
scripts/                            run-all, bootstrap, deploy (optional), demo, smoke_test, run_local, teardown
DEMO.md                             presenter runbook
```

## Run it locally (no AWS needed)

```bash
pip install -r requirements-dev.txt
pytest -q                          # 26 tests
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
| `RUNNER_MODE` | optional: `cloud-workspace` for Intuit Cloud Workspaces runners (see spec, CAP-2091) |
| `WORKDIR` | optional: fixed working directory for that runner |

## Cleanup

`./scripts/teardown.sh` deletes `pulse-demo` and any leftover `preview-pr-*` stacks; add `--all` to remove
the bootstrap stack and ECR repository too. Previews normally clean themselves up when the PR closes.

## Not covered (per spec)

Authentication/authorization, multi-tenant data isolation, production monitoring/alerting and cost controls
beyond the scoped IAM roles. PRs from forks cannot assume the AWS role (GitHub issues no OIDC token to them).
