"""Background asyncio reminder ticker with native Windows notification hook.

Checks SQLite `reminders` periodically (`done = 0 AND notified = 0 AND due_at <= now`),
marks due reminders as `notified = 1` atomically, fires a desktop notification callback
(e.g. `pystray` native Windows toast even when minimized to tray), and keeps a small
in-memory list of recently fired alerts for Web mode polling.
"""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import datetime
from typing import Any, Callable

from .db import JunoDatabase


def _local_now_iso() -> str:
    """Return local ISO timestamp matching HTML datetime-local format (`YYYY-MM-DDTHH:MM`)."""
    return datetime.now().strftime("%Y-%m-%dT%H:%M:%S")


def _normalize_due(due_at: str) -> str:
    """Normalize reminder `due_at` strings so lexicographical comparison works cleanly."""
    s = (due_at or "").strip().replace(" ", "T")
    if len(s) == 10:  # YYYY-MM-DD
        return f"{s}T00:00:00"
    if len(s) == 16:  # YYYY-MM-DDTHH:MM
        return f"{s}:00"
    return s[:19]


class ReminderTicker:
    """Background asyncio ticker that fires notifications for due reminders."""

    def __init__(
        self,
        db: JunoDatabase,
        *,
        interval_seconds: float = 15.0,
        on_due: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.db = db
        self.interval_seconds = max(0.5, float(interval_seconds))
        self._on_due = on_due
        self._task: asyncio.Task[None] | None = None
        self._running = False
        self._recent: deque[dict[str, Any]] = deque(maxlen=25)

    def set_notifier(self, callback: Callable[[dict[str, Any]], None] | None) -> None:
        """Attach or replace the native desktop notification callback (e.g. from pystray)."""
        self._on_due = callback

    def recent_notifications(self) -> list[dict[str, Any]]:
        return list(self._recent)

    def check_due_once(self, *, now_iso: str | None = None) -> list[dict[str, Any]]:
        """Synchronously inspect due unnotified reminders, mark notified, and dispatch callback."""
        now_cmp = _normalize_due(now_iso or _local_now_iso())
        open_reminders = self.db.list_reminders(workspace_id=None, include_done=False)
        fired: list[dict[str, Any]] = []

        for rem in open_reminders:
            if int(rem.get("notified", 0)) == 1:
                continue
            due_cmp = _normalize_due(str(rem.get("due_at", "")))
            if due_cmp and due_cmp <= now_cmp:
                updated = self.db.update_reminder(int(rem["id"]), notified=True)
                record = updated or {**rem, "notified": 1}
                event = {
                    "id": record["id"],
                    "title": record["title"],
                    "due_at": record["due_at"],
                    "fired_at": now_cmp,
                }
                self._recent.appendleft(event)
                fired.append(event)
                if self._on_due is not None:
                    try:
                        self._on_due(event)
                    except Exception:
                        pass
        return fired

    async def _loop(self) -> None:
        while self._running:
            try:
                await asyncio.to_thread(self.check_due_once)
            except Exception:
                pass
            await asyncio.sleep(self.interval_seconds)

    def start(self) -> None:
        if self._running:
            return
        self._running = True
        self._task = asyncio.create_task(self._loop(), name="juno-reminder-ticker")

    async def stop(self) -> None:
        self._running = False
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
