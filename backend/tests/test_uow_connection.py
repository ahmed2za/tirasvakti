from typing import cast

import pytest
from sqlalchemy import Engine

from tirasvakti.adapters.db.uow import SqlUnitOfWork


class BrokenConnection:
    closed = False

    def begin(self) -> None:
        raise ConnectionError("server went away")

    def close(self) -> None:
        self.closed = True


class OneConnectionEngine:
    def __init__(self) -> None:
        self.conn = BrokenConnection()

    def connect(self) -> BrokenConnection:
        return self.conn


def test_connection_is_closed_when_begin_fails() -> None:
    engine = OneConnectionEngine()
    with pytest.raises(ConnectionError), SqlUnitOfWork(cast(Engine, engine)):
        pass
    assert engine.conn.closed
