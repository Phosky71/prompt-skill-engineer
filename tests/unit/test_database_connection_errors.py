from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any

import pytest

from pse.domain.errors import PersistenceError
from pse.infrastructure.database import connection as connection_module
from pse.infrastructure.database.connection import Database, _connect_failure


class StubCursor:
    def __init__(self, row: tuple[object, ...] | None = None) -> None:
        self._row = row
        self.rowcount = 1

    def __await__(self) -> Any:
        async def _self() -> StubCursor:
            return self

        return _self().__await__()

    async def __aenter__(self) -> StubCursor:
        return self

    async def __aexit__(self, *args: object) -> bool:
        return False

    async def fetchone(self) -> tuple[object, ...] | None:
        return self._row

    async def fetchall(self) -> list[tuple[object, ...]]:
        return [] if self._row is None else [self._row]


class StubConnection:
    def __init__(self, handler: Any) -> None:
        self.handler = handler
        self.row_factory: Any = None
        self.in_transaction = False
        self.closed = False
        self.commits = 0
        self.rollbacks = 0

    def execute(self, sql: str, parameters: object = ()) -> StubCursor:
        return self.handler(sql, parameters)

    def executemany(self, sql: str, rows: object = ()) -> StubCursor:
        return self.handler(sql, rows)

    async def commit(self) -> None:
        self.commits += 1

    async def rollback(self) -> None:
        self.rollbacks += 1

    async def close(self) -> None:
        self.closed = True


def _connect_stub(monkeypatch: pytest.MonkeyPatch, handler: Any) -> StubConnection:
    connection = StubConnection(handler)

    async def fake_connect(*args: object, **kwargs: object) -> StubConnection:
        return connection

    monkeypatch.setattr(connection_module.aiosqlite, "connect", fake_connect)
    return connection


def _rows_by_sql(
    sql: str = "", *args: object, foreign: tuple[object, ...] | None = (1,), check: str = "ok"
) -> StubCursor:
    if sql == "PRAGMA foreign_keys = ON":
        return StubCursor()
    if sql.startswith("PRAGMA quick_check") or sql.startswith("PRAGMA integrity_check"):
        return StubCursor((check,))
    if sql == "PRAGMA foreign_keys":
        return StubCursor(foreign)
    return StubCursor()


@pytest.mark.asyncio
async def test_connect_failures_and_configuration_errors(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    malformed = _connect_failure(tmp_path, sqlite3.DatabaseError("malformed"))
    assert "corrupted" in str(malformed)
    assert "Could not configure" in str(_connect_failure(tmp_path, OSError("x")))

    async def fail_connect(*args: object, **kwargs: object) -> object:
        raise OSError("disk unavailable")

    monkeypatch.setattr(connection_module.aiosqlite, "connect", fail_connect)
    with pytest.raises(PersistenceError, match="Could not open"):
        await Database.connect(tmp_path / "db.sqlite3")
    with pytest.raises(PersistenceError, match="Could not (open|configure)"):
        (tmp_path / "existing.sqlite3").write_bytes(b"x")
        await Database.connect_read_only(tmp_path / "existing.sqlite3")

    monkeypatch.undo()
    connection = _connect_stub(monkeypatch, _rows_by_sql)
    db = await Database.connect(tmp_path / "ok.sqlite3")
    assert db.is_closed is False

    connection = _connect_stub(monkeypatch, lambda sql, params=(): _rows_by_sql(sql, foreign=(0,)))
    with pytest.raises(PersistenceError, match="foreign key"):
        await Database.connect(tmp_path / "fk.sqlite3")
    assert connection.closed is True

    connection = _connect_stub(
        monkeypatch,
        lambda sql, params=(): (
            (_ for _ in ()).throw(sqlite3.OperationalError("boom"))
            if sql == "PRAGMA foreign_keys = ON"
            else _rows_by_sql(sql)
        ),
    )
    with pytest.raises(PersistenceError, match="Could not configure"):
        await Database.connect(tmp_path / "configure.sqlite3")
    assert connection.closed is True

    connection = _connect_stub(
        monkeypatch, lambda sql, params=(): _rows_by_sql(sql, check="corrupt")
    )
    with pytest.raises(PersistenceError, match="integrity check"):
        await Database.connect(tmp_path / "integrity.sqlite3")
    assert connection.closed is True

    connection = _connect_stub(
        monkeypatch,
        lambda sql, params=(): (_ for _ in ()).throw(KeyboardInterrupt()),
    )
    with pytest.raises(KeyboardInterrupt):
        await Database.connect(tmp_path / "interrupt.sqlite3")
    assert connection.closed is True

    existing = tmp_path / "readonly.sqlite3"
    existing.write_bytes(b"x")
    connection = _connect_stub(monkeypatch, lambda sql, params=(): _rows_by_sql(sql, check="bad"))
    with pytest.raises(PersistenceError, match="integrity check"):
        await Database.connect_read_only(existing)
    assert connection.closed is True

    connection = _connect_stub(
        monkeypatch,
        lambda sql, params=(): (_ for _ in ()).throw(sqlite3.OperationalError("config")),
    )
    with pytest.raises(PersistenceError, match="Could not configure"):
        await Database.connect_read_only(existing)
    assert connection.closed is True

    connection = _connect_stub(
        monkeypatch,
        lambda sql, params=(): (_ for _ in ()).throw(KeyboardInterrupt()),
    )
    with pytest.raises(KeyboardInterrupt):
        await Database.connect_read_only(existing)
    assert connection.closed is True


@pytest.mark.asyncio
async def test_database_operation_errors_and_transaction_edges() -> None:
    connection = StubConnection(
        lambda sql, params=(): (_ for _ in ()).throw(sqlite3.OperationalError("fail"))
    )
    db = Database(connection)  # type: ignore[arg-type]
    with pytest.raises(PersistenceError, match="SQLite write failed"):
        await db.execute("UPDATE x")
    with pytest.raises(PersistenceError, match="SQLite bulk write failed"):
        await db.execute_many("INSERT INTO x VALUES (?)", [[1]])
    assert await db.execute_many("INSERT INTO x VALUES (?)", []) == 0
    with pytest.raises(PersistenceError, match="SQLite query failed"):
        await db.fetch_one("SELECT 1")
    with pytest.raises(PersistenceError, match="SQLite query failed"):
        await db.fetch_all("SELECT 1")
    with pytest.raises(PersistenceError, match="Could not start"):
        async with db.transaction():
            pass

    connection.in_transaction = True
    with pytest.raises(PersistenceError, match="Nested"):
        async with db.transaction():
            pass
    connection.in_transaction = False
    await db.close()
    await db.close()
    assert connection.closed is True

    connection = StubConnection(lambda sql, params=(): StubCursor())

    async def fail_commit() -> None:
        raise sqlite3.OperationalError("commit")

    connection.commit = fail_commit  # type: ignore[method-assign]
    db = Database(connection)  # type: ignore[arg-type]
    with pytest.raises(PersistenceError, match="Could not commit"):
        async with db.transaction():
            pass
    assert connection.rollbacks == 0
