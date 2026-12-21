"""Unit tests for backend.core.ollama (streaming, <think> stripping, intent router, and Modelfile purity)."""

import asyncio
import json
from pathlib import Path

import httpx

from backend.core.db import JunoDatabase
from backend.core.ledger import LedgerService, UndoManager
from backend.core.ollama import (
    THINK_OFF,
    THINK_SWITCH,
    OllamaClient,
    ThinkStreamFilter,
    classify_intent,
    strip_think_blocks,
    tools_for_intent,
)


def test_think_constants_and_stripping():
    assert THINK_OFF is True
    assert THINK_SWITCH is False

    raw = "<think>internal chain of thought</think>Hello! I am glad you reached out."
    assert strip_think_blocks(raw) == "Hello! I am glad you reached out."

    # Streaming filter handles <think> tags split across arbitrary chunk boundaries
    filt = ThinkStreamFilter()
    chunks = ["Hi ", "<thi", "nk>secret ", "reasoning</th", "ink>there!"]
    out = "".join(filt.feed(c) for c in chunks) + filt.flush()
    assert out == "Hi there!"


def test_unified_intent_router_and_tool_scoping():
    assert classify_intent("I had a long day and just want to talk.", mode="friend") == "pure_chat"
    assert classify_intent("Switch theme to Cherry Bough", mode="friend") == "settings"
    assert classify_intent("Add a task to finish the Gantt chart tomorrow", mode="friend") == "workspace"
    assert classify_intent("I spent 350 on groceries today, record an expense", mode="friend") == "ledger"

    assert len(tools_for_intent("pure_chat")) == 0
    assert 3 <= len(tools_for_intent("settings")) <= 5
    assert 3 <= len(tools_for_intent("workspace")) <= 5
    assert 3 <= len(tools_for_intent("ledger")) <= 5


def test_modelfile_purity_in_pure_chat(tmp_path: Path):
    db = JunoDatabase(tmp_path / "purity.db")
    client = OllamaClient(model="juno_1")

    payload = client.build_chat_payload(
        [{"role": "user", "content": "Hey Juno, I feel a little tired today."}],
        intent="pure_chat",
        db=db,
        stream=True,
    )
    # rules.md: NO system prompt, NO tools, think=False, NEVER append /no_think
    assert payload["think"] is False
    assert "tools" not in payload
    assert all(m["role"] != "system" for m in payload["messages"])
    assert "/no_think" not in payload["messages"][0]["content"]


def test_async_streaming_and_tool_execution_with_undo(tmp_path: Path):
    db = JunoDatabase(tmp_path / "ollama.db")
    undo = UndoManager(db)
    ledger = LedgerService(db, undo)

    captured_requests: list[dict] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        captured_requests.append(body)

        # Case 1: Pure chat streaming with embedded <think> block
        if body.get("stream") is True:
            ndjson = "\n".join(
                [
                    json.dumps({"message": {"role": "assistant", "content": "<think>quietly thinking"}, "done": False}),
                    json.dumps({"message": {"role": "assistant", "content": "</think>Take a slow breath."}, "done": False}),
                    json.dumps({"message": {"role": "assistant", "content": " I am right here."}, "done": True}),
                ]
            )
            return httpx.Response(200, content=ndjson.encode("utf-8"))

        # Case 2: Action turn with tool call followed by final confirmation
        has_tool_reply = any(m.get("role") == "tool" for m in body["messages"])
        if not has_tool_reply:
            return httpx.Response(
                200,
                json={
                    "message": {
                        "role": "assistant",
                        "content": "",
                        "tool_calls": [
                            {
                                "function": {
                                    "name": "record_ledger_entry",
                                    "arguments": {
                                        "kind": "expense",
                                        "amount": 240.0,
                                        "description": "Coffee and bread",
                                        "category": "Dining",
                                    },
                                }
                            }
                        ],
                    }
                },
            )
        return httpx.Response(
            200,
            json={"message": {"role": "assistant", "content": "<think>ok</think>Logged PHP 240.00 for Coffee and bread."}},
        )

    transport = httpx.MockTransport(handler)
    client = OllamaClient(model="qwen3:4b", transport=transport)

    async def run_both():
        pure = await client.run_routed_turn("I just want to unwind tonight.", [], db, mode="friend")
        action = await client.run_routed_turn("I spent 240 on coffee and bread, log expense.", [], db, mode="friend")
        return pure, action

    pure_res, action_res = asyncio.run(run_both())

    # Verify Pure Chat purity & <think> stripping
    assert pure_res.intent == "pure_chat"
    assert pure_res.content == "Take a slow breath. I am right here."
    assert pure_res.tool_events == []
    assert "tools" not in captured_requests[0]
    assert captured_requests[0]["think"] is False

    # Verify Routed Ledger Tool Execution + Undo Snapshot
    assert action_res.intent == "ledger"
    assert action_res.content == "Logged PHP 240.00 for Coffee and bread."
    assert len(action_res.tool_events) == 1
    assert len(action_res.undo_ids) == 1
    assert ledger.summarize()["total_expense_cents"] == 24000

    # 1-click Undo reverts the AI-created ledger entry cleanly
    undo.undo_by_id(action_res.undo_ids[0])
    assert ledger.summarize()["total_expense_cents"] == 0
