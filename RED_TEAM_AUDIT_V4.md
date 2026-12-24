# Juno V4 Read-Only Red-Team Audit

**Scope:** `G:\june\juno_v2` only. No application source, configuration, or tests were modified. The reviewed office-overhaul changes were present in commit `8ea34f1`.

## Baseline

| Check | Result |
|---|---|
| `.\.venv\Scripts\pytest.exe -q` from repository root | **PASS** — 114 passed in 47.81s |
| `npm.cmd run check` from `frontend\` | **PASS** — 0 errors, 0 warnings |
| `npm.cmd run build` from `frontend\` | **PASS** — Vite production build completed |

## Hard-boundary checklist

| Boundary | Result | Evidence |
|---|---|---|
| Zero tracked `.bat` files | **PASS** | `git ls-files` search for `*.bat` returned no paths. |
| Zero `.node` binaries outside `node_modules` | **PASS** | Repository file search returned no such binaries. |
| `@rollup/wasm-node` active in package and lock | **PASS** | `frontend/package.json` overrides `rollup` to `npm:@rollup/wasm-node@^4.40.0`; lockfile resolves `node_modules/rollup` with package name `@rollup/wasm-node`; installed `node_modules/rollup/package.json` has that name; production build passed. |
| Offline runtime / no CDN or telemetry | **FAIL — limited external request path** | `frontend/src/components/slides/MediaEmbedModal.svelte:92` sends a browser `HEAD` request to the entered media URL. This is user-triggered and not a server-side fetch, but an external URL causes network traffic and therefore the app is not strictly offline in that flow. `frontend/index.html` loads only the local `/src/main.ts` entry; no CDN script/link was found. The configured Whisper path defaults to offline-only (`backend/core/voice.py:110,195,210`; `backend/api/server.py:98`), and no telemetry integration was found. |
| Zero hardcoded absolute paths in tracked source | **FAIL** | Matches include `backend/api/routes.py:182`, `backend/core/system_fonts.py:119`, `frontend/src/App.svelte:891,1051,1169,1228,1414,1443,1456`, and comments in `frontend/src/components/PoemBox.svelte:10`, `frontend/src/lib/musicPlayer.ts:2`, and `frontend/src/lib/themes.ts:2`. These include Windows drive literals and absolute-path examples/comments. |
| Ten Juno themes; Sill light contrast; Landing, poem, music | **PASS (static)** | `frontend/src/lib/themes.ts` defines and orders all ten theme keys. Sill foreground-to-background contrast computed from its theme tokens: ink on background `7.72:1`, ink on panel `9.88:1`, muted on background `5.21:1`, muted on panel `6.67:1`. Landing is wired in `frontend/src/App.svelte`; the eight poem lines are in `frontend/src/components/PoemBox.svelte`; music player is wired in `frontend/src/App.svelte` and implemented in `frontend/src/lib/musicPlayer.ts`. |

## Ranked findings

### 1. Untrusted shape text color can inject CSS declarations

- **Severity:** 🟡 MEDIUM
- **Confidence:** 8/10
- **File / lines:** `frontend/src/components/SlideCanvas.svelte:896,1027-1039`; Morph clone sink: `frontend/src/components/SlidesStudioView.svelte:4361,4393`. Input preservation: `backend/core/decks.py:296`.
- **Proof / reproduction:** Deck shape `text_color` is preserved as an arbitrary string and used to build the shape-label color style. A shape with `text: "x"` and `text_color: "#fff; background-image: url(https://attacker.example/p.gif)"` yields a `color` declaration followed by an attacker-controlled `background-image` declaration. In LAN mode, the review traced deck creation through `POST /api/decks`; the mutation middleware accepts requests without an `Origin` header (`backend/api/server.py:189-190`). When a victim opens the deck, the browser can request the supplied URL while rendering the shape. The same style sink exists in the Morph clone.
- **Impact:** A remote deck author with access to the exposed LAN API can induce browser-originated external requests when another user views the deck. This is CSS injection, not demonstrated script execution.
- **Runtime status:** The code path and payload were reviewed; browser execution was not exercised.

### 2. External URL probe breaks strict offline operation

- **Severity:** ⚪ LOW (hard-boundary failure; intentional user-triggered network path)
- **Confidence:** 10/10
- **File / lines:** `frontend/src/components/slides/MediaEmbedModal.svelte:92`.
- **Proof / reproduction:** Enter an external `http(s)` media URL and trigger the modal's probe; it calls `fetch(url, { method: 'HEAD' })`. This sends a browser request to the entered host. It does not establish a server-side request-forgery issue, but it does violate a literal “100% offline runtime” requirement when used.

### 3. Absolute path literals remain in tracked source

- **Severity:** ⚪ LOW (hard-boundary failure)
- **Confidence:** 10/10
- **Files / lines:** `backend/api/routes.py:182` (`G:\` message); `backend/core/system_fonts.py:119` (`C:\Windows` fallback); `frontend/src/App.svelte:891,1051,1169,1228,1414,1443,1456` (drive/path strings); `frontend/src/components/PoemBox.svelte:10`, `frontend/src/lib/musicPlayer.ts:2`, and `frontend/src/lib/themes.ts:2` (absolute-path comments).
- **Proof:** A tracked-source search for drive-root literals and `/Users/` returned these matches. They are literal paths in user-facing strings, a platform fallback, or comments; no conclusion is made that each one causes a runtime defect. They nevertheless fail the requested zero-literal boundary.

## Stress-test and regression coverage limits

The full Python suite and frontend check/build passed, but these results do not prove every requested interactive/browser stress case. The security review did not execute browser interactions or benchmarks. Specifically, rapid switching across 15+ slides, upload payloads through clipboard and drag/drop, pointer-capture behavior, presenter timer races, all-hidden kiosk behavior, simultaneous spotlight/magnify/ink states, 27,600+ character grammar timing, and cross-browser execution of the CSS payload were **not runtime-tested**. No issue is claimed for those cases without reproduction evidence.

No additional substantiated security findings were returned by the review for the remaining listed slide, Word, storyboard, dictionary, font-sanitization, streaming-upload, or translator-path checks. Treat those as **not runtime-verified**, rather than as proof that every edge case passes.
