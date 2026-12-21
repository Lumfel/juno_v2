# Juno v2 — Read-Only Red-Team & Regression Audit V2 (`RED_TEAM_AUDIT_V2.md`)

**Target Workspace:** `G:\june\juno_v2`  
**Audit Mode:** Application-source read-only. The required frontend build regenerated `frontend\dist`; no application source files were edited. No writes were made to `G:\june\juno` or `G:\june\models`; no `.bat` file was created.
**Audit Date:** 2026-12-19

---

## Executive Summary

### Severity Totals (Open V2 Findings)

| Severity | Count | Finding IDs |
| :--- | :---: | :--- |
| **Critical** | **0** | None |
| **High** | **4** | `V2-H-01`, `V2-H-02`, `V2-H-04`, `V2-H-05` |
| **Medium** | **7** | `V2-M-01`–`V2-M-07` |
| **Low** | **4** | `V2-L-01`–`V2-L-04` |

These are application findings. The separately reported hard-boundary failures below are not included in severity totals.

### Baseline Checks & Hard Boundaries

| Check | Result | Details |
| :--- | :---: | :--- |
| `pytest -q` | **PASS (82/82)** | `.\.venv\Scripts\pytest.exe` was unavailable; equivalent `.\.venv\Scripts\python.exe -m pytest -q` completed with `82 passed in 199.57s`, 0 failed, no warnings. |
| `npm.cmd run check` (`svelte-check`) | **PASS (0 errors, 0 warnings)** | Clean Svelte 5 + TypeScript check in `frontend/`. |
| `npm.cmd run build` (`vite build`) | **PASS** | `175 modules transformed`, built in `6.15s`; no warnings. |
| Zero writes outside `G:\june\juno_v2` (except `%LOCALAPPDATA%\JunoV2\WebView2` & `%TEMP%`) | **FAIL** | The npm check/build commands created debug logs at `%LOCALAPPDATA%\npm-cache\_logs\2026-12-19T06_38_53_090Z-debug-0.log` and `%LOCALAPPDATA%\npm-cache\_logs\2026-12-19T06_39_17_166Z-debug-0.log`, outside the two allowed exceptions. They were left untouched. No writes to `G:\june\juno` or `G:\june\models` were made. |
| Zero `.bat` files | **FAIL** | Two existing files were found: `.venv\Scripts\activate.bat` and `.venv\Scripts\deactivate.bat`. No `.bat` file was created by this audit. |
| Zero outbound network calls / HuggingFace downloads | **PARTIAL PASS** | Pytest ran with `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1`; Ollama tests use `httpx.MockTransport`, and the tested API calls use in-process `TestClient`. No packet-level monitor was active. `V2-L-03` is an external DTD identifier in exported MusicXML, not a request made by this audit. |
| Zero unsigned native `.node` binaries | **FAIL** | Two Rollup native modules were found and both returned `NotSigned`: `frontend\node_modules\@rollup\rollup-win32-x64-gnu\rollup.win32-x64-gnu.node` and `frontend\node_modules\@rollup\rollup-win32-x64-msvc\rollup.win32-x64-msvc.node`. |
| All 10 Juno themes + Landing / 8-line Poem / Background Music preserved | **PASS, contrast caveat** | All ten themes and the Landing / Poem / Music features remain. Numeric contrast testing found `sill` muted text at 4.14:1 on its background; see `V2-M-07`. |

### Wave 1–3 Regression Matrix

