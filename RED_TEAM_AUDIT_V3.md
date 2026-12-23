# Red-Team Security & Bug Audit V3

**Repository:** `G:\june\juno_v2`  
**Audit date:** 2026-12-23  
**Scope:** Read-only review of the requested V3 features and regressions against V2 fixes. No application source or test files were modified. The worktree already contained unrelated/uncommitted changes before this audit; the only requested persistent audit output is this file. The frontend build generated the ignored `frontend\dist\` directory.

## Executive Summary

The Python test suite and frontend checks/build pass when invoked in their actual environments (`.venv` and `frontend`). The literal whole-tree `.bat` boundary fails because the ignored `.venv` contains two activation scripts. There are no `.node` files outside `node_modules`, but the requested Rollup WASM override is **not reflected in the lockfile or installed dependency**: the build currently succeeds with regular native Rollup and its Windows native `.node` packages.

Confirmed findings:

1. Dictionary gzip imports have no expanded-byte or line-size limit; a 4,963-byte gzip input expanded to and stored a 5,000,000-byte definition.
2. Slide font-family values are accepted without a CSS-safe allowlist and interpolated into inline `style` attributes, permitting CSS declaration injection and external resource requests.
3. English grammar checking has a quadratic sentence-bound scan for each finding; a 27,600-character repeated input took 4.65 seconds and generated 2,402 findings. No catastrophic regex backtracking was confirmed in the tested six-language inputs.
4. Document uploads are read fully before their size validation, making the media route’s 15 MB cap ineffective as a peak-memory bound; document import has no corresponding size cap.
5. Storyboard “Go to section” links store heading text, so duplicate headings resolve to the first match and renames leave stale links.
6. Media files are not reclaimed when their sole document/storyboard reference is deleted.
7. Storyboard filename validation accepts embedded NUL bytes, yielding a saved but unusable media URL.
8. Deep translator path containment is lexical/default-only; its constructor accepts arbitrary `model_dir` paths and discovery follows directory symlinks.

No confirmed XSS was found in the Word HTML pipeline or slide text rendering; the document sanitizers use strict tag/attribute/style allowlists and Svelte interpolations render text as text. The native web overlay call omits `js_api`, so the untrusted overlay does not receive Juno’s `window.pywebview.api` bridge. URL scheme probes rejected the tested unsafe schemes and control-character variants.

## Baseline

Commands were first run at the repository root exactly as listed, then rerun from the project-specific environments:

| Command | Exact result |
|---|---|
| `pytest -q` | **Failed to launch:** PowerShell reported `pytest : The term 'pytest' is not recognized...` (exit 1). Fallback `.\.venv\Scripts\python.exe -m pytest -q` passed: `100 passed in 58.23s`. |
| `npm.cmd run check` | **At repo root:** npm `ENOENT`, no `G:\june\juno_v2\package.json` (exit `-4058`). **In `frontend\`:** `svelte-check found 0 errors and 0 warnings`. |
| `npm.cmd run build` | **At repo root:** same `ENOENT` (exit `-4058`). **In `frontend\`:** Vite `6.4.6`, `225 modules transformed`, build completed successfully in `8.88s`. Output was written under ignored `frontend\dist\`; `git status --ignored` showed only `!! frontend/dist/` for the build output. |

The first root-level npm calls wrote npm diagnostic logs under `%LOCALAPPDATA%\npm-cache\_logs`; no application files were changed by those failed calls.

## Hard-Boundary Matrix

| Boundary | Result | Evidence |
|---|---|---|
| Zero `.bat` files | **FAIL (whole tree); PASS for tracked files** | Recursive scan found exactly `.venv\Scripts\activate.bat` and `.venv\Scripts\deactivate.bat`. `git ls-files '*.bat'` returned none. |
| Zero `.node` binaries outside `node_modules` | **PASS** | Recursive scan outside `node_modules` returned no `.node` files; tracked-file scan returned none. Two native Rollup `.node` files are present inside `frontend\node_modules\@rollup\`. |
| Rollup WASM override works | **FAIL** | `frontend\package.json` specifies `"rollup": "npm:@rollup/wasm-node@^4.40.0"`, but `frontend\package-lock.json:1464-1510` locks registry `rollup@4.71.1` with native optional dependencies. Installed `frontend\node_modules\rollup\package.json` identifies regular Rollup and lists native platform packages. `npm ls @rollup/wasm-node` is empty. The build succeeds using this native installation; it does not prove the WASM override works. |
| Whisper and translator offline-only | **PASS with containment caveat below** | `backend\api\server.py:91-95` constructs Whisper with `offline_only=True`; `backend\core\voice.py` also defaults to `True`. `backend\core\translator\deep_offline.py` performs local CTranslate2/tokenizer loading and contains no HuggingFace/network loader. Default model directory is `models/translator`. Strict canonical containment is not enforced (Finding 8). |
| `.gitignore` protects runtime data | **PASS** | Exact entries `/data/`, `/gallery/`, `/models/`, `/media/`, and `/receipts/` are present. |
| No hardcoded `G:\june\juno_v2` in runtime/test source | **PASS** | Source-only search across app, backend, frontend, scripts, and tests returned `NO_LITERAL_ROOT_PATH_MATCHES`. |
| Ten Juno themes, including light `sill` | **PASS** | `frontend\src\lib\themes.ts` has ten keys in `ThemeKey`/`THEME_ORDER`; `sill` is `scheme: 'light'`. |
| Landing, 8-line poem, Music | **PASS** | Landing uses `PoemBox`; `PoemBox.svelte` contains eight poem lines; App and music player controls remain present. |
| V2 MuseScore path allowlist | **PASS** | `validate_musescore_exe_path` remains in `backend\core\music_studio.py`; V2 tests exercise rejected executable paths. |
| V2 shutdown token | **PASS** | `/api/system/shutdown` requires `X-Juno-Shutdown-Token`; V2 test verifies wrong/missing tokens fail. |
| V2 MusicXML DoS caps | **PASS** | 32 parts, 256 measures, 4,096 part-measures, and 4 MB output caps remain in `backend\core\music_studio.py`; tests cover the limits. |
| V2 WebView2 storage location | **PASS** | `app_desktop.py` resolves storage under `%LOCALAPPDATA%\JunoV2\WebView2`. |
| V2 `engineScheduler.ts` | **PASS** | Scheduler remains in `frontend\src\lib\engineScheduler.ts`; app and media/audio lifecycle call sites remain. |

## Detailed Findings

### F1 — Gzip dictionary imports have no decompressed-size or line cap

- **Severity:** MEDIUM
- **Confidence:** 10/10
- **Files/lines:** `backend\api\dictionary.py:97-108`; `backend\core\dictionary.py:1399-1410, 1637-1645`
- **Evidence:** The HTTP endpoint caps only compressed upload bytes at 512 MB. `.gz` files are then opened as an unbounded text stream; JSONL lines are passed directly to `json.loads()` without a maximum line length or total expanded-byte budget. Normalization also stores arbitrarily long definition strings.
- **Reproduction:** A read-only script used a temporary SQLite database and an in-memory gzip JSONL payload. A **4,963-byte** compressed payload expanded to **5,000,077 bytes**, was accepted (`imported=1`), and stored the full **5,000,000-byte** definition. The 512 MB compressed upload ceiling still allows much larger expansion.
- **Impact:** Memory/CPU exhaustion and unbounded dictionary database growth from a small compressed upload.
- **Minimal fix:** Enforce both total decompressed bytes and maximum JSONL/CSV row length while streaming; abort before parsing/staging a row that crosses either cap.

### F2 — Slide font-family value permits CSS declaration injection

- **Severity:** MEDIUM
- **Confidence:** 9/10
- **Files/lines:** `backend\core\decks.py:231-234`; `backend\core\system_fonts.py:48-80`; `frontend\src\components\SlideCanvas.svelte:510-512, 532-534`; also morph styles in `frontend\src\components\SlidesStudioView.svelte:3707, 4497` and font-picker styles in `frontend\src\components\shared\FontFamilyPicker.svelte:85, 126`
- **Evidence:** `normalize_element()` preserves arbitrary `font_family` text. Font enumeration also does not reject CSS punctuation. The value is concatenated into a CSS declaration string without escaping/allowlisting semicolons.
- **Reproduction:** `normalize_element({"kind":"text","font_family":"Arial; background-image: url(https://audit.invalid/probe)"})` preserved the value. The resulting template is `font-family: Arial; background-image: url(https://audit.invalid/probe); font-size: 20px;`. In a rendered slide this is parsed as a second CSS declaration and requests the external background resource.
- **Impact:** A crafted deck/font family can inject arbitrary CSS declarations and trigger network requests, violating the offline expectation; this is not JavaScript execution.
- **Minimal fix:** Normalize font-family values to a constrained family-name grammar or assign via `element.style.fontFamily` using a safely quoted/validated family value; do not interpolate the name into a multi-declaration style string.

### F3 — English grammar findings trigger repeated full-prefix scans

- **Severity:** MEDIUM
- **Confidence:** 9/10
- **Files/lines:** `backend\core\grammar.py:1301-1324, 1486-1490`; endpoint request ceiling in `backend\api\schemas.py:141-145`
- **Evidence:** `_add()` calls `_extract_sentence_bounds()` for every finding. For one long sentence, `_extract_sentence_bounds()` scans backwards from each match to the prior sentence boundary. Repeated matches therefore repeatedly traverse the same prefix; this is algorithmic CPU amplification, not catastrophic regex backtracking.
- **Reproduction:** `GrammarEngine().check("the the was kept could " * 1200, lang="en")` processed 27,600 characters in **4,648 ms** and returned **2,402 findings** in this environment. A 29,600-character repeated-case run took 4,795 ms. The same 29,600-character input completed in 30–87 ms for each of `tl`, `hil`, `es`, `fr`, and `ja`. No catastrophic regex behavior was confirmed in these six-language tests.
- **Impact:** A bounded but large grammar request (schema permits 200,000 characters) can occupy the synchronous API worker for a long time.
- **Minimal fix:** Precompute sentence spans once and associate findings with a span (e.g. indexed/binary-searched boundaries), instead of rescanning from each finding.

### F4 — Document file uploads are fully buffered before size checks

- **Severity:** MEDIUM
- **Confidence:** 10/10
- **Files/lines:** `backend\api\documents.py:84-91, 114-127`; `backend\core\documents.py:1252-1256`
- **Evidence:** `/api/documents/media` executes `raw = await file.read()` before `save_media_bytes()` checks the 15 MB maximum. `/api/documents/import` similarly reads the entire upload and has no size cap.
- **Reproduction:** Upload a file larger than 15 MB to `/api/documents/media`: the route materializes the complete file in memory first, then rejects it in `save_media_bytes()`. An arbitrarily large document upload is also read wholly before parsing.
- **Impact:** The media limit protects storage but not peak memory; oversized requests can exhaust server memory.
- **Minimal fix:** Enforce request/file limits while streaming reads in bounded chunks (including a clear cap for document imports), before allocating the full body.

### F5 — Duplicate/renamed headings break storyboard section jumps

- **Severity:** LOW
- **Confidence:** 10/10
- **Files/lines:** `frontend\src\components\WordStoryboardPanel.svelte:331-335, 1178-1189`; `frontend\src\components\DocumentStudioView.svelte:499-507`
- **Evidence:** Heading options use the heading text as the `<option>` value and `section_anchor`. `jumpToStoryboardAnchor()` searches for the first case-insensitive exact text match. Sync also deduplicates headings by text.
- **Reproduction:** Add two headings both named `Results`, select the second heading in a storyboard node, and click **Go to section**. Both option values are `Results`; the jump resolves to the first heading. Rename a linked heading to a nonmatching title and its saved text anchor no longer resolves.
- **Impact:** Users cannot reliably link to duplicate sections, and renamed links become stale.
- **Minimal fix:** Store stable per-heading IDs as link values and retain them through outline refresh/rename; use text only for display.

### F6 — Deleting a document/node leaves uploaded media files behind

- **Severity:** LOW
- **Confidence:** 9/10
- **Files/lines:** `backend\core\documents.py:1252-1272, 1509-1512`; `backend\api\documents.py:144-148`
- **Evidence:** Upload creates a uniquely named file under `media/`; document deletion removes only the SQLite row. Storyboard node deletion clears/updates JSON but does not invoke media cleanup. There is no reference tracking/garbage collection in the reviewed paths.
- **Reproduction:** Upload an image, attach it as the only reference in a document/storyboard, then delete the document or node. The image file remains in `media/` and its static URL remains addressable.
- **Impact:** Repeated uploads and deletions accumulate orphaned media on disk.
- **Minimal fix:** Track media ownership/references and garbage-collect only files with no remaining references; avoid deleting shared document/gallery media.

### F7 — Storyboard filename sanitizer accepts NUL bytes

- **Severity:** LOW
- **Confidence:** 9/10
- **Files/lines:** `backend\core\documents.py:100-109`; URL construction in `frontend\src\components\WordStoryboardPanel.svelte:270-273`
- **Evidence:** The sanitizer rejects literal slash, backslash, and `..`, but does not reject NUL/control characters. Percent-encoded traversal strings remain literal filename characters and are URI-encoded again by the frontend; no traversal was reproduced. An embedded NUL is returned as an accepted filename.
- **Reproduction:** `_sanitize_storyboard_image_filename("media_abc.jpg\\x00.png")` returns that filename instead of rejecting it. The frontend then builds a percent-encoded media URL that cannot refer to a valid filesystem filename.
- **Impact:** Invalid storyboard media references can persist and cause failed/static-file requests. No path traversal was confirmed for the tested `../`, `..\\`, or `%2e%2e%2f` cases.
- **Minimal fix:** Reject NUL and other control characters (or allow only a strict generated media filename pattern).

### F8 — Deep translator model path is not strictly contained

- **Severity:** LOW
- **Confidence:** 8/10
- **Files/lines:** `backend\core\translator\deep_offline.py:53-60, 76-95, 151-168`
- **Evidence:** The default path is `ROOT_DIR/models/translator`, and discovery checks it plus immediate subdirectories. However, the public constructor accepts an arbitrary `model_dir`, and `Path.is_dir()` follows symlink/junction directories; discovery does not resolve candidates and verify their canonical paths are beneath the configured translator root.
- **Reproduction:** Instantiate `DeepOfflineTranslator(model_dir=<directory outside models/translator>)` with a local `model.bin` and tokenizer, or place a directory symlink under the default root pointing outside. Discovery follows the supplied path and passes that folder to `ctranslate2.Translator`.
- **Impact:** The intended model-directory boundary is not enforced for custom construction or symlinked subdirectories. No network loading was found; this is a local filesystem containment gap.
- **Minimal fix:** Resolve the allowed root and each candidate, then reject candidates whose canonical path is not beneath `models/translator`; do not allow arbitrary `model_dir` overrides in production.

### F9 — The WASM Rollup override is not represented in the lockfile

- **Severity:** MEDIUM
- **Confidence:** 10/10
- **Files/lines:** `frontend\package.json:25`; `frontend\package-lock.json:1464-1510`
- **Evidence:** The manifest declares the WASM npm alias, but the lockfile resolves ordinary `https://registry.npmjs.org/rollup/-/rollup-4.71.1.tgz` and records Rollup’s native optional dependencies. The installed package is regular Rollup and both Windows `.node` packages exist in `frontend\node_modules\@rollup`. `npm ls @rollup/wasm-node` returned empty. Therefore the successful build uses the native Rollup installation and does not verify the WASM override.
- **Reproduction:** Inspect the lock entry at `node_modules/rollup` and installed `frontend\node_modules\rollup\package.json`; both show regular Rollup with native optional dependencies, while the declared WASM alias is absent.
- **Impact:** Lockfile-based installs do not establish the requested WASM-only setup, and local builds can depend on unsigned native binaries inside `node_modules`.
- **Minimal fix:** Regenerate and commit the frontend lockfile from the manifest using the intended override, then perform a clean install/build and verify the resolved Rollup package and absence of native platform packages.

## Requested Attack-Surface Checks — Pass/No Finding

- **Website embed URL schemes:** Frontend `new URL()` and backend `_sanitize_web_embed_url()` allow only HTTP(S). Direct backend probes rejected `javascript:`, `data:`, `file:`, `vbscript:`, mixed case, surrounding whitespace, and `java\nscript:`. Normal HTTP(S) URLs were accepted.
- **Native overlay privileges:** `app_desktop.py:315-322` creates the overlay without a `js_api` argument; the application’s bridge is supplied only to the primary window at `app_desktop.py:510-513`. No local shutdown/file bridge is exposed to the external overlay by this call.
- **Iframe / Escape:** Web embeds include a sandbox attribute. The presentation key handler processes Escape and closes the full-size embed before exiting presentation. No security bypass was confirmed in the reviewed flow.
- **PPTX hyperlink XML:** Export delegates hyperlink relationships to `python-pptx` (`backend\core\decks.py:1283-1287`); no hand-built hyperlink XML interpolation was found.
- **Dictionary FTS5:** Query tokens are restricted by `_FTS_TOKEN_RE` and SQL MATCH expressions are passed as bound parameters. No SQL/FTS injection was confirmed.
- **Dictionary parsing / duplicates:** JSONL errors identify the line and raise `ValueError`; batch DB failures roll back the active batch; duplicate rows are merged/upserted by the `(word, lang, part_of_speech)` key. Earlier batches can remain committed if a later malformed JSONL line aborts the import, so retry is not full-file atomic.
- **System font subprocess:** POSIX enumeration invokes `fc-list` with an argument list, `shell=False`, captured output, and a 3-second timeout. No command injection was confirmed.
- **Word pasted HTML, Track Changes, equations, shapes, cover pages, and citations:** Browser-side and backend sanitizers constrain tags/attributes/styles; content passes through the sanitizer before insertion/read-mode rendering. No confirmed scriptable HTML injection was found in these flows.
- **Storyboard base64 storage / node and edge caps:** No base64 image storage path was found; image uploads are written as files. `_normalize_storyboard()` caps saved scenes at 150 and edges at 300, and field strings are length-limited. No additional unbounded stored-node/edge payload was confirmed.
- **Grammar edge cases:** Current tests cover `Paul Felippe`, capitalization of `ai`, startup/portfolio/diversify/gist vocabulary, introductory-phrase comma splices, auxiliaries (`was`, `kept`, `could`), Tagalog/Hiligaynon morphology including `nagtatrabaho`, polysemous `basa`/`bata`, post-head `gid`, and nested `na`/`nga` clauses. The full 100-test suite passed.
- **Deep mode fallback:** Absent model/runtime/tokenizer states produce a `get_status()` setup hint and the engine’s Matrix fallback; model loading uses local tokenizer file APIs and CPU CTranslate2. No HuggingFace fetch path was found.
- **Context menu / resource cleanup:** `ContextMenu.svelte` removes its pointer/scroll/resize/blur listeners in effect cleanup and clears its submenu timer on destroy; coordinates are clamped to viewport dimensions. Slide presenter interval is cleared on destroy; embedded audio/video pauses on slide change/unmount; slide-stage pointer listeners and owned blob URLs are cleaned up. No additional leak was confirmed.
- **Morph / animation scheduler:** Morph presentation state clears timers on destroy; the existing `engineScheduler` remains integrated with app audio/media lifecycles. No confirmed leaked animation frame or interval was found in the reviewed additions.
