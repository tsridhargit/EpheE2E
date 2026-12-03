from datetime import datetime, timedelta, timezone

from pulse.envs import classify, list_environments

T0 = datetime(2026, 12, 2, 10, 0, tzinfo=timezone.utc)


class FakeCfn:
    def __init__(self, summaries, stacks):
        self._s, self._stacks = summaries, stacks

    def get_paginator(self, _):
        outer = self

        class P:
            def paginate(self):
                yield {"StackSummaries": outer._s}
        return P()

    def describe_stacks(self, StackName):
        return {"Stacks": [self._stacks[StackName]]}


def summ(name, status, mins, sid=None, deleted=None):
    return {"StackName": name, "StackId": sid or f"id-{name}-{mins}", "StackStatus": status,
            "CreationTime": T0 + timedelta(minutes=mins), "DeletionTime": deleted}


def test_classify():
    assert classify("CREATE_COMPLETE") == ("Ready", "ok")
    assert classify("CREATE_IN_PROGRESS") == ("Deploying", "busy")
    assert classify("DELETE_IN_PROGRESS") == ("Deleting", "busy")
    assert classify("DELETE_COMPLETE") == ("Deleted", "gone")
    assert classify("ROLLBACK_COMPLETE")[1] == "bad"


def test_lists_main_first_and_hides_unrelated_stacks():
    stacks = {
        "id-pulse-demo-0": {"Outputs": [{"OutputKey": "ApiUrl", "OutputValue": "https://main/"}],
                            "Parameters": [{"ParameterKey": "GitSha", "ParameterValue": "abcdef123456"}]},
        "id-preview-pr-7-5": {"Outputs": [{"OutputKey": "ApiUrl", "OutputValue": "https://pr7/"}], "Parameters": []},
    }
    cfn = FakeCfn([summ("preview-pr-7", "CREATE_COMPLETE", 5),
                   summ("other-app", "CREATE_COMPLETE", 9),
                   summ("pulse-demo", "UPDATE_COMPLETE", 0)], stacks)
    rows = list_environments(cfn, repo="o/r")
    assert [r["name"] for r in rows] == ["pulse-demo", "preview-pr-7"]
    assert rows[0]["url"] == "https://main/" and rows[0]["sha"] == "abcdef1"
    assert rows[1]["pr_url"] == "https://github.com/o/r/pull/7"


def test_recreated_pr_shows_only_latest_and_deleted_has_no_url():
    cfn = FakeCfn([summ("preview-pr-1", "DELETE_COMPLETE", 1, deleted=T0 + timedelta(minutes=9)),
                   summ("preview-pr-1", "CREATE_IN_PROGRESS", 20, sid="new"),
                   summ("preview-pr-2", "DELETE_COMPLETE", 3, deleted=T0 + timedelta(minutes=8))],
                  {"new": {"Outputs": [], "Parameters": []}})
    rows = list_environments(cfn, repo="")
    by = {r["name"]: r for r in rows}
    assert by["preview-pr-1"]["label"] == "Deploying" and by["preview-pr-2"]["label"] == "Deleted"
    assert by["preview-pr-2"]["url"] is None
    assert rows[-1]["tone"] == "gone"


def test_console_links_point_at_this_environments_resources():
    from pulse.envs import console_links
    c = console_links("eu-north-1", "preview-pr-7", "arn:aws:cloudformation:eu-north-1:1:stack/preview-pr-7/abc")
    assert c["function"].endswith("#/functions/preview-pr-7-fn")
    assert "table?name=preview-pr-7-entries" in c["table"]
    assert "stackId=arn%3Aaws%3Acloudformation" in c["stack"]
    assert "%252Faws%252Flambda%252Fpreview-pr-7-fn" in c["logs"]


def test_deleted_environment_has_no_console_links():
    cfn = FakeCfn([summ("preview-pr-9", "DELETE_COMPLETE", 1, deleted=T0)], {})
    assert list_environments(cfn)[0]["aws"] is None


def test_quick_envs_have_no_pr_link():
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc)

    class Cfn:
        def get_paginator(self, _):
            class P:
                def paginate(self_):
                    return [{"StackSummaries": [
                        {"StackName": "preview-pr-95", "StackId": "id95", "StackStatus": "CREATE_COMPLETE", "CreationTime": now},
                        {"StackName": "preview-pr-7", "StackId": "id7", "StackStatus": "CREATE_COMPLETE", "CreationTime": now},
                    ]}]
            return P()

        def describe_stacks(self, StackName):
            return {"Stacks": [{"Outputs": [], "Parameters": [], "Tags": []}]}

    rows = {r["name"]: r for r in list_environments(Cfn(), repo="o/r")}
    assert rows["preview-pr-95"]["quick"] and rows["preview-pr-95"]["pr_url"] is None
    assert not rows["preview-pr-7"]["quick"] and rows["preview-pr-7"]["pr_url"].endswith("/pull/7")