| Prior Finding | Status | Verification Evidence |
| :--- | :---: | :--- |
| **C-01** Stored/DOM XSS in Word & HTML export | **PASS** | `sanitizeDocumentHtml()` + `escapeHtml()` + `isSafeHref()` + `onpaste={handleEditorPaste}` enforced in `DocumentStudioView.svelte:543-546,1033-1175,2359` and `sanitize_document_html()` in `documents.py:329-545,1207,1286,1720-1721`. |
| **C-02** `ALLOW_DOWNLOADS` in `pywebview` | **PASS** | `webview.settings["ALLOW_DOWNLOADS"] = True` set before `webview.start()` in `app_desktop.py:482`. |
| **C-03** Global `1–9` shortcut hijacking | **PASS** | `App.svelte:404-416` ignores `INPUT`/`TEXTAREA`/`SELECT`, `isContentEditable`, modifier keys, and Study `1–4` rating keys. |
| **C-04** UTF-16 grammar offsets | **PASS** | `_build_utf16_offset_map()` in `grammar.py:1258,1451,1511-1519,1864-1884` converts all emitted `start`/`end` offsets to UTF-16 code units. |
| **C-05** Translator `[?]` / emoji / CJK handling | **PASS** | `translator/engine.py:97-105,264-275,496` preserves `[?]`-suffixed tokens, numbers, and non-Latin/emoji symbols as atomic passthrough tokens. |
| **C-06 / H-09** Piano repeat/WAV DoS budgets | **PARTIAL** | Single-track `MAX_REPEAT_DEPTH=4`, `MAX_EXPANDED_CHARS=120_000`, `MAX_EVENTS=8_000`, `MAX_SYNTH_OPS=40_000_000`, and finite `@bar`/`tempo` checks hold (`music_studio.py:35-42,324-360,515-537,757-787`), **but** multi-track expansion and MusicXML part×measure amplification remain unbounded (**see `V2-H-02`**). The prior audit’s stress payloads were not re-run in this pass. |
| **C-07** `OrchestraEngine` stuck voices / zombie `AudioContext` | **PASS** | `OrchestraEngine.ts:125-330` tracks `activeSources`, fades/detaches `scoreGain`, guards `ensureContext()` with `destroyed`, and `PianoStudioView.svelte` uses `runSeq` + `unmounted`. |
| **C-08** `LocalAudioRecorder` mic/context leaks | **PARTIAL** | Normal stop, pause, and unmount cleanup are present, **but** a pending `getUserMedia()` request is not invalidated by `cancel()`; a late permission grant can start capture while hidden, and concurrent starts can overwrite tracked resources (**see `V2-H-04`**). |
| **C-09** SQLite handle leaks (`dictionary.py`) | **PASS** | `OfflineDictionary._transaction()` (`dictionary.py:390-430`) explicitly closes every connection in `finally:`. |
| **C-10** Negative FX rounding | **PASS** | `_round_div_half_up()` (`ledger_advanced.py:29-34`) performs symmetric half-up integer division for negative amounts. |
| **C-11** Fiscal period-lock bypasses | **PASS** | `_assert_period_open_in_conn()` enforced uniformly across entry creation, reversal, undo, reconciliation, and receipt attach/delete (`ledger.py:134,392,416-420,715,889,968-969,1203,1232,1249,1432,1465`). |
| **C-12** `ym-31` balance sheet bug | **PASS** | `calendar.monthrange(y, m)[1]` used in `ledger.py:130`, `ledger_reports.py:22`, and `ledger_excel.py:35`. |
| **C-13** Chat stream freeze | **PASS** | `ChatView.svelte:120-180` uses `try/catch/finally`, `AbortController`, and `streamEpoch` guards. |
| **H-01 / H-20** Localhost `Origin` / `TrustedHostMiddleware` | **PARTIAL** | `TrustedHostMiddleware` + `block_cross_site_mutations` + loopback validation are in place, **but** the `Origin` check ignores port and `--allow-lan` disables the mutation-origin middleware. The shutdown route remains vulnerable to browser form submissions in those cases; arbitrary setting writes require the allowed development origin or a non-browser client (**see `V2-H-01`, `V2-H-05`**). |
| **H-03** Excel `.xlsx` / `.csv` formula injection | **PASS** | `_neutralize_spreadsheet_text()` applied across all CSV and XLSX string cells (`ledger_excel.py:23,55-64,181-346`). |
| **H-07** `GalleryEngine.dispose()` `forceContextLoss()` | **PASS** | `GalleryEngine.ts:1409-1441` disposes panels, textures, geometries, `reflectRT`, and calls `this.renderer.forceContextLoss()` + `this.renderer.dispose()`. |
| **H-08** `TwinkleCanvas` RAF pause when hidden | **PASS** | `TwinkleCanvas.ts:272-310` pauses RAF on `document.hidden` and `setPaused(true)`, and caps `popouts` (96) / `rings` (36). |

### `G:\` Drive Ejection & Clean Exit Safety Table

