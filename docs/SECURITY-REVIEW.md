# Juno v2 Security Review Summary

This summary links to the full prioritized audit in [RED_TEAM_AUDIT.md](./RED_TEAM_AUDIT.md). The independent re-audit confirmed the following findings from source inspection; listed proof-of-concept probes are marked as such in the full report.

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🔴 CRITICAL | `frontend/src/components/DocumentStudioView.svelte` | 526-527 | Persisted document HTML is restored through `innerHTML` without sanitization, allowing stored script/event-handler XSS. | 9/10 |
| 2 | 🔴 CRITICAL | `backend/core/music_studio.py` | 288-298, 414-575, 645-708 | Nested repeat expansion and synthesized-event work lack a total budget, enabling memory/CPU exhaustion; huge `@bar` values also create extreme timing metadata. | 9/10 |
| 3 | 🟠 HIGH | `app_web.py` | 31, 36 | `--host` accepts non-loopback values; binding `0.0.0.0` exposes unauthenticated API routes and local static directories to reachable clients. | 9/10 |
| 4 | 🟠 HIGH | `backend/core/ledger_excel.py` | 34-40, 109-118 | Untrusted ledger values are exported without formula neutralization, enabling formula injection when CSV/XLSX exports are opened. | 9/10 |
| 5 | 🟡 MEDIUM | `backend/api/gallery.py` | 59-65 | Gallery uploads are fully buffered before a byte limit is enforced, allowing memory exhaustion with oversized uploads. | 9/10 |

The full report contains additional findings across process lifecycle, SQLite/ledger integrity, translator and Office edge cases, offline behavior, and theme/preservation checks. Pre-existing automated-test results in that report were not rerun during the independent pass. No application code was changed.
