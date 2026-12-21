"""Ollama async streaming client & Unified Intent Router for Juno v2.

Strictly enforces rules.md AI & persona safety rules:
- Sends `think: false` (`THINK_OFF = True`), keeps `THINK_SWITCH = False` (never appends `/no_think`).
- Strips any `<think>...</think>` blocks cleanly (both batch and streaming).
- Modelfile Purity in Pure Chat: in `friend` mode with no action intent (`pure_chat`),
  sends NO Python system prompt and NO tool definitions so `Modelfile-juno-friend` speaks cleanly.
- Unified Intent Router attaches ONLY the 3-5 tools matching the detected category
  (`settings`, `workspace`, `ledger`) so `qwen3:4b` stays fast and accurate.
- Always passes explicit short IDs (`#1`, `#2`) alongside item names for safe edits and
  records an Undo snapshot for every AI mutation.
- Never includes phone numbers or hotlines, and keeps Juno in a supportive, non-clinical role.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, AsyncIterator, Literal

import httpx

from .db import JunoDatabase, VALID_THEMES
from .ledger import LedgerService, UndoManager

OLLAMA_BASE_URL = "http://localhost:11434"
THINK_OFF = True
THINK_SWITCH = False  # Never append `/no_think` per rules.md

IntentCategory = Literal["pure_chat", "settings", "workspace", "ledger"]

_THINK_RE = re.compile(r"<think>[\s\S]*?</think>", re.IGNORECASE)

_SETTINGS_PATTERNS = re.compile(
    r"\b("
    r"theme|palette|dark mode|light mode|film grain|grain|ambient|jelly|spring physics|"
    r"paul'?s blue|warm hue|golden shadows|far side|cool ambient|window sill|"
    r"raining paris|sleep mirage|japanese lantern|cherry bough|"
    r"change setting|set setting|switch theme|change theme|currency to"
    r")\b",
    re.IGNORECASE,
)

_WORKSPACE_PATTERNS = re.compile(
    r"\b("
    r"add (?:a )?task|create (?:a )?task|new task|complete task|finish task|mark (?:task )?#?\d+|"
    r"delete task|remove task|update task|reschedule task|gantt|my tasks|list tasks|"
    r"remind me|set (?:a )?reminder|add (?:a )?reminder|create (?:a )?reminder|my reminders|"
    r"schedule (?:a )?(?:task|meeting|reminder)|due (?:today|tomorrow|on \d{4}-\d{2}-\d{2})"
    r")\b",
    re.IGNORECASE,
)

_LEDGER_PATTERNS = re.compile(
    r"\b("
    r"record (?:an? )?(?:expense|income|transfer)|log (?:an? )?(?:expense|income)|"
    r"add (?:an? )?(?:expense|income)|spent|paid|bought|earned|received salary|"
    r"reverse (?:entry|ledger|transaction)|undo (?:entry|expense|income)|"
    r"ledger|accounting|budget summary|over budget|cash ?flow|forecast|runway|net worth|"
    r"balance|how much (?:did i spend|have i spent|income|will i have)"
    r")\b",
    re.IGNORECASE,
)


def strip_think_blocks(text: str) -> str:
    """Remove any `<think>...</think>` blocks cleanly."""
    cleaned = _THINK_RE.sub("", text or "")
    # Also guard against an unclosed trailing <think> tag if truncated.
    open_idx = cleaned.lower().find("<think>")
    if open_idx != -1:
        cleaned = cleaned[:open_idx]
    return cleaned.strip()


class ThinkStreamFilter:
    """Stateful incremental filter that strips `<think>...</think>` across streamed chunks."""

    def __init__(self) -> None:
        self._in_think = False
        self._buffer = ""

    def feed(self, chunk: str) -> str:
        if not chunk:
            return ""
        self._buffer += chunk
        output_parts: list[str] = []

        while self._buffer:
            lower = self._buffer.lower()
            if self._in_think:
                end_idx = lower.find("</think>")
                if end_idx != -1:
                    self._buffer = self._buffer[end_idx + len("</think>") :]
                    self._in_think = False
                    continue
                # Keep tail in case `</think>` spans chunks
                if len(self._buffer) > len("</think>"):
                    self._buffer = self._buffer[-len("</think>") :]
                break
            else:
                start_idx = lower.find("<think>")
                if start_idx != -1:
                    if start_idx > 0:
                        output_parts.append(self._buffer[:start_idx])
                    self._buffer = self._buffer[start_idx + len("<think>") :]
                    self._in_think = True
                    continue
                # Hold back possible partial `<think>` prefix at end of chunk
                hold = 0
                tag = "<think>"
                for n in range(min(len(tag) - 1, len(self._buffer)), 0, -1):
                    if lower.endswith(tag[:n]):
                        hold = n
                        break
                if hold:
                    output_parts.append(self._buffer[:-hold])
                    self._buffer = self._buffer[-hold:]
                else:
                    output_parts.append(self._buffer)
                    self._buffer = ""
                break

        return "".join(output_parts)

    def flush(self) -> str:
        if self._in_think:
            self._buffer = ""
            return ""
        rem = self._buffer
        self._buffer = ""
        return rem


def classify_intent(user_text: str, *, mode: str = "friend") -> IntentCategory:
    """Lightweight deterministic Unified Intent Router (0 LLM calls).

    In `friend` mode, defaults to `pure_chat` unless explicit action intent is detected
    so `Modelfile-juno-friend` speaks cleanly without injected prompts or tools.
    """
    text = (user_text or "").strip()
    if not text:
        return "pure_chat"

    if mode == "workspace":
        if _LEDGER_PATTERNS.search(text):
            return "ledger"
        return "workspace"

    if _LEDGER_PATTERNS.search(text):
        return "ledger"
    if _WORKSPACE_PATTERNS.search(text):
        return "workspace"
    if _SETTINGS_PATTERNS.search(text):
        return "settings"

    return "pure_chat"


# ------------------------------------------------------------------
# Category-Scoped Tool Definitions (3-5 tools max per category)
# ------------------------------------------------------------------
SETTINGS_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "set_theme",
            "description": "Switch Juno's active visual theme.",
            "parameters": {
                "type": "object",
                "properties": {
                    "theme": {
                        "type": "string",
                        "enum": list(VALID_THEMES),
                        "description": "Theme key (paul, warm, golden, far, cool, sill, paris, mirage, lantern, cherry).",
                    }
                },
                "required": ["theme"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_setting",
            "description": "Update a Juno preference such as grain, ambient, jelly, currency, or name.",
            "parameters": {
                "type": "object",
                "properties": {
                    "key": {
                        "type": "string",
                        "enum": ["grain", "ambient", "jelly", "currency", "name", "model"],
                    },
                    "value": {
                        "description": "New boolean or string value for the setting.",
                    },
                },
                "required": ["key", "value"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_settings",
            "description": "Read current Juno settings.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

WORKSPACE_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "create_task",
            "description": "Create a new task on the workspace Gantt chart and task list.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "start_date": {"type": "string", "description": "YYYY-MM-DD start date"},
                    "days": {"type": "integer", "description": "Duration in days (>= 1)"},
                    "notes": {"type": "string"},
                },
                "required": ["title"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "complete_task",
            "description": "Mark an existing task done or not done using its numeric short ID (#id).",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "integer", "description": "Numeric task ID (without #)."},
                    "done": {"type": "boolean"},
                },
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "update_task",
            "description": "Update title, start_date, or duration days for an existing task ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "integer"},
                    "title": {"type": "string"},
                    "start_date": {"type": "string"},
                    "days": {"type": "integer"},
                },
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "create_reminder",
            "description": "Schedule a reminder with title and ISO date/time.",
            "parameters": {
                "type": "object",
                "properties": {
                    "title": {"type": "string"},
                    "due_at": {"type": "string", "description": "ISO date/time e.g. 2026-12-17T09:00"},
                },
                "required": ["title", "due_at"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_workspace_items",
            "description": "List open tasks and reminders with their short #IDs.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
]

LEDGER_TOOLS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "record_ledger_entry",
            "description": "Record an income, expense, or transfer in the reversible accounting ledger.",
            "parameters": {
                "type": "object",
                "properties": {
                    "kind": {"type": "string", "enum": ["income", "expense", "transfer"]},
                    "amount": {"type": "number", "description": "Positive amount in major currency units (e.g. 250.50)."},
                    "description": {"type": "string"},
                    "category": {"type": "string"},
                    "account": {"type": "string"},
                    "payee": {"type": "string"},
                    "currency": {"type": "string", "description": "Optional 3-letter currency code (e.g. PHP, USD)."},
                    "entry_date": {"type": "string", "description": "YYYY-MM-DD"},
                },
                "required": ["kind", "amount", "description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "reverse_ledger_entry",
            "description": "Create an offsetting reversal entry for an existing ledger entry #ID.",
            "parameters": {
                "type": "object",
                "properties": {
                    "entry_id": {"type": "integer"},
                    "reason": {"type": "string"},
                },
                "required": ["entry_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_ledger_summary",
            "description": "Get total income, total expenses, net worth, account balances, and top budget alerts.",
            "parameters": {"type": "object", "properties": {}},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "list_ledger_entries",
            "description": "List recent ledger entries with optional search query or account filter.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "account": {"type": "string"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_cashflow_forecast",
            "description": "Get 30/60/90-day projected cash runway and current month budget alerts.",
            "parameters": {
                "type": "object",
                "properties": {
                    "days": {"type": "integer", "description": "Forecast horizon in days (default 60)."},
                },
            },
        },
    },
]


def tools_for_intent(intent: IntentCategory) -> list[dict[str, Any]]:
    if intent == "settings":
        return SETTINGS_TOOLS
    if intent == "workspace":
        return WORKSPACE_TOOLS
    if intent == "ledger":
        return LEDGER_TOOLS
    return []


def build_action_system_prompt(intent: IntentCategory, db: JunoDatabase) -> str | None:
    """Build a concise system prompt ONLY for action intents.

    Returns None for `pure_chat` so `Modelfile-juno-friend` remains completely untouched.
    """
    if intent == "pure_chat":
        return None

    today_str = datetime.now().strftime("%Y-%m-%d")
    name = str(db.get_setting("name", "Juno"))

    if intent == "settings":
        settings = db.get_all_settings()
        return (
            f"You are {name}'s local settings assistant. Call the matching settings tool when asked "
            f"to change themes or UI toggles. Keep replies concise (1-2 sentences). "
            f"Current theme: {settings.get('theme')}, grain: {settings.get('grain')}, "
            f"ambient: {settings.get('ambient')}, jelly: {settings.get('jelly')}."
        )

    if intent == "workspace":
        tasks = db.list_tasks(include_done=False)
        reminders = db.list_reminders(include_done=False)
        task_lines = "\n".join(
            f"- #{t['id']} {t['title']} (start {t['start_date']}, {t['days']}d)" for t in tasks[:20]
        ) or "none"
        rem_lines = "\n".join(
            f"- #{r['id']} {r['title']} (due {r['due_at']})" for r in reminders[:15]
        ) or "none"
        return (
            f"You are {name}'s workspace assistant. Today is {today_str}. "
            "Keep replies concise (1-2 sentences). Always call the matching tool before confirming "
            "a task or reminder change, and reference items using their short #ID.\n"
            f"Open tasks:\n{task_lines}\n"
            f"Open reminders:\n{rem_lines}"
        )

    if intent == "ledger":
        ledger = LedgerService(db)
        entries = ledger.list_entries(include_reversed=False)[:15]
        lines = "\n".join(
            f"- #{e['id']} [{e['kind']}] {e['currency']} {e['amount_cents'] / 100:.2f} — {e['description']} ({e['category']})"
            for e in entries
        ) or "none"
        return (
            f"You are {name}'s offline accounting assistant. Today is {today_str}. "
            "Keep replies concise (1-2 sentences). Always call the ledger tool to record or reverse "
            "entries, referencing existing entries by their short #ID.\n"
            f"Active ledger entries:\n{lines}"
        )

    return None


class ToolExecutor:
    """Executes routed tool calls against JunoDatabase + LedgerService and records Undo snapshots."""

    def __init__(self, db: JunoDatabase, ledger: LedgerService | None = None, undo: UndoManager | None = None) -> None:
        self.db = db
        self.undo = undo or UndoManager(db)
        self.ledger = ledger or LedgerService(db, self.undo)

    def execute(self, tool_name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        args = arguments or {}
        if tool_name == "set_theme":
            theme = str(args.get("theme", "")).strip().lower()
            if theme not in VALID_THEMES:
                return {"ok": False, "error": f"Unknown theme '{theme}'. Valid: {', '.join(VALID_THEMES)}"}
            prev = self.db.get_setting("theme", "paul")
            updated = self.db.set_setting("theme", theme)
            undo_rec = self.undo.record(
                action="update",
                entity_type="setting",
                entity_id="theme",
                summary=f"Changed theme from {prev} to {theme}",
                before={"existed": True, "value": prev},
                after={"value": theme},
            )
            return {"ok": True, "setting": updated, "undo_id": undo_rec["id"]}

        if tool_name == "update_setting":
            allowed_keys = {"theme", "name", "model", "grain", "bg_mode", "jelly", "currency"}
            key = str(args.get("key", "")).strip()
            if key not in allowed_keys:
                raise ValueError(f"Setting '{key}' is not editable via AI tool. Allowed: {sorted(allowed_keys)}")
            value = args.get("value")
            prev = self.db.get_setting(key, None)
            existed = prev is not None
            updated = self.db.set_setting(key, value)
            undo_rec = self.undo.record(
                action="update",
                entity_type="setting",
                entity_id=key,
                summary=f"Updated setting '{key}' to {value}",
                before={"existed": existed, "value": prev},
                after={"value": value},
            )
            return {"ok": True, "setting": updated, "undo_id": undo_rec["id"]}

        if tool_name == "get_settings":
            return {"ok": True, "settings": self.db.get_all_settings()}

        if tool_name == "create_task":
            task = self.db.create_task(
                str(args["title"]),
                start_date=args.get("start_date"),
                days=int(args.get("days", 1)),
                notes=str(args.get("notes", "")),
            )
            undo_rec = self.undo.record(
                action="create",
                entity_type="task",
                entity_id=task["id"],
                summary=f"Created task #{task['id']}: {task['title']}",
                before=None,
                after=task,
            )
            return {"ok": True, "task": task, "undo_id": undo_rec["id"]}

        if tool_name == "complete_task":
            task_id = int(args["task_id"])
            before = self.db.get_task(task_id)
            if before is None:
                return {"ok": False, "error": f"Task #{task_id} not found."}
            done = bool(args.get("done", True))
            after = self.db.update_task(task_id, done=done)
            undo_rec = self.undo.record(
                action="update",
                entity_type="task",
                entity_id=task_id,
                summary=f"Marked task #{task_id} ({before['title']}) {'done' if done else 'open'}",
                before=before,
                after=after,
            )
            return {"ok": True, "task": after, "undo_id": undo_rec["id"]}

        if tool_name == "update_task":
            task_id = int(args["task_id"])
            before = self.db.get_task(task_id)
            if before is None:
                return {"ok": False, "error": f"Task #{task_id} not found."}
            after = self.db.update_task(
                task_id,
                title=args.get("title"),
                start_date=args.get("start_date"),
                days=args.get("days"),
            )
            undo_rec = self.undo.record(
                action="update",
                entity_type="task",
                entity_id=task_id,
                summary=f"Updated task #{task_id}: {after['title']}",
                before=before,
                after=after,
            )
            return {"ok": True, "task": after, "undo_id": undo_rec["id"]}

        if tool_name == "create_reminder":
            rem = self.db.create_reminder(str(args["title"]), str(args["due_at"]))
            undo_rec = self.undo.record(
                action="create",
                entity_type="reminder",
                entity_id=rem["id"],
                summary=f"Created reminder #{rem['id']}: {rem['title']}",
                before=None,
                after=rem,
            )
            return {"ok": True, "reminder": rem, "undo_id": undo_rec["id"]}

        if tool_name == "list_workspace_items":
            return {
                "ok": True,
                "tasks": self.db.list_tasks(include_done=False),
                "reminders": self.db.list_reminders(include_done=False),
            }

        if tool_name == "record_ledger_entry":
            amount_cents = int(round(float(args["amount"]) * 100))
            entry = self.ledger.record_entry(
                kind=str(args["kind"]),
                amount_cents=amount_cents,
                description=str(args["description"]),
                category=str(args.get("category", "")),
                account=str(args.get("account", "")),
                payee=str(args.get("payee", "")),
                currency=args.get("currency"),
                entry_date=args.get("entry_date"),
                record_undo=True,
            )
            recent_undo = self.undo.list_entries(limit=1)
            return {"ok": True, "entry": entry, "undo_id": recent_undo[0]["id"] if recent_undo else None}

        if tool_name == "reverse_ledger_entry":
            reversal = self.ledger.reverse_entry(
                int(args["entry_id"]),
                reason=str(args.get("reason", "")),
                record_undo=True,
            )
            recent_undo = self.undo.list_entries(limit=1)
            return {"ok": True, "reversal": reversal, "undo_id": recent_undo[0]["id"] if recent_undo else None}

        if tool_name == "get_ledger_summary":
            ym = datetime.now().strftime("%Y-%m")
            budgets = self.ledger.get_budget_progress(month_ym=ym)
            alerts = [b for b in budgets.get("items", []) if b.get("overspent") or b.get("percent_used", 0) >= 80]
            return {"ok": True, "summary": self.ledger.summarize(), "budget_alerts": alerts}

        if tool_name == "list_ledger_entries":
            q = str(args.get("query", "")).strip()
            acct = str(args.get("account", "")).strip()
            if q or acct:
                rows = self.ledger.query_entries(q=q, account=acct, include_reversed=True)[:25]
            else:
                rows = self.ledger.list_entries(include_reversed=True)[:25]
            return {"ok": True, "entries": rows}

        if tool_name == "get_cashflow_forecast":
            from .ledger_automation import LedgerAutomationService

            days = max(7, min(365, int(args.get("days", 60))))
            auto = LedgerAutomationService(self.db, self.ledger)
            fc = auto.cashflow_forecast(days=days)
            ym = datetime.now().strftime("%Y-%m")
            buds = self.ledger.get_budget_progress(month_ym=ym)
            return {
                "ok": True,
                "forecast": {
                    "horizon_days": fc["horizon_days"],
                    "starting_cash_cents": fc["starting_cash_cents"],
                    "day_30_cents": fc["day_30_cents"],
                    "day_60_cents": fc["day_60_cents"],
                    "day_90_cents": fc["day_90_cents"],
                    "ending_cash_cents": fc["ending_cash_cents"],
                    "lowest_cash_cents": fc["lowest_cash_cents"],
                },
                "budgets": buds,
            }

        return {"ok": False, "error": f"Unknown tool: {tool_name}"}


@dataclass
class ChatTurnResult:
    intent: IntentCategory
    content: str
    tool_events: list[dict[str, Any]]
    undo_ids: list[int]


class OllamaClient:
    """Async offline Ollama client with `think: false`, `<think>` stripping, and intent routing."""

    def __init__(
        self,
        *,
        base_url: str = OLLAMA_BASE_URL,
        model: str = "qwen3:4b",
        think_off: bool = THINK_OFF,
        transport: httpx.AsyncBaseTransport | None = None,
        timeout: float = 120.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.think_off = think_off
        self._transport = transport
        self._timeout = timeout

    def _client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(
            base_url=self.base_url,
            transport=self._transport,
            timeout=self._timeout,
        )

    def build_chat_payload(
        self,
        messages: list[dict[str, Any]],
        *,
        intent: IntentCategory,
        db: JunoDatabase | None = None,
        stream: bool = True,
        model: str | None = None,
    ) -> dict[str, Any]:
        """Build the Ollama `/api/chat` request payload following rules.md strictly.

        - Pure chat (`intent == "pure_chat"`): NO system prompt, NO `tools` key.
        - Action intents: concise system prompt + only the 3-5 relevant tools.
        - Always sets `think: false` when `think_off` is True and NEVER appends `/no_think`.
        """
        outbound_messages: list[dict[str, Any]] = []
        if intent != "pure_chat" and db is not None:
            sys_prompt = build_action_system_prompt(intent, db)
            if sys_prompt:
                outbound_messages.append({"role": "system", "content": sys_prompt})

        # Never modify user text with `/no_think` (THINK_SWITCH = False)
        for msg in messages:
            outbound_messages.append(dict(msg))

        payload: dict[str, Any] = {
            "model": model or self.model,
            "stream": stream,
            "messages": outbound_messages,
        }
        if self.think_off:
            payload["think"] = False

        tools = tools_for_intent(intent)
        if tools:
            payload["tools"] = tools

        return payload

    async def list_models(self) -> list[str]:
        async with self._client() as client:
            res = await client.get("/api/tags")
            res.raise_for_status()
            data = res.json()
            return [str(m.get("name", "")) for m in data.get("models", []) if m.get("name")]

    async def stream_chat(
        self,
        messages: list[dict[str, Any]],
        *,
        intent: IntentCategory = "pure_chat",
        db: JunoDatabase | None = None,
        model: str | None = None,
    ) -> AsyncIterator[str]:
        """Stream assistant text tokens from Ollama `/api/chat`, stripping any `<think>` blocks."""
        payload = self.build_chat_payload(messages, intent=intent, db=db, stream=True, model=model)
        think_filter = ThinkStreamFilter()

        async with self._client() as client:
            async with client.stream("POST", "/api/chat", json=payload) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    packet = json.loads(line)
                    if packet.get("error"):
                        raise RuntimeError(str(packet["error"]))
                    delta = str(packet.get("message", {}).get("content", ""))
                    if delta:
                        cleaned = think_filter.feed(delta)
                        if cleaned:
                            yield cleaned
                    if packet.get("done"):
                        break

        tail = think_filter.flush()
        if tail:
            yield tail

    async def run_routed_turn(
        self,
        user_text: str,
        history: list[dict[str, Any]],
        db: JunoDatabase,
        *,
        mode: str = "friend",
        model: str | None = None,
        max_tool_rounds: int = 4,
    ) -> ChatTurnResult:
        """Route user message, run tool calls if needed (recording Undo snapshots), and return clean reply."""
        intent = classify_intent(user_text, mode=mode)
        conversation = [*history[-20:], {"role": "user", "content": user_text}]

        if intent == "pure_chat":
            chunks: list[str] = []
            async for token in self.stream_chat(conversation, intent="pure_chat", db=None, model=model):
                chunks.append(token)
            return ChatTurnResult(
                intent="pure_chat",
                content=strip_think_blocks("".join(chunks)),
                tool_events=[],
                undo_ids=[],
            )

        executor = ToolExecutor(db)
        payload = self.build_chat_payload(conversation, intent=intent, db=db, stream=False, model=model)
        working_messages = list(payload["messages"])
        tool_events: list[dict[str, Any]] = []
        undo_ids: list[int] = []
        final_text = ""

        async with self._client() as client:
            for _ in range(max_tool_rounds):
                req_body = {**payload, "messages": working_messages, "stream": False}
                res = await client.post("/api/chat", json=req_body)
                res.raise_for_status()
                body = res.json()
                if body.get("error"):
                    raise RuntimeError(str(body["error"]))
                message = body.get("message", {})
                tool_calls = message.get("tool_calls") or []
                if tool_calls:
                    working_messages.append(message)
                    for call in tool_calls:
                        fn = call.get("function", {})
                        name = str(fn.get("name", ""))
                        raw_args = fn.get("arguments", {})
                        try:
                            args = json.loads(raw_args) if isinstance(raw_args, str) else dict(raw_args or {})
                            if not isinstance(args, dict):
                                raise ValueError("Tool arguments must be a JSON object.")
                            result = executor.execute(name, args)
                        except Exception as exc:
                            args = raw_args if isinstance(raw_args, dict) else {"raw": str(raw_args)}
                            result = {"ok": False, "error": str(exc) or type(exc).__name__}
                        tool_events.append({"tool": name, "arguments": args, "result": result})
                        if result.get("undo_id") is not None:
                            undo_ids.append(int(result["undo_id"]))
                        working_messages.append(
                            {"role": "tool", "tool_name": name, "content": json.dumps(result)}
                        )
                else:
                    final_text = strip_think_blocks(str(message.get("content", "")))
                    break

        return ChatTurnResult(
            intent=intent,
            content=final_text or "Done.",
            tool_events=tool_events,
            undo_ids=undo_ids,
        )