| Check | Status | Notes |
| :--- | :---: | :--- |
| WebView2 `storage_path` strictly off `G:\` | **PASS in current environment** | `get_webview_storage_dir()` (`app_desktop.py:36-42`) resolved to `%LOCALAPPDATA%\JunoV2\WebView2` in the test. |
| `PRAGMA wal_checkpoint(TRUNCATE)` on `juno.db` & `dictionary.db` | **PARTIAL** | Implemented in `db.py:404-420` and `dictionary.py:399-415`, **but** called redundantly across 4–5 teardown paths including WinForms UI thread, and can run while in-flight requests still hold locks before the 2.0s `os._exit(0)` watchdog (**see `V2-M-01`**). |
| `POST /api/system/shutdown` CSRF / Local DoS protection | **FAIL** | No per-session shutdown token; the origin policy is port-blind for localhost, and `--allow-lan` skips the mutation-origin middleware (**see `V2-H-01`**). |
| WinForms `closing` UI-thread deadlock prevention | **PASS** | `handle_native_closing()` (`app_desktop.py:105-124`) dispatches `request_exit_modal` on a daemon thread and never blocks UI thread on `evaluate_js`. |
| Process termination (`uvicorn`, `ThreadPoolExecutor`, `pythonw.exe`) | **PARTIAL / not runtime-verified** | Source contains bounded Uvicorn joins and a 2.0s watchdog, but this pass did not launch the desktop app or verify real process exit/orphan state. A watchdog can pre-empt final WAL truncation if a request is slow (**see `V2-M-01`**). |
| `particles_3d_enabled = false` genuinely unmounts 3D loops & preserves `sill` contrast | **PASS, contrast caveat** | `App.svelte:533-550` unmounts `#particleStage`, `#ambientCanvas`, `#auroraLayer`, and `#wavesLayer`; Gallery has its own managed lifecycle and is disposed when leaving the tab. Rapid page navigation reconciles registered engines rather than re-running `mountVisualEngines()`. The feature remains present, but `sill` muted text is below 4.5:1 on the landing background (**see `V2-M-07`**). |

---

## CRITICAL Findings

None confirmed.

## HIGH Findings

### V2-H-05 — Unauthenticated executable launch through the optional MuseScore setting in LAN mode
- **Files & Lines:**
  - `backend/core/music_studio.py:1343-1378` (`render_with_musescore_cli`)
  - `backend/api/music_studio.py:140-159` (`POST /api/piano/musescore-render`)
  - `backend/api/routes.py:149-185` (`PUT /api/settings/{key}`, `PATCH /api/settings`)
  - `frontend/src/App.svelte:756-762`
- **Root Cause / Failure Mechanic:** The settings API accepts a `musescore_exe_path` value without checking that it identifies MuseScore. The optional renderer checks only `Path.is_file()` and invokes the configured path with an argument list. `shell=False` prevents shell-string injection, a 30-second timeout bounds execution, and temp files remain under `%TEMP%`; however, the executable itself is not restricted. When the application is explicitly started with `--allow-lan`, the host and mutation-origin middleware are omitted and the unauthenticated API can be reached by LAN clients. A client able to set the path and request rendering can cause a local executable to run with Juno's privileges. An uploaded-file-to-execution path was not verified and is not relied on here.
- **Reproduction:** In a disposable, isolated LAN-mode environment, set the renderer path to a benign executable controlled by the test and invoke the optional renderer; verify process invocation. No executable was launched during this audit.
- **Minimal Recommended Fix:** Require authentication before LAN exposure. Do not accept executable paths through general settings APIs; resolve the renderer only to a user-approved MuseScore installation and validate its path and executable identity.
- **Confidence:** 8/10. The settings-to-subprocess path and LAN-mode middleware bypass are verified in source; binary execution was not tested.

---

## HIGH Findings (continued)

### V2-H-01 — Cross-Origin Localhost Shutdown & Mutation CSRF (Port-Blind `Origin` Check & Missing Shutdown Token)
- **Files & Lines:**
  - `backend/api/server.py:136-168` (`block_cross_site_mutations`, `CORSMiddleware`)
  - `backend/api/routes.py:104-126` (`POST /api/system/shutdown`)
  - `frontend/src/lib/bridge.ts:1095-1100`
