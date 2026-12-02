import asyncio

import pytest
from langgraph.types import Command

from agent.graph import build_graph
from mcp_server import db


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "t.db"))


async def local_call(name, args):
    return getattr(db, name)(**args)


def cfg(i):
    return {"configurable": {"thread_id": i}}


def test_read_runs_without_approval():
    g = build_graph(local_call)
    out = asyncio.run(g.ainvoke({"request": "get order 1"}, cfg("a")))
    assert out["status"] == "done" and out["result"]["customer"] == "Alice"


def test_write_pauses_then_executes_on_approval():
    g = build_graph(local_call)
    out = asyncio.run(g.ainvoke({"request": "set order 1 to shipped"}, cfg("b")))
    assert "__interrupt__" in out
    assert db.get_order(1)["status"] == "pending"
    out = asyncio.run(g.ainvoke(Command(resume=True), cfg("b")))
    assert out["status"] == "done" and db.get_order(1)["status"] == "shipped"


def test_rejection_blocks_write():
    g = build_graph(local_call)
    asyncio.run(g.ainvoke({"request": "set order 2 to cancelled"}, cfg("c")))
    out = asyncio.run(g.ainvoke(Command(resume=False), cfg("c")))
    assert out["status"] == "rejected" and db.get_order(2)["status"] == "processing"


def test_invalid_status_fails_safely():
    g = build_graph(local_call)
    asyncio.run(g.ainvoke({"request": "set order 1 to banana"}, cfg("d")))
    out = asyncio.run(g.ainvoke(Command(resume=True), cfg("d")))
    assert out["status"] == "failed" and "Invalid status" in out["error"]


def test_transient_error_is_retried():
    calls = {"n": 0}

    async def flaky(name, args):
        calls["n"] += 1
        if calls["n"] < 3:
            raise ConnectionError("boom")
        return getattr(db, name)(**args)

    g = build_graph(flaky)
    out = asyncio.run(g.ainvoke({"request": "get order 1"}, cfg("e")))
    assert out["status"] == "done" and calls["n"] == 3


def test_unknown_request_fails():
    g = build_graph(local_call)
    out = asyncio.run(g.ainvoke({"request": "hello there"}, cfg("f")))
    assert out["status"] == "failed"
