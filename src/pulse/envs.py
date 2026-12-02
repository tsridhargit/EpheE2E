"""Lists the demo's environments (main + one per PR) straight from CloudFormation."""

from __future__ import annotations

import os
import re

_NAME = re.compile(r"^(pulse-demo|preview-pr-(\d+))$")


def classify(status: str) -> tuple[str, str]:
    """Map a CloudFormation status to (label, tone) for the dashboard."""
    if status == "DELETE_COMPLETE":
        return "Deleted", "gone"
    if status.startswith("DELETE"):
        return "Deleting", "busy"
    if status.endswith("_IN_PROGRESS"):
        return ("Deploying" if status.startswith("CREATE") else "Updating"), "busy"
    if status in ("CREATE_COMPLETE", "UPDATE_COMPLETE"):
        return "Ready", "ok"
    return "Failed", "bad"


def _iso(dt) -> str | None:
    return dt.isoformat() if dt else None


def list_environments(cfn=None, repo: str | None = None, limit: int = 12) -> list[dict]:
    if cfn is None:
        import boto3
        cfn = boto3.client("cloudformation")
    repo = repo if repo is not None else os.environ.get("GITHUB_REPO", "")

    latest: dict[str, dict] = {}
    for page in cfn.get_paginator("list_stacks").paginate():
        for s in page.get("StackSummaries", []):
            if not _NAME.match(s["StackName"]):
                continue
            cur = latest.get(s["StackName"])
            if cur is None or s["CreationTime"] > cur["CreationTime"]:
                latest[s["StackName"]] = s

    rows = []
    for name, s in latest.items():
        label, tone = classify(s["StackStatus"])
        m = _NAME.match(name)
        pr = m.group(2)
        row = {
            "name": name,
            "kind": "preview" if pr else "main",
            "pr": pr,
            "status": s["StackStatus"],
            "label": label,
            "tone": tone,
            "created": _iso(s["CreationTime"]),
            "deleted": _iso(s.get("DeletionTime")),
            "url": None,
            "sha": None,
            "pr_url": f"https://github.com/{repo}/pull/{pr}" if pr and repo else None,
        }
        if tone != "gone":
            try:
                st = cfn.describe_stacks(StackName=s["StackId"])["Stacks"][0]
                outs = {o["OutputKey"]: o["OutputValue"] for o in st.get("Outputs", [])}
                params = {p["ParameterKey"]: p["ParameterValue"] for p in st.get("Parameters", [])}
                row["url"] = outs.get("ApiUrl")
                row["sha"] = (params.get("GitSha") or "")[:7] or None
            except Exception:  # stack vanished between the two calls
                pass
        rows.append(row)

    rows.sort(key=lambda r: r["created"] or "", reverse=True)
    rows.sort(key=lambda r: (r["kind"] != "main", r["tone"] == "gone"))
    return rows[:limit]
