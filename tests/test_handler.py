import base64
import json

import pytest

import app
from pulse.store import MemoryStore


@pytest.fixture(autouse=True)
def env(monkeypatch):
    monkeypatch.setenv("ENV_NAME", "preview-pr-42")
    monkeypatch.setenv("PR_NUMBER", "42")
    monkeypatch.setenv("GIT_SHA", "abcdef1234567")


def call(method, path, body=None, store=None, b64=False):
    event = {"rawPath": path, "requestContext": {"http": {"method": method}}}
    if body is not None:
        raw = body if isinstance(body, str) else json.dumps(body)
        if b64:
            raw = base64.b64encode(raw.encode()).decode()
            event["isBase64Encoded"] = True
        event["body"] = raw
    return app.handler(event, None, store=store or MemoryStore())


def test_index_shows_environment():
    r = call("GET", "/")
    assert r["statusCode"] == 200
    assert "text/html" in r["headers"]["content-type"]
    assert "preview-pr-42" in r["body"] and "abcdef1" in r["body"] and "#42" in r["body"]


def test_index_main_has_no_pr_badge(monkeypatch):
    monkeypatch.setenv("PR_NUMBER", "none")
    monkeypatch.setenv("ENV_NAME", "pulse-demo")
    r = call("GET", "/")
    assert "pull request:" not in r["body"] and "pulse-demo" in r["body"]


def test_health():
    r = call("GET", "/api/health")
    body = json.loads(r["body"])
    assert r["statusCode"] == 200 and body["status"] == "ok"
    assert body["env"] == "preview-pr-42" and body["pr"] == "42"


def test_post_then_list_roundtrip():
    store = MemoryStore()
    r = call("POST", "/api/entries", {"name": "Ada", "message": "hi"}, store=store)
    assert r["statusCode"] == 201
    assert json.loads(r["body"])["env"] == "preview-pr-42"
    listing = json.loads(call("GET", "/api/entries", store=store)["body"])
    assert [e["name"] for e in listing["entries"]] == ["Ada"]


def test_post_base64_body():
    r = call("POST", "/api/entries", {"name": "A", "message": "b"}, b64=True)
    assert r["statusCode"] == 201


@pytest.mark.parametrize("body", ["not json", "[1,2]", {"name": "", "message": "x"}, {"name": "x"}])
def test_post_bad_input_is_400(body):
    r = call("POST", "/api/entries", body)
    assert r["statusCode"] == 400 and "error" in json.loads(r["body"])


def test_unknown_route_404_and_method_405():
    assert call("GET", "/nope")["statusCode"] == 404
    assert call("DELETE", "/api/entries")["statusCode"] == 405
    assert call("POST", "/")["statusCode"] == 405


def test_trailing_slash_is_tolerated():
    assert call("GET", "/api/health/")["statusCode"] == 200


def test_environments_page_renders():
    r = call("GET", "/envs")
    assert r["statusCode"] == 200 and "Ephemeral environments" in r["body"] and "api/environments" in r["body"]


def test_environments_api_degrades_without_aws(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no creds")
    monkeypatch.setattr(app, "list_environments", boom)
    r = call("GET", "/api/environments")
    assert r["statusCode"] == 200
    body = json.loads(r["body"])
    assert body["environments"] == [] and "not available" in body["note"]
