from contextvars import ContextVar
from time import perf_counter

from sqlalchemy import event

_sql_box: ContextVar[list[int]] = ContextVar("sql_box")


def _tick(conn, cur, stmt, params, ctx, many) -> None:
    box = _sql_box.get(None)
    if box is not None:
        box[0] += 1


def install_sql_counter(sync_engine) -> None:
    event.listen(sync_engine, "before_cursor_execute", _tick)


def reset_counter() -> None:
    _sql_box.set([0])


def get_counter() -> int:
    box = _sql_box.get(None)
    return box[0] if box is not None else 0


def perf_timer():
    t0 = perf_counter()

    def elapsed_ms() -> float:
        return (perf_counter() - t0) * 1000

    return elapsed_ms