- **Root Cause & Exploit Mechanic:**
  1. `POST /api/system/shutdown` has no per-session shutdown token or custom-header requirement.
  2. `block_cross_site_mutations` (`server.py:141-160`) validates the `Origin` hostname but not its port. A browser page served from another localhost port can pass this check; CORS does not prevent form submissions. The shutdown route checks only that the connecting peer is loopback.
  3. With `app_web.py --allow-lan`, `server.py:136-160` omits both `TrustedHostMiddleware` and the mutation-origin middleware. A page on a remote origin can submit a cross-origin form to the loopback shutdown endpoint; it need not read the response for shutdown to occur. CORS still limits script-readable API responses and non-simple requests. General setting writes are reachable in LAN mode to non-browser clients, and in a browser only from explicitly allowed development origins.
  4. `routes.py:108` also permits an empty `client_host` (`""`).
- **Minimal Recommended Fix:**
  - Require a per-session shutdown token or equivalent same-origin proof on the shutdown endpoint.
  - Compare the full origin (including scheme and port) with the expected application origin. Keep mutation-origin protections active when LAN binding is enabled, and remove empty client-host values from the shutdown allowlist.

### V2-H-02 — MusicXML 4.0 Multi-Track CPU/RAM DoS & Per-Track Repeat Budget Bypass
- **Files & Lines:**
  - `backend/core/music_studio.py:446-500` (`parse_juno_sheet`)
  - `backend/core/music_studio.py:1064-1340` (`generate_musicxml_4`)
  - `backend/api/music_studio.py:87-138` (`/api/piano/parse`, `/api/piano/musicxml`, `/api/piano/export-musicxml`)
- **Root Cause / Evidence:**
  1. `parse_juno_sheet()` enforces expansion and note-event budgets per track, but has no corresponding cap on track/group count or a cumulative expansion budget across tracks. Rest-only expansion does not consume the note-event budget.
  2. `generate_musicxml_4()` iterates over every part and measure without bounding `len(parts) * measure_count`, so many parts combined with a high permitted bar count can amplify CPU, memory, and XML output.
  3. A prior isolated audit recorded substantial worker time and XML memory amplification for multi-track input. Those stress cases were not re-run in this pass; no payload construction details are included here.
- **Minimal Recommended Fix:**
  - Cap tracks/groups in `parse_juno_sheet()` at `MAX_TRACKS = 32` (consistent with `normalize_orchestra_rows`) and track a cumulative `total_expanded_chars <= 240_000` budget across all tracks.
  - Cap `len(parts) * measure_count <= 4_096` in `generate_musicxml_4()` before building XML.

### V2-H-04 — `LocalAudioRecorder.start()` Async `getUserMedia` Race Leaks Live Mic `MediaStream` & `AudioContext`
- **Files & Lines:**
  - `frontend/src/lib/audioRecorder.ts:149-193` (`LocalAudioRecorder.start`, `cancel`)
  - `frontend/src/components/WordSongwritingMode.svelte:361-395` (`toggleSectionMemo`)
- **Root Cause & Failure Mechanic:**
  1. `LocalAudioRecorder.start()` leaves `active` false while awaiting `getUserMedia()`, so overlapping starts can pass the initial guard and later overwrite tracked stream/context fields.
  2. On window hide, the songwriting engine's pause callback calls `micRecorder.cancel()`, but `cancel()` does not invalidate a pending permission request. When `getUserMedia()` resolves, `start()` checks only `disposed`; the component remains mounted while hidden, so the stream can be registered and capture can begin in the background. Normal tab navigation unmounts the component and calls `dispose()`, which stops a late-resolving stream.
- **Minimal Recommended Fix:**
  - Add a pending-start guard and cancellation generation in `LocalAudioRecorder`; after `getUserMedia()` resolves, stop the returned tracks and return if the request was cancelled, the app is hidden, or the component is disposed. Check component mount state before reflecting recording state in the UI.

---

## MEDIUM Findings

### V2-M-01 — Desktop Exit Double-Teardown Race, WinForms UI-Thread SQLite Checkpoints & 2s Watchdog Truncation Risk
- **Files & Lines:**
  - `app_desktop.py:105-124` (`handle_native_closing`), `:367-405` (`_stop_background_services`, `_quit_everything`), `:460-476`, `:531-547`
  - `frontend/src/App.svelte:253-272` (`handleConfirmExit`)
  - `backend/core/db.py:404-420` (`checkpoint_and_release`)
