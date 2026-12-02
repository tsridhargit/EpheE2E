import pytest

from pulse.core import MAX_MESSAGE, MAX_NAME, ValidationError, new_entry, validate_entry
from pulse.store import DynamoStore, MemoryStore


def test_validate_trims():
    assert validate_entry("  Ada ", " hi ") == ("Ada", "hi")


@pytest.mark.parametrize(
    "name,message",
    [("", "x"), ("x", ""), ("   ", "x"), ("x", "   "), (None, "x"), ("x", 5),
     ("n" * (MAX_NAME + 1), "x"), ("x", "m" * (MAX_MESSAGE + 1))],
)
def test_validate_rejects(name, message):
    with pytest.raises(ValidationError):
        validate_entry(name, message)


def test_new_entry_shape():
    e = new_entry("Ada", "hello", "preview-pr-7")
    assert set(e) == {"id", "name", "message", "env", "created_at"}
    assert e["env"] == "preview-pr-7"


def test_memory_store_newest_first_and_limit():
    s = MemoryStore()
    for i in range(5):
        s.add({"id": str(i), "name": "n", "message": "m", "env": "e", "created_at": f"2026-01-01T00:00:0{i}"})
    assert [e["id"] for e in s.latest(3)] == ["4", "3", "2"]


class FakeDynamo:
    """Minimal stand-in for the boto3 dynamodb client."""

    def __init__(self):
        self.items = []

    def put_item(self, TableName, Item):
        assert TableName == "tbl"
        self.items.append(Item)

    def query(self, TableName, KeyConditionExpression, ExpressionAttributeValues, ScanIndexForward, Limit):
        assert TableName == "tbl" and ScanIndexForward is False
        items = sorted(self.items, key=lambda i: i["sk"]["S"], reverse=True)[:Limit]
        return {"Items": items}


def test_dynamo_store_roundtrip():
    s = DynamoStore("tbl", client=FakeDynamo())
    a = new_entry("A", "first", "e")
    b = new_entry("B", "second", "e")
    b["created_at"] = "9999-01-01T00:00:00.000+00:00"
    s.add(a)
    s.add(b)
    got = s.latest(10)
    assert [e["name"] for e in got] == ["B", "A"]
    assert got[0]["message"] == "second"
