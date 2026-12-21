"""Core application health metadata shared by Desktop App and Web modes.

Phase 0 scaffold: provides version and offline health info.
Phase 1 will add db.py (SQLite WAL + FTS5), ollama.py (streaming + Unified Intent Router),
ledger.py (reversible ledger + Undo), and translator.py (6-stage non-AI EN/TL/HIL RBMT).
"""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class AppInfo:
    name: str
    version: str
    phase: str
    offline: bool
    runtime_stack: str

    def to_dict(self) -> dict[str, object]:
        return asdict(self)


def get_app_info() -> AppInfo:
    """Return static health metadata confirming backend.core is active."""
    return AppInfo(
        name="Juno",
        version="2.0.0",
        phase="Phase 4 — Offline Desktop & Web Suite",
        offline=True,
        runtime_stack="Python + FastAPI + pywebview",
    )