- **Root Cause & Failure Mechanic:**
  1. In Desktop mode, `handleConfirmExit()` (`App.svelte:253-272`) calls `await requestSystemShutdown()` (which schedules `_quit_everything` via `loop.call_later(0.15, ...)` on uvicorn's loop thread) and immediately calls `confirmExitDesktop()` (`pywebview.api.quit_app()` → `_quit_everything()` on pywebview's thread).
  2. `_quit_everything()` checks `first_call = not quitting.is_set(); quitting.set()` without a lock and executes `win.destroy()` on **every** invocation, racing across threads.
  3. When `win.destroy()` triggers `_on_closing()`, `handle_native_closing()` calls `_stop_background_services()` synchronously on the WinForms UI thread — opening SQLite with `timeout=5.0` and running `PRAGMA wal_checkpoint(TRUNCATE)`. Across `/api/system/shutdown`, `_quit_everything`, `_on_closing`, `_on_closed`, `finally:`, and FastAPI `lifespan`, `checkpoint_and_release()` executes up to **5 times**.
  4. If an in-flight write request holds a SQLite handle during `/api/system/shutdown`, `wal_checkpoint(TRUNCATE)` returns `busy=1` (failing to truncate WAL). If uvicorn takes >2.0s to drain, the `os._exit(0)` watchdog kills the process before `lifespan`'s final checkpoint runs, risking an un-truncated `-wal` file on `G:\`.
- **Minimal Recommended Fix:**
  - Guard `_quit_everything()` with a `threading.Lock()` so `win.destroy()` and teardown run at most once.
  - In `App.svelte:260-269`, only call `confirmExitDesktop()` as a fallback if `requestSystemShutdown()` throws (avoiding dual-path teardown).
  - Remove synchronous `stop_services()` from `handle_native_closing()` when `quitting` is already set, and run the authoritative `checkpoint_and_release()` **after** `server_thread.join()` returns (once all HTTP handlers have exited) and before `os._exit(0)`.

### V2-M-02 — XML Control Characters Produce Malformed MusicXML 4.0 & `rows_to_sheet_code()` Directive Injection
- **Files & Lines:**
  - `backend/core/music_studio.py:873-908` (`rows_to_sheet_code`)
  - `backend/core/music_studio.py:1179-1188`, `:1320` (`generate_musicxml_4`)
- **Root Cause & Verified Reproduction:**
  1. `generate_musicxml_4()` applies `xml.sax.saxutils.escape()`, which escapes `<`, `>`, and `&`, but does not strip XML 1.0 illegal control characters (`\x00-\x08`, `\x0b`, `\x0c`, `\x0e-\x1f`). Such a title can make the generated document malformed and break OSMD engraving.
  2. `rows_to_sheet_code()` interpolates bar cell strings directly into Juno Sheet Notation without stripping `\r`/`\n`. A multiline cell can be interpreted as additional notation directives and unexpectedly change score settings.
- **Minimal Recommended Fix:**
  - Add `_xml_text(s)` stripping `[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]` before calling `xml_escape()`.
  - Collapse `\r`/`\n` to spaces in `normalize_orchestra_rows()` and `rows_to_sheet_code()`.

### V2-M-03 — Songwriting Mode Stale Save Timer Loses Edits on Song Switch / Unmount & Orphaned Voice Memo Files
- **Files & Lines:**
  - `frontend/src/components/WordSongwritingMode.svelte:111-155`, `:473-495`
  - `backend/core/songs.py:397-429`, `:451-486`
  - `backend/api/songs.py:60-85`
- **Root Cause & Failure Mechanic:**
  1. Selecting another song in the dropdown (`WordSongwritingMode.svelte:488-494`) invokes `hydrateSong(found)` without flushing or clearing a pending 550 ms `saveTimer`. Recent edits to Song A are silently discarded, and the stale timer fires 550 ms later against Song B. Similarly, `onDestroy` (`:473-476`) cancels `saveTimer` and clears `engineScheduler.setUnsaved('word-songwriting', false)` without flushing pending edits.
  2. `SongsService.save_memo()` (`backend/core/songs.py:467-485`) writes `dest.write_bytes(raw_bytes)` *before* opening the SQLite `INSERT` transaction and does not unlink `dest` if the DB insert fails (e.g., concurrent song delete FK error), leaving orphaned files in `media/song_memos/`.
  3. `upload_memo()` (`backend/api/songs.py:67`) calls `await audio.read()` with no chunked byte cap before checking `MAX_MEMO_BYTES` (20 MB), and `save_memo()` performs no audio container/magic-byte check.
