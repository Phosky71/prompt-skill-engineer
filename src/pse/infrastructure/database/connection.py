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
from pse.domain.i18n import t
from pse.infrastructure.permissions import restrict_file

BUSY_TIMEOUT_LITERAL = "PRAGMA busy_timeout = 5000"
CONNECT_TIMEOUT_SECONDS = 10.0


def _connect_failure(path: Path, error: BaseException) -> PersistenceError:
    detail = str(error)
    lowered = detail.lower()
    if "malformed" in lowered or "not a database" in lowered or "corrupt" in lowered:
        return PersistenceError(
            f"The SQLite database at {path} is corrupted or is not a PSE database: "
            f"{detail}. No data was changed. Restore a backup or run `pse doctor`."
        )
    return PersistenceError(f"Could not configure SQLite database {path}: {detail}")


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
            async with connection.execute(
                t("extra5.infrastructure.database.connection.Database.connect.001")
            ) as cursor:
                check = await cursor.fetchone()
            if check is None or str(check[0]) != "ok":
                raise PersistenceError(
                    f"The SQLite database at {path} failed its integrity check: "
                    f"{check[0] if check else 'no result'}. No data was changed. "
                    "Restore a backup or run `pse doctor`."
                )
        except (sqlite3.Error, OSError) as exc:
            await connection.close()
            raise _connect_failure(path, exc) from exc
        except BaseException:
            await connection.close()
            raise
        restrict_file(path)
        return cls(connection)

    @classmethod
    async def connect_read_only(cls, path: Path, *, immutable: bool | None = None) -> Self:
        """Open an existing database without creating or writing anything.

        SQLite may create ``-wal``/``-shm`` sidecars when opening a WAL database
        read-only. When there is no pending WAL, ``immutable=1`` avoids that and
        keeps the data directory untouched. With a pending WAL the normal
        read-only mode is required to see committed frames.
        """
        if not path.is_file():
            raise PersistenceError(f"Database file does not exist: {path}")
        if immutable is None:
            wal = path.with_name(path.name + "-wal")
            immutable = not (wal.is_file() and wal.stat().st_size > 0)
        uri = f"{path.as_uri()}?mode=ro"
        if immutable:
            uri += "&immutable=1"
        try:
            connection = await aiosqlite.connect(
                uri,
                uri=True,
                timeout=CONNECT_TIMEOUT_SECONDS,
                isolation_level=None,
            )
        except (OSError, sqlite3.Error) as exc:
            raise _connect_failure(path, exc) from exc
        connection.row_factory = sqlite3.Row
        try:
            await connection.execute(BUSY_TIMEOUT_LITERAL)
            await connection.execute("PRAGMA query_only = ON")
            await connection.execute("PRAGMA foreign_keys = ON")
            async with connection.execute(
                t("extra5.infrastructure.database.connection.Database.connect_read_only.001")
            ) as cursor:
                check = await cursor.fetchone()
            if check is None or str(check[0]) != "ok":
                raise PersistenceError(
                    f"The SQLite database at {path} failed its integrity check: "
                    f"{check[0] if check else 'no result'}. No data was changed."
                )
        except (sqlite3.Error, OSError) as exc:
            await connection.close()
            raise _connect_failure(path, exc) from exc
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

    async def execute_many(self, sql: str, rows: Sequence[Sequence[object]]) -> int:
        """Execute one statement for many parameter rows inside the caller's scope."""
        if not rows:
            return 0
        try:
            async with self._connection.executemany(sql, [tuple(row) for row in rows]) as cursor:
                return cursor.rowcount
        except sqlite3.Error as exc:
            raise PersistenceError(f"SQLite bulk write failed: {exc}") from exc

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
