import json
import threading
import urllib.request

import pytest

import app
import server
from pulse.store import MemoryStore


@pytest.fixture()
def base_url(monkeypatch):
    monkeypatch.setenv("ENV_NAME", "preview-pr-9")
    monkeypatch.setenv("PR_NUMBER", "9")
    monkeypatch.setattr(app, "_store", MemoryStore())
    srv = server.make_server(0, "127.0.0.1")
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.server_address[1]}"
    srv.shutdown()
    srv.server_close()


def get(url):
    with urllib.request.urlopen(url, timeout=5) as r:
        return r.status, r.read().decode()


def test_health_over_real_http(base_url):
    status, body = get(base_url + "/api/health")
    assert status == 200 and json.loads(body)["env"] == "preview-pr-9"


def test_post_and_list_over_real_http(base_url):
    req = urllib.request.Request(
        base_url + "/api/entries",
        data=json.dumps({"name": "Ada", "message": "hello"}).encode(),
        headers={"content-type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=5) as r:
        assert r.status == 201
    status, body = get(base_url + "/api/entries")
    assert [e["message"] for e in json.loads(body)["entries"]] == ["hello"]


def test_index_page_over_real_http(base_url):
    status, body = get(base_url + "/")
    assert status == 200 and "preview-pr-9" in body
