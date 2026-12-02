#!/usr/bin/env python3
"""Run Pulse locally with an in-memory store:  python scripts/run_local.py  ->  http://localhost:8080"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
os.environ.setdefault("ENV_NAME", "local")

import server  # noqa: E402

if __name__ == "__main__":
    server.main()
