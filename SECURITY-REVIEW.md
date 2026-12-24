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
