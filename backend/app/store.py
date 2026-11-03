"""状態の保存。Lambda では DynamoDB、ローカルではメモリを使う。

環境変数 BATTOEN_TABLE が設定されていれば DynamoDB、なければメモリ。
"""

import json
import os
from typing import Protocol


class Store(Protocol):
    def put(self, key: str, value: dict) -> None: ...

    def get(self, key: str) -> dict | None: ...


class MemoryStore:
    def __init__(self) -> None:
        self._items: dict[str, dict] = {}

    def put(self, key: str, value: dict) -> None:
        self._items[key] = value

    def get(self, key: str) -> dict | None:
        return self._items.get(key)


class DynamoStore:
    def __init__(self, table_name: str) -> None:
        import boto3

        self._table = boto3.resource(
            "dynamodb", region_name=os.environ.get("AWS_REGION", "ap-northeast-1")
        ).Table(table_name)

    def put(self, key: str, value: dict) -> None:
        self._table.put_item(Item={"pk": key, "body": json.dumps(value, ensure_ascii=False)})

    def get(self, key: str) -> dict | None:
        item = self._table.get_item(Key={"pk": key}).get("Item")
        return json.loads(item["body"]) if item else None


def create_store() -> Store:
    table = os.environ.get("BATTOEN_TABLE")
    return DynamoStore(table) if table else MemoryStore()
