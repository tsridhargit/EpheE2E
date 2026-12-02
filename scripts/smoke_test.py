#!/usr/bin/env python3
"""Smoke-test a running Pulse deployment (local or AWS). Standard library only.

    python scripts/smoke_test.py https://abc123.execute-api.us-east-1.amazonaws.com
    python scripts/smoke_test.py http://localhost:8080 --expect-env local

Exit code 0 = all checks passed.
"""
import argparse
import json
import sys
import time
import urllib.error
import urllib.request
import uuid


def request(base, path, method="GET", payload=None, retries=6):
    url = base.rstrip("/") + path
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"content-type": "application/json"} if data else {}
    last = None
    for attempt in range(retries):  # a fresh API can need a few seconds to become reachable
        try:
            req = urllib.request.Request(url, data=data, method=method, headers=headers)
            with urllib.request.urlopen(req, timeout=15) as r:
                return r.status, r.read().decode()
        except urllib.error.HTTPError as e:
            return e.code, e.read().decode()
        except (urllib.error.URLError, TimeoutError) as e:
            last = e
            time.sleep(2 * (attempt + 1))
    raise SystemExit(f"FAIL: {url} unreachable: {last}")


def check(ok, label, detail=""):
    print(("PASS" if ok else "FAIL"), label, detail)
    if not ok:
        sys.exit(1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("base_url")
    ap.add_argument("--expect-env", help="expected ENV_NAME reported by /api/health")
    a = ap.parse_args()

    status, body = request(a.base_url, "/api/health")
    health = json.loads(body) if status == 200 else {}
    check(status == 200 and health.get("status") == "ok", "health endpoint", body[:120])
    if a.expect_env:
        check(health.get("env") == a.expect_env, "environment name", f"{health.get('env')} == {a.expect_env}")

    status, body = request(a.base_url, "/")
    check(status == 200 and "Pulse" in body and health["env"] in body, "home page renders with env badge")

    token = f"smoke-{uuid.uuid4().hex[:8]}"
    status, body = request(a.base_url, "/api/entries", "POST", {"name": "smoke", "message": token})
    check(status == 201, "POST /api/entries creates", body[:120])

    status, body = request(a.base_url, "/api/entries")
    check(status == 200 and token in body, "created entry is listed (persisted)")

    status, _ = request(a.base_url, "/api/entries", "POST", {"name": "", "message": "x"})
    check(status == 400, "invalid input rejected with 400")

    print(f"\nAll smoke checks passed against {a.base_url} (env={health.get('env')})")


if __name__ == "__main__":
    main()
