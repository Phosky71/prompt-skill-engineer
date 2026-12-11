"""SQLite connection management.

One connection is opened per application process. Transactions are explicit
(``BEGIN IMMEDIATE``) so writes are atomic and readers never observe partial
state. WAL mode keeps local reads available during writes.
"""

from __future__ import annotations

import sqlite3
from collections.abc import AsyncIterator, Sequence
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Self

import aiosqlite

from pse.domain.errors import PersistenceError

BUSY_TIMEOUT_LITERAL = "PRAGMA busy_timeout = 5000"
CONNECT_TIMEOUT_SECONDS = 10.0


class Database:
    """Async SQLite connection with explicit transaction control."""

    def __init__(self, connection: aiosqlite.Connection) -> None:
        self._connection = connection
        self._closed = False

    @classmethod
    async def connect(cls, path: Path) -> Self:
        """Open a database file, creating its parent directory."""
        if path.exists() and path.is_dir():
            raise PersistenceError(f"Database path is a directory: {path}")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            connection = await aiosqlite.connect(
                str(path),
                timeout=CONNECT_TIMEOUT_SECONDS,
                isolation_level=None,
            )
        except (OSError, sqlite3.Error) as exc:
            raise PersistenceError(f"Could not open SQLite database {path}: {exc}") from exc

        connection.row_factory = sqlite3.Row
        try:
            await connection.execute(BUSY_TIMEOUT_LITERAL)
            await connection.execute("PRAGMA foreign_keys = ON")
            await connection.execute("PRAGMA journal_mode = WAL")
            await connection.execute("PRAGMA synchronous = FULL")
            async with connection.execute("PRAGMA foreign_keys") as cursor:
                row = await cursor.fetchone()
            if row is None or int(row[0]) != 1:
                raise PersistenceError("SQLite foreign key enforcement could not be enabled")
        except (sqlite3.Error, OSError) as exc:
            await connection.close()
            raise PersistenceError(f"Could not configure SQLite database {path}: {exc}") from exc
        except BaseException:
            await connection.close()
            raise
        return cls(connection)

    @property
    def is_closed(self) -> bool:
        return self._closed

    async def close(self) -> None:
        if not self._closed:
            await self._connection.close()
            self._closed = True

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator[None]:
        """Run a write transaction atomically."""
        if self._connection.in_transaction:
            raise PersistenceError("Nested SQLite transactions are not supported")
        try:
            await self._connection.execute("BEGIN IMMEDIATE")
        except sqlite3.Error as exc:
            raise PersistenceError(f"Could not start a database transaction: {exc}") from exc
        try:
            yield
        except BaseException:
            await self._connection.rollback()
            raise
        else:
            try:
                await self._connection.commit()
            except sqlite3.Error as exc:
                raise PersistenceError(f"Could not commit a database transaction: {exc}") from exc

    async def execute(self, sql: str, parameters: Sequence[object] = ()) -> int:
        try:
            async with self._connection.execute(sql, tuple(parameters)) as cursor:
                return cursor.rowcount
        except sqlite3.Error as exc:
            raise PersistenceError(f"SQLite write failed: {exc}") from exc

    async def fetch_one(self, sql: str, parameters: Sequence[object] = ()) -> sqlite3.Row | None:
        try:
            async with self._connection.execute(sql, tuple(parameters)) as cursor:
                return await cursor.fetchone()
        except sqlite3.Error as exc:
            raise PersistenceError(f"SQLite query failed: {exc}") from exc

    async def fetch_all(self, sql: str, parameters: Sequence[object] = ()) -> list[sqlite3.Row]:
        try:
            async with self._connection.execute(sql, tuple(parameters)) as cursor:
                return list(await cursor.fetchall())
        except sqlite3.Error as exc:
            raise PersistenceError(f"SQLite query failed: {exc}") from exc

    async def execute_script(self, statements: Sequence[str]) -> None:
        """Execute statements inside the caller's transaction without committing."""
        for statement in statements:
            await self.execute(statement)
