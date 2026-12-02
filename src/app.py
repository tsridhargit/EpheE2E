"""Lambda entrypoint for an API Gateway HTTP API (payload format 2.0)."""

from __future__ import annotations

import base64
import json
import os

from pulse import __version__
from pulse.core import ValidationError, new_entry
from pulse.store import DynamoStore, MemoryStore
from pulse.envs import list_environments
from pulse.envs_page import render_envs
from pulse.web import render_index

_store = None


def _get_store():
    global _store
    if _store is None:
        table = os.environ.get("TABLE_NAME")
        _store = DynamoStore(table) if table else MemoryStore()
    return _store


def _env_info() -> dict:
    pr = os.environ.get("PR_NUMBER", "")
    return {
        "env": os.environ.get("ENV_NAME", "local"),
        "pr": pr if pr and pr != "none" else None,
        "sha": os.environ.get("GIT_SHA", "local"),
    }


def _json(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(body),
    }


def _body_json(event: dict) -> dict:
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode("utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValidationError("request body must be valid JSON") from exc
    if not isinstance(data, dict):
        raise ValidationError("request body must be a JSON object")
    return data


def handler(event, context=None, store=None):
    store = store or _get_store()
    http = event.get("requestContext", {}).get("http", {})
    method = (http.get("method") or event.get("httpMethod") or "GET").upper()
    path = (event.get("rawPath") or event.get("path") or "/").rstrip("/") or "/"
    info = _env_info()

    if path == "/":
        if method != "GET":
            return _json(405, {"error": "method not allowed"})
        return {
            "statusCode": 200,
            "headers": {"content-type": "text/html; charset=utf-8", "cache-control": "no-store"},
            "body": render_index(info["env"], info["sha"], info["pr"]),
        }

    if path == "/envs":
        if method != "GET":
            return _json(405, {"error": "method not allowed"})
        return {
            "statusCode": 200,
            "headers": {"content-type": "text/html; charset=utf-8", "cache-control": "no-store"},
            "body": render_envs(info["env"]),
        }

    if path == "/api/environments":
        if method != "GET":
            return _json(405, {"error": "method not allowed"})
        try:
            return _json(200, {"environments": list_environments()})
        except Exception as exc:  # no AWS access (local run) or a permissions problem
            return _json(200, {"environments": [], "note": f"CloudFormation not available: {type(exc).__name__}"})

    if path == "/api/health":
        return _json(200, {"status": "ok", "version": __version__, **info})

    if path == "/api/entries":
        if method == "GET":
            return _json(200, {"entries": store.latest(50), "env": info["env"]})
        if method == "POST":
            try:
                data = _body_json(event)
                entry = new_entry(data.get("name"), data.get("message"), info["env"])
            except ValidationError as exc:
                return _json(400, {"error": str(exc)})
            store.add(entry)
            return _json(201, entry)
        return _json(405, {"error": "method not allowed"})

    return _json(404, {"error": "not found"})
