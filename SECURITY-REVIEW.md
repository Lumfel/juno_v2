# Security Review Summary

This is a summary of the V4 read-only audit. The complete report is in
[RED_TEAM_AUDIT_V4.md](./RED_TEAM_AUDIT_V4.md).

## Findings

### 1. Untrusted shape text color can inject CSS declarations

- **Severity:** 🟡 MEDIUM
- **Confidence:** 8/10
- **Files / lines:** `frontend/src/components/SlideCanvas.svelte:896,1027-1039`; Morph clone sink at `frontend/src/components/SlidesStudioView.svelte:4361,4393`; input preservation at `backend/core/decks.py:296`.
- **Proof:** A shape with `text: "x"` and `text_color: "#fff; background-image: url(https://attacker.example/p.gif)"` produces a color declaration followed by an attacker-controlled background-image declaration. In LAN mode, the review traced deck creation via `POST /api/decks`; requests without an `Origin` header are accepted by the mutation middleware (`backend/api/server.py:189-190`). Opening the deck can trigger a browser request to the supplied URL. Browser execution was not exercised; script execution was not demonstrated.

### 2. External URL probe breaks strict offline operation

- **Severity:** ⚪ LOW (hard-boundary failure; intentional user-triggered request)
- **Confidence:** 10/10
- **File / line:** `frontend/src/components/slides/MediaEmbedModal.svelte:92`.
- **Proof:** Triggering the probe for an external `http(s)` media URL calls `fetch(url, { method: 'HEAD' })`, sending a browser request to that host. This is not a server-side request-forgery finding.

### 3. Absolute path literals remain in tracked source

- **Severity:** ⚪ LOW (hard-boundary failure)
- **Confidence:** 10/10
- **Files / lines:** `backend/api/routes.py:182`; `backend/core/system_fonts.py:119`; `frontend/src/App.svelte:891,1051,1169,1228,1414,1443,1456`; `frontend/src/components/PoemBox.svelte:10`; `frontend/src/lib/musicPlayer.ts:2`; `frontend/src/lib/themes.ts:2`.
- **Proof:** A tracked-source search found drive-root literals (`G:\`, `C:\`) in UI text, a platform fallback, and comments. These meet the requested zero-literal boundary failure; no runtime defect is asserted for each occurrence.

## Verification summary

- Python baseline: 114 passed.
- Frontend `svelte-check`: 0 errors and 0 warnings.
- Frontend production build: passed.
- No tracked `.bat` files or `.node` binaries outside `node_modules` were found. The Rollup WASM alias was present in the manifest, lockfile, and installed package.
- All ten themes and Sill contrast tokens were present; Landing, poem, and music were present.
- Interactive browser stress cases, upload payload tests, pointer/timer behavior, and the 27,600+ character grammar timing target were not runtime-tested. See the V4 report for scope and limits.

## V5 Read-Only Audit Addendum

This addendum records the read-only audit completed on 2026-12-25. The V4 findings above are retained as historical findings and were not revalidated as part of this addendum.

### Findings

| # | Severity | File | Lines | Vulnerability / boundary failure | Confidence |
|---|----------|------|-------|-----------------------------------|------------|
| 4 | 🟡 MEDIUM | `backend/api/server.py`; `app_web.py`; `backend/api/routes.py` | `server.py:158-164,217-229`; `app_web.py:36-43`; `routes.py:612-621,826-831` | With opt-in LAN binding to a non-loopback host, sensitive APIs and the receipts static mount are reachable without authentication. The CSRF middleware does not authenticate clients and permits requests without `Origin`/`Sec-Fetch-Site`. A reachable LAN client can read private data and invoke state-changing handlers. | 9/10 |
| 5 | 🟡 MEDIUM | `frontend/src/components/CommandPanel.svelte` | `97-106,835` | Persisted task/event/alarm arrays are checked as arrays but their entries are not schema-validated. Valid JSON containing a null task reaches the keyed list and throws while reading `t.id`, crashing the Landing Page. | 9/10 |
| 6 | ⚪ LOW | `docs/juno_pc_app_concept.html`; `docs/juno_web_reference.html`; `docs/kunsthalle_3d_fabric_swiss_art_gallery.html` | `7`; `7`; `7-10` | Six remote script/font resource references remain in standalone prototype HTML. They are not imported by the packaged frontend, but opening the documents can make remote requests. | 10/10 |
| 7 | ⚪ LOW | Tracked text files | 88 matching lines across 12 files | The strict zero-drive-root-literal boundary fails. Matches include documentation and source; no runtime defect is asserted for every match. | 10/10 |

### Baseline and boundary checks

- `.\.venv\Scripts\pytest.exe -q`: 129 passed.
- `npm.cmd run check` from `frontend`: 0 errors, 0 warnings.
- `npm.cmd run build` from `frontend`: passed; regenerated `frontend/dist`.
- No `.bat` files or `.node` binaries outside `node_modules` were found. The installed Rollup package is the `@rollup/wasm-node` alias.
- No telemetry SDK/event endpoint was found in the static source search. A live network capture was not performed, so zero outbound requests is not confirmed.

### Coverage limits

The security review included selected access-control, import/export, media, SQL, and frontend rendering paths, but did not exhaustively cover every backend handler or HTML/export sink. No full-repository security clearance is implied. Browser viewport/stress testing and upload-payload testing were not performed.

The baseline build wrote generated output despite the read-only audit constraint. No cleanup was performed.