- **Minimal Recommended Fix:**
  - Flush or clear `saveTimer` before `hydrateSong()` when switching songs (and flush pending dirty edits on unmount).
  - Wrap `dest.write_bytes()` + DB insert in `try/except` to unlink `dest` on failure (matching `ledger.py:1434-1445`), stream-cap `UploadFile` reads to `MAX_MEMO_BYTES + 1`, and validate basic audio magic bytes (`RIFF`/`OggS`/`ID3`/`\x1a\x45\xdf\xa3`/`ftyp`).

### V2-M-04 — `GalleryView.svelte` Stale Async `getGallery()` Callback Mutates `galleryZen` After Unmount
- **Files & Lines:**
  - `frontend/src/components/GalleryView.svelte:404-422`, `:427-438`
- **Root Cause & Failure Mechanic:**
  - `onMount` starts an async `getGallery()` fetch without tracking unmount state. If `zen_mode` is enabled in Gallery settings and the user rapidly switches `Gallery → Word` before `getGallery()` resolves, `onDestroy` resets `onZenChange(false)` and `engine = null`, and then the late promise resolves and calls `onZenChange(true)` after unmount.
- **Minimal Recommended Fix:**
  - Add `let unmounted = false;` (set `true` in `onDestroy`) and `if (unmounted) return;` immediately after `await getGallery()`.

### V2-M-05 — Silent Note Truncation Across Bar Caps (Parser 512 vs. MusicXML 256 vs. Row Grid 64)
- **Files & Lines:**
  - `backend/core/music_studio.py:40-41`, `:845`, `:920`, `:1085`
- **Root Cause & Verified Reproduction:**
  - `parse_juno_sheet()` permits up to `MAX_BAR = 512.0` (`MAX_TOTAL_BEATS = 2048.0`), but `generate_musicxml_4()` silently clamps `measure_count` to `256` (verified: `piano: @bar 400 C4:4` emits 256 empty measures with zero `<pitch>` tags) and `sheet_code_to_rows()` silently clamps to `64` bars (verified: `piano: @bar 100 C4` yields 64 empty bars).
- **Minimal Recommended Fix:**
  - Return a `truncated: bool` flag and human-readable `warnings` entry from `generate_musicxml_4()` and `sheet_code_to_rows()` whenever events fall beyond the 256-bar / 64-bar ceiling so the UI notifies the user instead of silently dropping notes.

### V2-M-06 — `GalleryEngine.ts` Missing `webglcontextlost` / `webglcontextrestored` Handlers
- **Files & Lines:**
  - `frontend/src/lib/gallery/GalleryEngine.ts:140-210`, `:1409-1441`
- **Root Cause & Failure Mechanic:**
  - `GalleryEngine.dispose()` properly invokes `renderer.forceContextLoss()` and releases all GPU buffers/textures on tab exit (`H-07` verified). However, no `webglcontextlost` listener is attached to `this.renderer.domElement`. If WebView2 or the GPU driver reclaims a WebGL context during rapid tab cycling or sleep/wake, the RAF loop continues issuing render passes to a lost context.
- **Minimal Recommended Fix:**
  - Register `webglcontextlost` (calling `e.preventDefault()` and pausing the RAF loop) and `webglcontextrestored` (resuming/re-rendering) on `this.renderer.domElement`, and remove both listeners in `dispose()`.

### V2-M-07 — `sill` light-mode muted text misses normal-text contrast threshold

- **Files & Lines:** [themes.ts](./frontend/src/lib/themes.ts), lines 151 and 155; [HomeView.svelte](./frontend/src/components/HomeView.svelte), line 222.
- **Root Cause / Failure Mechanic:** `sill` uses background `#9eb4cc` and muted foreground `#364c66`; the landing page `.meta-row` applies `var(--muted)` at 12 px. The WCAG relative-luminance contrast ratio is **4.14:1**, below 4.5:1 for normal-sized text. The primary `ink` pair is 7.72:1. Existing H-19 regression tests assert semantic/component tokens but do not calculate this pair.
- **Reproduction:** Select Window Sill and inspect the small muted metadata text on the landing page.
- **Minimal Recommended Fix:** Darken the `sill` muted token or override this text with a stronger foreground; add numeric contrast tests for normal-sized text over each theme's background and panel colors.
- **Confidence:** 10/10; measured from the source hex values.

