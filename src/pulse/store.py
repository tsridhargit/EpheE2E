"""Storage backends. DynamoStore is used on AWS, MemoryStore for local runs and tests."""

from __future__ import annotations

from typing import Protocol

PARTITION = "ENTRY"


class Store(Protocol):
    def add(self, entry: dict) -> None: ...
    def latest(self, limit: int = 50) -> list[dict]: ...


class MemoryStore:
    def __init__(self) -> None:
        self._items: list[dict] = []

    def add(self, entry: dict) -> None:
        self._items.append(dict(entry))

    def latest(self, limit: int = 50) -> list[dict]:
        ordered = sorted(self._items, key=lambda e: (e["created_at"], e["id"]), reverse=True)
        return ordered[:limit]


class DynamoStore:
    """Single-partition table: pk='ENTRY', sk='<created_at>#<id>' so Query returns newest first.

    Only needs dynamodb:PutItem and dynamodb:Query on one table, which keeps the
    Lambda role least-privilege.
    """

    def __init__(self, table_name: str, client=None) -> None:
        if client is None:  # imported lazily so unit tests need no boto3
            import os

            import boto3

            client = boto3.client("dynamodb", region_name=os.environ.get("PULSE_REGION") or None)
        self._client = client
        self._table = table_name

    def add(self, entry: dict) -> None:
        self._client.put_item(
            TableName=self._table,
            Item={
                "pk": {"S": PARTITION},
                "sk": {"S": f"{entry['created_at']}#{entry['id']}"},
                "id": {"S": entry["id"]},
                "name": {"S": entry["name"]},
                "message": {"S": entry["message"]},
                "env": {"S": entry["env"]},
                "created_at": {"S": entry["created_at"]},
            },
        )

    def latest(self, limit: int = 50) -> list[dict]:
        resp = self._client.query(
            TableName=self._table,
            KeyConditionExpression="pk = :pk",
            ExpressionAttributeValues={":pk": {"S": PARTITION}},
            ScanIndexForward=False,
            Limit=limit,
        )
        return [
            {k: item[k]["S"] for k in ("id", "name", "message", "env", "created_at")}
            for item in resp.get("Items", [])
        ]