---

## LOW Findings

### V2-L-01 — `ChordSynth.ts` Transposer Silently Fails on Enharmonic Roots (`Cb`, `Fb`, `E#`, `B#`)
- **Files & Lines:** `frontend/src/lib/audio/ChordSynth.ts:13-31`, `:76-89`
- **Root Cause:** `FLAT_TO_SHARP` omits `Cb`, `Fb`, `E#`, and `B#`. `transposeChordSymbol("Cb", 1)` returns `"Cb"` unchanged, and `parseChordVoicing("Cb")` falls back to pitch class `0` (`C`) instead of `11` (`B`).
- **Minimal Recommended Fix:** Add `'Cb': 11, 'Fb': 4, 'E#': 5, 'B#': 0` to `FLAT_TO_SHARP`.

### V2-L-02 — `MorphView.svelte` Displays Non-Functional Controls When `particles_3d_enabled = false`
- **Files & Lines:** `frontend/src/App.svelte:971-991`, `frontend/src/components/MorphView.svelte:47-98`
- **Root Cause:** Turning `particles_3d_enabled` off properly unmounts `#particleStage`, but navigating to the `3D Morph` tab still shows interactive formation/force buttons that silently no-op (`particleCtrl?.setShape(s)`).
- **Minimal Recommended Fix:** Pass `particles3dEnabled` into `MorphView.svelte` and show a quiet notice with a 1-click "Enable 3D Particles" action when disabled.

### V2-L-03 — MusicXML 4.0 Export Includes External `http://www.musicxml.org/dtds/partwise.dtd` DOCTYPE URI
- **Files & Lines:** `backend/core/music_studio.py:1318`
- **Root Cause:** While OSMD uses `DOMParser` (no external DTD fetch), third-party XML tools or strict validators opening exported `.musicxml` files offline may attempt an outbound HTTP fetch or fail DTD resolution.
- **Minimal Recommended Fix:** Remove the `<!DOCTYPE ...>` line and emit standard standalone `<?xml version="1.0" encoding="UTF-8"?>` + `<score-partwise version="4.0">` (accepted by OSMD and MuseScore 4).

### V2-L-04 — Song lyric and alternate text fields have no character budget

- **Files & Lines:** [songs.py](./backend/core/songs.py), lines 231–266; [ChordSynth.ts](./frontend/src/lib/audio/ChordSynth.ts), lines 34–37, 103–105, 115–125.
- **Root Cause / Failure Mechanic:** Song normalization limits section count, lines per section, and alternate count, but accepts unbounded `text` and alternate strings. The chord/lyric helpers and renderer process those strings, and SQLite persists them. The inspected regular expressions do not show catastrophic backtracking; this is an input-size/resource-bound issue, not a confirmed ReDoS.
- **Reproduction:** A very large pasted or submitted lyric line is accepted and then stored, serialized, and rendered without a per-line or total-song character limit. This was not stress-tested.
- **Minimal Recommended Fix:** Enforce per-line and total-song text budgets during normalization and return a validation error for oversized inputs.
- **Confidence:** 8/10.

## Security-Review Summary

The security-review agent's focused follow-up confirmed two high-severity issues. It assessed the executable-launch path as dangerous when `--allow-lan` is enabled; it did not launch a binary. It also confirmed that shutdown-origin checks are port-blind and that LAN mode skips mutation-origin middleware. No browser exploit or executable was run during this audit.

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🟠 HIGH | `backend/api/music_studio.py`; `backend/core/music_studio.py` | 140–159; 1350–1364 | Unauthenticated LAN-mode settings can direct the optional MuseScore renderer to launch an unrestricted local executable. | 8/10 |
| 2 | 🟠 HIGH | `backend/api/server.py`; `backend/api/routes.py` | 141–160; 104–117 | Port-blind localhost Origin validation and LAN-mode middleware bypass allow cross-origin browser form submissions to the local shutdown endpoint. | 9/10 |
