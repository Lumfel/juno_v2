# Juno v2 — Read-Only Security, Reliability & Bug Hunt Audit (`RED_TEAM_AUDIT.md`)

**Target Workspace:** `G:\june\juno_v2`  
**Audit Scope:** Full read-only source audit & non-destructive verification across all 5 categories (Security & Attack Surface, Process Lifecycle / GPU & VRAM / Web Audio, Data Integrity & Concurrency, Algorithms / Office / Study / Parity, and Theme & Preservation Regressions).  
**Target Runtime:** Windows 11 · 13th-gen Intel CPU · 16 GB RAM · NVIDIA RTX 4050 (6 GB VRAM) · External Drive `G:`.

---

## Baseline Verification & Hard-Boundary Summary

| Check | Result | Notes |
| :--- | :---: | :--- |
| Backend Test Suite (`pytest -q`) | **PASS (59/59)** | All 59 existing tests pass in isolation (`tmp_path`). |
| Frontend Type & Svelte Check (`npm.cmd run check`) | **PASS (0 errors, 0 warnings)** | Clean Svelte 5 + TypeScript compilation. |
| SQL Injection (`backend/core/*.py`) | **PASS** | Parameterized `?` bindings used everywhere; zero dynamic SQL string injection found. |
| Path Traversal Containment (`/gallery`, `/music`, `/media`, `/receipts`, SPA) | **PASS** | UUID filenames, directory-component stripping, and `.resolve()` parent checks hold across all static mounts and file routes. |
| Hard Boundaries (`G:\june\juno`, `G:\june\models`, `OLLAMA_MODELS`, `.bat`) | **PASS** | Zero runtime reads/writes/deletes outside `G:\june\juno_v2`; zero project `.bat` files. |
| Safety Boundaries (Hotlines / Clinical / Medication Phrasing) | **PASS** | Zero phone numbers/hotlines (`988`, `911`, `1-800`) and zero clinical/diagnostic/medication phrasing in prompts or UI. |
| Preserved Pages, Logo, 10 Original Themes & Strictly Opt-In AI | **PASS** | Landing Page + 8-line Poem Box, About Me, Background Music Player, authentic `JUNO_logo.svg` Clam & Pearl (2D + 3D), clean Chat interface, all 10 theme palettes, and zero auto-LLM calls across all studios are intact. |
| 100% Offline Isolation | **PARTIAL FAIL** | Zero external CDN/font URLs in source, **but** `LocalVoiceTranscriber` defaults to `offline_only=False` (H-02), and unvalidated HTML/CSS in Word/Slides + missing CSP allow runtime external requests (C-01, M-04, M-05). |

### Severity Totals

| Severity | Count |
| :--- | :---: |
| **Critical** | **13** |
| **High** | **19** |
| **Medium** | **16** |
| **Low** | **10** |

---

## CRITICAL Findings

### C-01 — Stored & DOM XSS in Juno Word Pro (`content_html`, Insertions, Links, Paste & HTML Export)
- **Category:** 1 · Security (Injection & XSS)
- **Locations:**
  - `frontend/src/components/DocumentStudioView.svelte:526-529`, `:706-714`, `:1004-1007`, `:1024-1030`, `:1096-1112`, `:2226-2243`
  - `backend/core/documents.py:921-989`, `:992-1079`, `:1382-1397`
- **Mechanism & Reproduction:**
  1. `selectDocument()` assigns `editorEl.innerHTML = doc.content_html || ...` without HTML sanitization (and the `plain_text` fallback at line 528 also skips HTML escaping).
  2. `documents.py` stores arbitrary `content_html` from `POST`/`PATCH /api/documents` verbatim and embeds it raw inside `export_html_bytes()` (`documents.py:1387-1396`).
  3. `insertGalleryArtwork()` (`:1026-1029`) and `handleUploadImage()` (`:1004-1007`) interpolate `item.title`, `item.year`, and `file.name` directly into HTML attributes/captions passed to `insertHtmlAtCaret()`.
  4. `applyHyperlink()` (`:1096-1112`) neither validates the URL scheme (allowing `javascript:` URIs) nor escapes quotes/angle brackets before HTML insertion.
  5. The `contenteditable="true"` editor (`:2226-2243`) has no `onpaste` sanitizer, so pasting formatted HTML from an external page can inject active attributes, scripts, or external `<img src="https://...">` beacons.
  - **Impact:** Any script executing on Juno's origin can read/modify all local SQLite data via `/api/*` and call `window.pywebview.api` in Desktop mode.
- **Minimal Fix:**
  - Add a strict allowlist HTML sanitizer on both backend (`backend/core/documents.py`) and frontend (before setting `editorEl.innerHTML` and inside an `onpaste` handler): allow only safe formatting tags, strip all `on*` event attributes, restrict `img[src]` to `/gallery/` or `/media/`, restrict `a[href]` to `http://`, `https://`, `mailto:`, and allowlist safe inline CSS properties.
  - Escape `caption`, `item.year`, `file.name`, `doc.plain_text`, and `url` via an `escapeHtml()` helper before DOM insertion.

---

### C-02 — 100% of File Exports Silently Cancelled in Desktop (`pywebview`) Mode
- **Category:** 4 · Desktop vs. Web Parity
- **Locations:**
  - `app_desktop.py:414-418`
  - `frontend/src/components/DocumentStudioView.svelte:630-642` (`.docx`, `.md`, `.html`)
  - `frontend/src/components/SlidesStudioView.svelte:396-406` (`.pptx`)
  - `frontend/src/components/LedgerStudioView.svelte:658-666` (`.xlsx`, `.csv`)
  - `frontend/src/components/PianoStudioView.svelte:274-298` (`.wav` via Blob URL)
- **Mechanism & Reproduction:**
  - Verified directly in `.venv`: `webview.settings['ALLOW_DOWNLOADS']` defaults to **`False`**.
  - Inside `pywebview`'s EdgeChromium backend (`on_download_starting`), when `ALLOW_DOWNLOADS` is `False`, WebView2 sets `args.Cancel = True` and aborts every `<a download>` navigation silently.
  - `app_desktop.py` never enables `ALLOW_DOWNLOADS` and provides no native save-file bridge. Clicking Export in Word, Slides, Ledger, or Piano in Desktop mode writes **zero files** while displaying a false `"Exported ..."` success toast.
- **Minimal Fix:**
  - Set `webview.settings["ALLOW_DOWNLOADS"] = True` before `webview.start(...)` in `app_desktop.py` (enabling `pywebview`'s native Windows Save dialog), and verify HTTP `res.ok` via `fetch()` before showing export success toasts.

---

### C-03 — Global `1–9` Shortcut Hijacks Typing in Juno Word / Proofread Lab & Collides with Study Rating Keys
- **Category:** 4 · App Shell / Word / Study Parity
- **Locations:**
  - `frontend/src/App.svelte:263-280`
  - `frontend/src/components/DocumentStudioView.svelte:2230` (`contenteditable="true"`)
  - `frontend/src/components/TranslatorView.svelte:725` (`contenteditable="true"`)
  - `frontend/src/components/StudyView.svelte:332-346` (`1–4` flashcard ratings)
- **Mechanism & Reproduction:**
  - `App.svelte:269-270` only ignores `INPUT`, `TEXTAREA`, and `SELECT`, omitting `active?.isContentEditable` and modifier keys (`ctrlKey`/`metaKey`/`altKey`).
  - **Repro 1:** Open Juno Word Pro or Proofread Lab, click inside the editor, and type any digit `1–9` (e.g., `"2026"` or `"1."`). Juno immediately navigates away (`1`→Home, `2`→Chat, ..., `9`→About), losing unsaved edits typed within the 550 ms save debounce.
  - **Repro 2:** Open Juno Study, reveal a flashcard, and press `1`, `2`, `3`, or `4` to rate it. `App.svelte` simultaneously navigates away to Home/Chat/Workspace/Word.
- **Minimal Fix:**
  - Update `handleKeydown` in `App.svelte:269-270`:
    ```ts
    const active = document.activeElement as HTMLElement | null;
    const tag = (active?.tagName || '').toUpperCase();
    if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || active?.isContentEditable) return;
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (page === 'study' && ['1', '2', '3', '4'].includes(e.key)) return;
    ```
    (Alternatively, require `Alt+1..9` for global navigation so bare digits never conflict with view controls.)

---

### C-04 — UTF-16 vs. Codepoint Offset Mismatch Corrupts Text on Grammar Highlights & 1-Click Fixes
- **Category:** 4 · Grammar Engine Algorithm
- **Locations:**
  - `backend/core/grammar.py:1465-1466`, `:1488-1489`, `:1833-1834`
  - `frontend/src/lib/grammarHighlight.ts:26-28`, `:54-80`
  - `frontend/src/components/DocumentStudioView.svelte:1366-1377`, `:1413-1429`
  - `frontend/src/components/TranslatorView.svelte:344-354`, `:385-401`
  - `frontend/src/components/SlidesStudioView.svelte:1390-1396`
- **Mechanism & Reproduction:**
  - Python `re.finditer` emits Unicode codepoint indices (`len("😀") == 1`), whereas JS strings and DOM `Range.setStart`/`setEnd` use UTF-16 code units (`"😀".length == 2`).
  - **Verified Reproduction:** Checking `"Hello 😀 teh cat"` returns `('spell_typo', 'teh', start=8, end=11)`. In JS, `"Hello 😀 teh cat".slice(8, 11)` evaluates to `"\uDE00 t"` (splitting the emoji's surrogate pair). Clicking **Accept** replaces `"\uDE00 t"` with `"the"`, producing corrupted text `"Hello \uD83Dtheeh cat"` (lone surrogate + mangled word).
- **Minimal Fix:**
  - Convert codepoint offsets to UTF-16 code-unit offsets via an O(N) prefix-sum table (incrementing by `2` when `ord(ch) > 0xFFFF`, else `1`) on the backend or in `grammarHighlight.ts` before slicing or creating DOM `Range` objects.

---

### C-05 — English-Pivot Translation Strips/Corrupts `[?]` Markers & Deletes Numbers, Emojis, and Non-Latin Tokens
- **Category:** 4 · 6-Language Translator Algorithm
- **Locations:**
  - `backend/core/translator/engine.py:96`, `:248-258`, `:451-463`, `:780`, `:1057-1062`
- **Mechanism & Reproduction:**
  - `_TOKEN_RE` (`engine.py:96`) excludes `[`, `]`, digits `0-9`, emojis, and all non-Latin-1 scripts (Kanji/Kana/CJK).
  - **Pivot `[?]` corruption:** In `translate()` (`:1058-1059`), leg 1 (`hil → en`) emits `"I am eating mangga[?]"`. Leg 2 (`en → ja`/`fr`/`es`) runs `_TOKEN_RE.findall(...)`, splitting `"mangga[?]"` into `['mangga', '?']`. Line 451 (`if item.endswith("[?]"):`) is unreachable dead code! The stray `'?'` causes `en → ja` (`:780`) to append `か？` (turning statements into questions), and for `ja → hil/tl/fr/es`, leg 2 deletes unknown Japanese/CJK stems entirely (`"I eat ラーメン[?]"` → `['I', 'eat', '?']`).
  - **Silent deletion:** Numbers and emojis vanish (`"I have 3 cats 😀"` → `"I have cats"`; `"12345"` → `""`).
- **Minimal Fix:**
  - Carry structured `MorphemeToken`s (or opaque placeholders for unknown tokens) across pivot legs instead of re-tokenizing serialized English text, and update `_TOKEN_RE` to preserve `[?]`-suffixed tokens, numbers (`\d+(?:[.,]\d+)*`), and non-Latin/emoji runs as passthrough tokens (`unknown=False`).

---

### C-06 — Nested `repeat` Exponential OOM Bomb & Pure-Python WAV Synthesizer CPU DoS
- **Category:** 1 & 2 · Parser & Web Audio DoS
- **Locations:**
  - `backend/core/music_studio.py:288-299` (`_expand_repeats`), `:414-575` (`parse_juno_sheet`), `:645-708` (`render_sheet_to_wav_bytes`)
  - `backend/api/music_studio.py:20-48`, `:57`, `:83`, `:98`
- **Mechanism & Reproduction:**
  1. `_expand_repeats()` performs up to 8 passes with `count <= 32` and no cap on expanded length. Six nested `repeat 32 { ... }` blocks (~100 bytes) expand to $32^6 = 1,073,741,824$ tokens (>3.2 GB string), crashing the backend with `MemoryError` / OS freeze. Four levels emit `1,048,576` events (~200 MB JSON), crashing WebView2.
  2. `render_sheet_to_wav_bytes()` caps WAV length at `180s` (bounding output buffer RAM), **but** has no event or sample-work budget. A 55-byte sheet with `repeat 32 { repeat 32 { @bar 1 [C4 E4 G4 B4]:16 } }` generates `4,096` overlapping 16-beat notes (~903 million pure-Python `_synth_sample` calls), pinning a FastAPI worker at 100% CPU for 15–30+ minutes and blocking shutdown.
- **Minimal Fix:**
  - Add `max_length=65536` to `sheet_code` in `backend/api/music_studio.py`.
  - Enforce a hard expanded character budget (`MAX_EXPANDED_CHARS = 120_000`) and max nesting depth (`4`) in `_expand_repeats`, cap parsed events (`MAX_EVENTS = 8_000`), and cap total synthesized sample evaluations (`MAX_SYNTH_OPS = 40_000_000`) in `render_sheet_to_wav_bytes`.

---

### C-07 — `OrchestraEngine.stop()` Leaves Voices Ringing & Async Unmount/Click Race Spawns Zombie `AudioContext`
- **Category:** 2 · Web Audio Lifecycle
- **Locations:**
  - `frontend/src/lib/audio/OrchestraEngine.ts:166-200`, `:338-558`
  - `frontend/src/components/PianoStudioView.svelte:162-178`, `:372-379`
- **Mechanism & Reproduction:**
  1. **Stuck ringing voices:** `OrchestraEngine` never tracks active `OscillatorNode` / `AudioBufferSourceNode` / voice `GainNode`s. Pressing `■ Stop` (`OrchestraEngine.ts:188-200`) only clears the scheduler interval; already-scheduled sustained notes (e.g., `C4:16` at 30 BPM = 32 seconds) keep playing loudly, and rapid `▶ Run` clicks layer overlapping voices.
  2. **Post-unmount zombie `AudioContext`:** Clicking `▶ Run` awaits `parsePianoSheet(...)`. If the user navigates away from Piano before the HTTP response resolves, `onDestroy` calls `engine.destroy()` (setting `this.ctx = null`). When the response arrives moments later, `handleRunSheet()` calls `engine.playScore(...)`, which calls `ensureContext()` and spawns a **brand-new `AudioContext` + `setInterval` scheduler** with no mounted UI or destructor to stop it (looping indefinitely if Loop is enabled).
- **Minimal Fix:**
  - Add a `private destroyed = false` guard in `OrchestraEngine` (set in `destroy()`, checked in `ensureContext`/`playScore`/`playNotePreview`).
  - Route score voices through a replaceable `scoreGain: GainNode` that `stop()` ramps to `0` and disconnects, and track active `AudioScheduledSourceNode`s to `.stop()` on teardown (removing them in `onended`).
  - Add a `runSeq` token + `destroyed` flag in `PianoStudioView.svelte` to cancel stale `handleRunSheet()` completions.

---

### C-08 — `LocalAudioRecorder` Leaks Live Microphone `MediaStream`, `AudioContext` & PCM Buffers
- **Category:** 2 · Hardware & Memory Leak
- **Locations:**
  - `frontend/src/lib/audioRecorder.ts:74-122`
  - `frontend/src/components/ChatView.svelte:194-236`
- **Mechanism & Reproduction:**
  1. **Unmount race:** `recorder.start()` sets `this.active = true` *after* `await navigator.mediaDevices.getUserMedia(...)`. Navigating away from Chat while `getUserMedia` is pending causes `ChatView.onDestroy` (`if (recorder?.isRecording())`) to skip cleanup. Once `getUserMedia` resolves, capture starts on the unmounted recorder—keeping the microphone LED active, `AudioContext` open, and `this.chunks` growing indefinitely (~11 MB/min) with no way to stop it.
  2. **Error leak:** `audioRecorder.ts:80-92` has no `try/catch`; if `new AudioContext()` or `createScriptProcessor()` throws after `getUserMedia` succeeds, `this.stream.getTracks()` is never stopped.
- **Minimal Fix:**
  - Add a `disposed` flag + unconditional `cancel()` called from `ChatView.onDestroy` (if `disposed` is true after `await getUserMedia`, stop all tracks immediately).
  - Wrap `start()` setup in `try { ... } catch (err) { await this.stop(); throw err; }`, clear `processor.onaudioprocess = null` in `stop()`, and cap max recording duration (e.g., 120 s).

---

### C-09 — `OfflineDictionary` Leaks an Open SQLite Connection on Every Query (`data/dictionary.db`)
- **Category:** 3 · SQLite Resource & Handle Integrity
- **Locations:**
  - `backend/core/dictionary.py:389-396`, `:399`, `:478`, `:674`, `:716`, `:802`, `:871`, `:989`, `:1023`
- **Mechanism & Reproduction:**
  - All 8 database methods use `with self._connect() as conn:`. In Python's `sqlite3`, `Connection.__exit__` commits/rolls back the transaction **without calling `conn.close()`**.
  - Every dictionary lookup, search, stats check, or grammar slang check leaks an open SQLite handle and 64 MB WAL/SHM mmap until GC runs—holding file locks on Windows, preventing WAL checkpoint truncation, and exhausting handles under sustained writing/proofreading. (`PRAGMA busy_timeout` is also omitted from `_connect()`.)
- **Minimal Fix:**
  - Add a `@contextmanager def _transaction(self)` (matching `JunoDatabase.transaction()`) that sets `PRAGMA busy_timeout=15000;`, yields `conn`, commits/rolls back, and calls `conn.close()` in `finally:`; replace all 8 `with self._connect() as conn:` sites.

---

### C-10 — FX Conversion Floor-Division Bug Corrupts Every Negative Amount / Reversal by `-1` Cent
- **Category:** 3 · Accounting Data Integrity
- **Locations:**
  - `backend/core/ledger_advanced.py:201-204`, `:206-218`, `:237-255`
- **Mechanism & Reproduction:**
  - Line 203 computes `(int(amount_cents) * m + (FX_SCALE // 2 if amount_cents >= 0 else -(FX_SCALE // 2))) // FX_SCALE`.
  - Because Python `//` floors toward $-\infty$ rather than $0$, subtracting `FX_SCALE // 2` shifts every negative integer quotient down by 1.
  - **Verified Reproduction:** For `amount_cents = -100` at exact integer rate `50.0` (`m = 50_000_000`), original `+100` converts to `+5000` while its reversal `-100` converts to **`-5001`** — leaving a permanent `-1` cent discrepancy on every multi-currency reversal.
  - Related bugs in the same method: inverse rate lookup (`:206-213`) ignores `as_of_date` and uses float `round(...)`; `unmapped_currencies` (`:243-244`) falsely flags valid 1:1 rates (`rate_micros == 1_000_000`); `consolidated_summary()` (`:237-255`) treats split entries as pure income/expense instead of iterating `splits`.
- **Minimal Fix:**
  - Use symmetric integer half-up math:
    ```python
    sign = -1 if amount_cents < 0 else 1
    converted = sign * ((abs(int(amount_cents)) * m + FX_SCALE // 2) // FX_SCALE)
    ```
  - Apply `AND effective_date <= ?` + integer rounding to inverse rates, return an explicit `found: bool` flag, and iterate `splits` in `consolidated_summary()`.

---

### C-11 — Fiscal Period Close Lock (`ledger_closed_periods`) Bypassed by Reversals, Undo, Reconciliation, Receipts & Date Formats
- **Category:** 3 · Accounting Integrity
- **Locations:**
  - `backend/core/ledger.py:287-304` (`_restore_ledger`), `:522-542` (`_assert_period_open`), `:580`, `:705`, `:764-849` (`reverse_entry`), `:1005-1017`, `:1217-1270`
  - `backend/api/schemas.py:91`, `backend/api/ledger_api.py:49`
- **Mechanism & Reproduction:**
  1. `reverse_entry()` never calls `_assert_period_open()`—it sets `voided = 1` on closed-period entries and posts reversals into closed current periods.
  2. `UndoManager._restore_ledger()` directly deletes/un-voids `ledger_entries` without checking `ledger_closed_periods`.
  3. `set_reconcile_status()`, `attach_receipt()`, and `remove_receipt()` skip period-lock checks.
  4. `_assert_period_open()` runs in a separate transaction prior to `INSERT` (TOCTOU race against `close_period()`).
  5. `entry_date` is never validated as `YYYY-MM-DD`; inputs like `"2026/01/05"` or `"2026-1-5"` evaluate `"2026-01-31" >= entry_date[:10]` as `False` (`'/' > '-'`, `'1' > '0'`), bypassing the string comparison lock completely.
- **Minimal Fix:**
  - Strictly validate/normalize `entry_date` with `date.fromisoformat()`; pass the active `BEGIN IMMEDIATE` `conn` into `_assert_period_open(conn, workspace_id, entry_date)`; enforce it across `record_entry`, `record_split_entry`, `reverse_entry` (both original and reversal dates), `_restore_ledger`, `set_reconcile_status`, and receipt mutations.

---

### C-12 — `monthly_trends()` Silently Reports Today's Net Worth for 5 Months Every Year
- **Category:** 3 · Financial Reporting Integrity
- **Locations:**
  - `backend/core/ledger_reports.py:19-25`, `:206`, `:427-428`
- **Mechanism & Reproduction:**
  - Line 428 calls `self.balance_sheet(workspace_id=workspace_id, as_of_date=f"{ym}-31")`.
  - For February, April, June, September, and November, `f"{ym}-31"` is an invalid calendar date (`2026-02-31`, `2026-04-31`, etc.). `_parse_iso_date()` catches `ValueError` and silently substitutes `date.today()`, causing 5 of 12 months in financial trend charts to plot **today's Net Worth** instead of that month's actual ending Net Worth.
- **Minimal Fix:**
  - Compute the true month end via `calendar.monthrange(y, m)[1]` (e.g., `last_d = f"{ym}-{calendar.monthrange(y, m)[1]:02d}"`) and pass `last_d` to both `_period_pnl_totals` and `balance_sheet`.

---

### C-13 — Chat Composer Permanently Freezes on Network/Stream Error & Leaks Streams Across Session Switches
- **Category:** 3 · Ollama Streaming Reliability
- **Locations:**
  - `frontend/src/lib/bridge.ts:2061-2121`
  - `frontend/src/components/ChatView.svelte:83-150`, `:174`, `:232-236`
- **Mechanism & Reproduction:**
  1. `ChatView.svelte:93-147` sets `streaming = true` and `await`s `streamChat(...)` with **no `try/catch/finally`**. `bridge.ts` has no `try/catch` around `fetch()` or `reader.read()`. Any backend restart or connection reset throws an unhandled rejection, skipping `streaming = false` and **permanently locking the chat input and Send button** (`disabled={streaming}`) until full app reload.
  2. If an SSE stream closes cleanly without emitting `event: done` or `event: error`, `streamChat` resolves silently with a truncated bubble.
  3. `ChatView.svelte` never passes an `AbortController.signal` to `streamChat` and never aborts on `startNewSession()` (`:174`) or `onDestroy()` (`:232-236`): clicking `+ New` mid-stream lets the previous stream keep writing tokens into the new session.
- **Minimal Fix:**
  - Wrap `fetch` and `reader.read()` in `try/catch/finally` in `bridge.ts` (invoking `handlers.onError` on errors or missing `done`, calling `decoder.decode()` flush, normalizing `\r\n`, and releasing `reader` in `finally`).
  - Wrap `await streamChat(...)` in `try/finally { streaming = false; }` in `ChatView.svelte`, and abort an active `AbortController` in `startNewSession()` and `onDestroy()`.

---

## HIGH Findings

### H-01 — DNS Rebinding & Cross-Site Simple-Request CSRF Against Localhost FastAPI
- **Category:** 1 · Localhost Attack Surface
- **Locations:** `backend/api/server.py:117-127`, `app_web.py:31-36`, and multipart POST routes (`api/gallery.py:58`, `api/documents.py:77,107`, `api/decks.py:95`, `api/dictionary.py:86`, `api/ledger_api.py:311,400`, `api/routes.py:306`)
- **Mechanism & Impact:**
  1. `server.py` lacks `TrustedHostMiddleware`, leaving Web mode (`127.0.0.1:8000`) open to DNS rebinding from any website visited in the same browser—granting full read/write access to chats, ledger, documents, and Ollama tools.
  2. `multipart/form-data` POSTs are CORS-safelisted ("simple") requests that bypass preflight; without `Origin` / `Sec-Fetch-Site` validation, a third-party website can submit cross-site uploads into Juno's import/gallery/receipt endpoints.
- **Minimal Fix:** Add `TrustedHostMiddleware(allowed_hosts=["127.0.0.1", "localhost"])` and an ASGI middleware rejecting mutating requests (`POST`/`PUT`/`PATCH`/`DELETE`) with `Sec-Fetch-Site: cross-site` or a non-localhost `Origin` header.

---

### H-02 — Offline Isolation Violation: `LocalVoiceTranscriber` Defaults to `offline_only=False`
- **Category:** 1 & 2 · Offline Isolation
- **Locations:** `backend/core/voice.py:49`, `:140-149`; `backend/api/server.py:84`
- **Mechanism & Impact:** When no cached Whisper model exists in `G:\june\juno_v2\models\whisper`, `local_dir` is `None` and `self.offline_only` defaults to `False`, causing `WhisperModel("small", ..., local_files_only=False)` to initiate an outbound HTTPS download from HuggingFace Hub during `POST /api/voice/transcribe`—violating the 100% offline requirement.
- **Minimal Fix:** Default `offline_only: bool = True` in `LocalVoiceTranscriber.__init__` and pass `offline_only=True` in `server.py:84`.

---

### H-03 — Excel `.xlsx` & `.csv` Formula Injection (+ Ignored Date/Month Filters & Split Rows in Workbook Formulas)
- **Category:** 1 & 3 · Export Security & Financial Accuracy
- **Locations:** `backend/core/ledger_excel.py:19-49`, `:72-80`, `:109-118`, `:137-177`, `:191`, `:203`, `:215`, `:241`, `:263-270`
- **Mechanism & Impact:**
  1. `export_csv_bytes()` writes user-controlled fields (`description`, `payee`, `category`, `account`, `tags`) verbatim without neutralizing leading `=`, `+`, `-`, `@`, `\t`, `\r` formula triggers.
  2. `export_excel_workbook_bytes()` initializes `xlsxwriter.Workbook(output, {"in_memory": True})` where `strings_to_formulas` defaults to `True`, compiling any user string starting with `=` into a live Excel formula.
  3. `Transactions` dumps all-time entries while Dashboard/Budget `=SUMIFS` omit date-range/`ym` criteria (showing all-time totals under filtered headers) and write split entries as a single `category="Split"` row (missing split categories in `=SUMIFS`).
- **Minimal Fix:** Neutralize formula-leading characters in `export_csv_bytes`; pass `{"in_memory": True, "strings_to_formulas": False, "strings_to_urls": False}` and use `write_string()` for user text cells; include date-range criteria in `=SUMIFS` formulas and expand split postings.

---

### H-04 — `_on_closing` WinForms UI-Thread Deadlock & `close_to_tray` Bypassed on Alt+F4 / Taskbar Close
- **Category:** 2 & 4 · Desktop Shutdown Lifecycle
- **Locations:** `app_desktop.py:82-102`, `:238-242`, `:376-389`
- **Mechanism & Impact:**
  1. `_on_closing()` runs synchronously on the WinForms UI thread and blocks inside `silence_window_audio(window, release=True, timeout_s=0.35)` waiting on a worker thread calling `window.evaluate_js(...)`. Because `evaluate_js` marshals back to the blocked WinForms UI thread, it **deadlocks for the full 350 ms timeout** on every native close and fails to run `_JS_SHUTDOWN_AUDIO`.
  2. `_on_closing()` never checks `bridge._close_to_tray`, so Alt+F4 and taskbar close terminate the app even when "Minimize to tray on close" is enabled.
- **Minimal Fix:** In `_on_closing()`, if `bridge._close_to_tray and tray.active and not quitting.is_set()`, dispatch `bridge.hide_to_tray` on a background thread and `return False` to cancel native close. Do not block the UI thread on `evaluate_js`; rely on frontend `beforeunload`/`pagehide` for native close audio teardown.

---

### H-05 — `atexit` `ThreadPoolExecutor` Hang Keeps `pythonw.exe` Alive Invisibly After Close
- **Category:** 2 · Process Lifecycle (Orphan Processes)
- **Locations:** `app_desktop.py:310-312`, `:419-435`; `backend/api/routes.py:314-319`; `backend/core/reminders_ticker.py:86-93`
- **Mechanism & Impact:**
  - `app_desktop.py:433-435` only triggers `os._exit(0)` if a **non-daemon** thread is alive (`not t.daemon`).
  - `asyncio.to_thread()` (`voice_transcribe`, `check_due_once`) uses `concurrent.futures.ThreadPoolExecutor`, whose workers are **daemon** threads—so `lingering` evaluates to `[]` and skips `os._exit(0)`. Python's `atexit` hook `concurrent.futures.thread._python_exit()` then unconditionally `.join()`s every active executor worker, hanging `pythonw.exe` invisibly in the background for 10–30+ seconds (or forever on blocked tasks) with no window or tray icon. Active SSE streams also stall shutdown for 3.5 s.
- **Minimal Fix:** Change line 434 to `if lingering or server_thread.is_alive(): os._exit(0)` and configure `timeout_graceful_shutdown=1` in `uvicorn.Config(...)`.

---

### H-06 — Minimize-to-Tray & Shutdown Audio Hooks Miss `OrchestraEngine` & `LocalAudioRecorder`
- **Category:** 2 · Process Lifecycle & Audio
- **Locations:** `app_desktop.py:52-79`, `:208-215`; `frontend/src/lib/musicPlayer.ts:87-88`; `frontend/src/lib/audio/OrchestraEngine.ts:74-234`; `frontend/src/lib/audioRecorder.ts:61-123`
- **Mechanism & Impact:** `_JS_PAUSE_AUDIO` / `_JS_SHUTDOWN_AUDIO` only invoke `window.__junoPauseAudio` (hooked solely by `JunoMusicPlayer`) and pause `<audio>`/`<video>` tags. Hiding to tray leaves `PianoStudioView`'s Web Audio `OrchestraEngine` playing invisibly and `ChatView`'s `LocalAudioRecorder` recording the microphone.
- **Minimal Fix:** Dispatch custom events (`window.dispatchEvent(new Event('juno:pause-audio'))` / `'juno:shutdown-audio'`) and subscribe `JunoMusicPlayer`, `OrchestraEngine`, and `LocalAudioRecorder`.

---

### H-07 — `GalleryEngine.dispose()` Omits `renderer.forceContextLoss()`, Retaining WebGL2 VRAM in WebView2
- **Category:** 2 · GPU / RTX 4050 6 GB VRAM Protection
- **Locations:** `frontend/src/lib/gallery/GalleryEngine.ts:1395-1425`
- **Mechanism & Impact:** While `GalleryEngine` properly disposes geometries, materials, textures, and `reflectRT` (and caps `dpr <= 1.5` and `MAX_UPLOAD_TEX = 2048`), `this.renderer.dispose()` alone does not release the Chromium/ANGLE/D3D11 WebGL2 context and swap-chain VRAM until GC collects the detached canvas—competing with Ollama's 6 GB VRAM budget and risking Chromium's 16-context limit after repeated Gallery visits.
- **Minimal Fix:** Call `this.renderer.forceContextLoss()` before `this.renderer.dispose()`, then zero `domElement.width = 0; domElement.height = 0;` before DOM removal.

---

### H-08 — `TwinkleCanvas` `requestAnimationFrame` Loop Never Pauses When `document.hidden` Is True
- **Category:** 2 & 5 · GPU/CPU Efficiency
- **Locations:** `frontend/src/lib/audio/TwinkleCanvas.ts:130-136`, `:198-212`
- **Mechanism & Impact:** `frame()` calls `rafId = requestAnimationFrame(frame)` unconditionally **before** checking `if (document.hidden || !ctx) return;` and registers no `visibilitychange` listener—violating `rules.md`. It also redraws the HiDPI canvas at 60 fps continuously while Piano Studio is idle (`stars.length === 0 && rings.length === 0`).
- **Minimal Fix:** Schedule the next RAF only at the end of `frame()` when `!destroyed && !document.hidden && (stars.length > 0 || rings.length > 0)`, wake the loop in `burst()`, and manage pause/resume via a `visibilitychange` listener cleaned up in `destroy()`.

---

### H-09 — Juno Sheet Parser `OverflowError`/HTTP 500 Crashes (`@bar inf`, Huge `tempo`, `NaN` Mixer) & Mid-Playback BPM Burst Explosion
- **Category:** 2 · Web Audio & Parser Reliability
- **Locations:**
  - `backend/core/music_studio.py:275-285`, `:365-369`, `:438-460`, `:578`, `:672-699`; `backend/api/music_studio.py:83-96`
  - `frontend/src/lib/audio/OrchestraEngine.ts:154`, `:248-308`; `frontend/src/components/PianoStudioView.svelte:453-460`
- **Mechanism & Reproduction:**
  1. **Verified:** `parse_juno_sheet("@bar inf C4")` raises `OverflowError: cannot convert float infinity to integer` (HTTP 500). A 400-digit `tempo` also overflows to `inf` → `OverflowError`. `@bar 999999 C4` sets `total_beats = 3,999,993` (29 days). `C4:nan` silently becomes a 16-beat note. `NaN`/null mixer `volume`/`pan` causes HTTP 500 in `/api/piano/export-wav`.
  2. Dragging the BPM slider during playback mutates `this.bpm` without re-anchoring `this.startAudioTime`, causing `schedulerTick()` to fire dozens/hundreds of past notes and metronome clicks simultaneously (with no per-tick polyphony cap).
- **Minimal Fix:** Check `math.isfinite()` on all numeric tokens and mixer fields, cap `@bar <= 512` (and `total_beats <= 2048`), re-anchor `this.startAudioTime` on live BPM change, skip stale events `> 0.25 s` behind `ctx.currentTime`, and cap voices scheduled per tick (e.g., 64).

---

### H-10 — SQLite `DEFERRED` Lock-Upgrade Deadlocks, Shrunk `busy_timeout`, and Non-Atomic `executescript()` Migrations
- **Category:** 3 · SQLite Concurrency & Schema Safety
- **Locations:** `backend/core/db.py:365-384`, `:388-546` (and `executescript()` in `decks.py:800`, `documents.py:844`, `gallery.py:106`, `ledger_advanced.py:95`, `ledger_automation.py:196`, `music_studio.py:728`, `study.py:200`)
- **Mechanism & Impact:**
  1. Python `sqlite3` starts `DEFERRED` transactions; concurrent read→write upgrades across FastAPI threadpool workers + `ReminderTicker` immediately raise `OperationalError: database is locked` without waiting on `busy_timeout`.
  2. Line 371 sets `PRAGMA busy_timeout=5000;` after `timeout=10.0`, halving the timeout to 5 s, and line 367 executes `PRAGMA journal_mode=WAL;` on every single query.
  3. `conn.executescript()` issues an implicit `COMMIT` and runs DDL in autocommit mode, breaking enclosing `with self.transaction()` atomicity during V2/V3 migrations and creating an FTS5 trigger-drop window.
- **Minimal Fix:** Support `transaction(immediate=True)` using `isolation_level=None` + `BEGIN IMMEDIATE` for read-modify-write paths; align `PRAGMA busy_timeout=10000;`; run `PRAGMA journal_mode=WAL;` once during init; execute migration DDL statements inside explicit `BEGIN IMMEDIATE ... COMMIT` instead of `executescript()`.

---

### H-11 — Non-Atomic Undo Stack, Concurrency Race, FK Crash on Reversed Entry, Orphaned Receipts & Lost Workflow Edges
- **Category:** 3 · Undo Atomicity & Referential Integrity
- **Locations:**
  - `backend/core/ledger.py:163-208`, `:287-304`, `:584-625`, `:709-762`, `:773-849`
  - `backend/api/routes.py:127-293`, `:338-378`, `:442-452`; `backend/api/ledger_api.py:246-247`; `backend/core/ollama.py:560-570`
- **Mechanism & Impact:**
  1. Mutations commit in Transaction 1 and write `undo_log` in Transaction 2; callers then guess the `undo_id` via `undo.list_entries(limit=1)` (returning another concurrent request's ID under concurrency).
  2. `undo_last()` reads the top ID in Tx 1 and updates `undone = 1` in Tx 2 without `AND undone = 0`, allowing concurrent double-undo races.
  3. `_restore_ledger()` executes `DELETE FROM ledger_entries WHERE id = ?`. If that entry was later reversed (`reverses_id`), `PRAGMA foreign_keys=ON` raises unhandled `sqlite3.IntegrityError` (HTTP 500). It also deletes reconciled entries and leaves attached `receipts/` files orphaned on disk.
  4. Deleting a `workflow_node` (`routes.py:366-377`) cascades deletion to `workflow_edges`, but undo only snapshots the node—permanently losing all connected edges on Undo.
- **Minimal Fix:** Add `UndoManager.record_in_conn(conn, ...)` inside the mutation's `BEGIN IMMEDIATE` transaction returning `undo_id` directly; guard undo with `WHERE id = ? AND undone = 0`; block `_restore_ledger` delete when reconciled, closed, or referenced by a reversal; unlink receipt files post-commit; snapshot and restore connected `workflow_edges`.

---

### H-12 — Bank Import (`commit_import`) & Recurring Billing (`post_due_recurring`) Concurrency Races, Partial Commits & `.xlsx` Column Shift
- **Category:** 3 · Ledger Automation Integrity
- **Locations:** `backend/core/ledger_automation.py:47-55`, `:83-107`, `:137-183`, `:404-490`, `:567-612`; `backend/api/ledger_api.py:417-423`, `:446-451`
- **Mechanism & Impact:**
  1. `commit_import()` checks hashes, inserts `ledger_entries` (without populating `import_hash`), then inserts `ledger_imports` in a second transaction—allowing concurrent double-imports and partial commits on mid-batch closed-period errors (unhandled `ValueError` → HTTP 500).
  2. `ledger_imports.entry_id` has no `ON DELETE CASCADE`, so undoing an imported entry permanently blocks re-importing it.
  3. `compute_import_hash()` omits `account` and same-day occurrence index (dropping legitimate identical same-day purchases) and runs *after* rule matching.
  4. `_read_xlsx_rows()` (`:165-180`) ignores cell coordinate `r="D2"`, shifting columns left whenever any cell is blank; `_parse_money_to_cents()` uses `float(...) * 100` instead of `Decimal`.
  5. `post_due_recurring()` commits entries per occurrence before updating `next_due_date` in a separate transaction—double-posting on concurrent calls or partial closed-period failure (HTTP 500).
- **Minimal Fix:** Run `commit_import` and each `post_due_recurring` schedule inside a single `BEGIN IMMEDIATE` transaction (claiming `ledger_imports` unique key first and guarding `UPDATE ledger_recurring ... WHERE id = ? AND next_due_date = ?`); parse `.xlsx` cell column refs `r` and money with `Decimal`; catch `ValueError` → HTTP 400 in `ledger_api.py`.

---

### H-13 — Ollama SSE Disconnect Leaks `httpx.AsyncClient`/GPU Stream, Swallows Mid-Stream `{"error"}`, Crashes on Malformed Tool Calls & Blocks Event Loop
- **Category:** 3 · Ollama Streaming & Tool Orchestration
- **Locations:** `backend/api/routes.py:634-755`; `backend/core/ollama.py:412`, `:436-609`, `:691-781`
- **Mechanism & Impact:**
  1. On client disconnect during SSE streaming (`routes.py:692-699`), `stream_chat()` is not wrapped in `contextlib.aclosing()`, leaking the `httpx.AsyncClient` socket and leaving Ollama generating on GPU until GC.
  2. Both `stream_chat()` (`:709-716`) and `run_routed_turn()` (`:759-777`) ignore HTTP 200 JSON `{"error": "..."}` packets from Ollama (e.g., OOM/runner crash), silently saving `"..."` / `"Done."` with `event: done`. Also `routes.py:750` emits empty string `""` for `httpx.ReadTimeout("")`.
  3. `run_routed_turn()` (`:766-768`) does not wrap `json.loads` or `executor.execute()` in `try/except`: malformed JSON, `"#3"` IDs, `"$250"` amounts, or closed-period `ValueError` on tool #2 crash the turn and discard tool #1's `tool_events`/`undo_ids` (silent DB mutation with no Undo toast). `update_setting` (`:454-468`) also fails to validate keys against the tool allowlist.
  4. `chat_stream` calls synchronous SQLite/tool code directly on the `asyncio` event loop (and re-instantiates `LedgerAutomationService`, running DDL inside a tool call!).
- **Minimal Fix:** Wrap `stream_chat` in `async with aclosing(...)`; raise on `packet.get("error")` and format `str(exc) or type(exc).__name__`; catch tool parse/execution exceptions and return `{"ok": False, "error": str(exc)}` to the model; validate `update_setting` keys; offload sync DB/tool calls with `asyncio.to_thread()` using injected services.

---

### H-14 — Grammar Engine O(N²) ReDoS, Uncached Levenshtein DoS & High-Impact Everyday/US↔UK False Positives
- **Category:** 4 · Grammar Engine Algorithm
- **Locations:** `backend/core/grammar.py:58`, `:241-245`, `:484-841`, `:1123-1150`, `:1414-1419`, `:1550`, `:1577`, `:1714-1776`, `:1824-1840`; `backend/core/dictionary.py:242`; `backend/api/schemas.py:141-147`
- **Mechanism & Verified Reproduction:**
  1. **Quadratic O(N²) ReDoS:** Line 1550 (`\n\s*`) on `"\n"*8000 + "A"` took `360.7 ms` (scaling ~3.8× per 2× length); line 1577 (` +([,.;:!?])`) on `" "*8000 + "a"` took `270.3 ms`. `_suggest_spelling()` runs uncached Damerau-Levenshtein over ~2,400 words per unknown token with no `GrammarCheckRequest.text` `max_length`.
  2. **Everyday English flagged as Gen Z slang:** Verified `GrammarEngine().check("I ate lunch.", register="formal")` flags `"ate"` as Gen Z slang (`"consider 'delivered an outstanding performance'"`) because `"ate"` is absent from `_CORE_ENGLISH_WORDS`. Conversely, ~20 slang terms already in `_KNOWN_WORDS` (`hip`, `shade`, `cap`, `bet`, `fire`) are never flagged in Formal mode.
  3. **Misspelling & context-blind US↔UK rewrites:** `("humorous", "humourous")` (`:58`) suggests a misspelling in both dialects; `"Open the ZIP file on a flat surface and lift it."` rewrites `ZIP`→`ZIPPER`, `flat`→`apartment`, `lift`→`elevator`; `"We visited Pearl Harbor with Mr. Gray."` rewrites `Harbor`→`Harbour` and `Gray`→`Grey` because dialect checks run before proper-noun/acronym skips.
- **Minimal Fix:** Anchor both regexes (`(?<=\n)[ \t]*` and `(?<![ ]) +([,.;:!?])`); memoize `_suggest_spelling` and cap `text` at `max_length=200_000`; add common irregular verbs (`ate`, `flew`, `swam`, etc.) to `_CORE_ENGLISH_WORDS`; remove `"humourous"` and ambiguous lexical pairs (`zip/zipper`, `flat/apartment`, `lift/elevator`, `torch/flashlight`); run proper-noun/acronym guards before dialect checks.

---

### H-15 — 6-Language RBMT Transfer Bugs (Japanese Negation Drop, Austronesian Stative/Reduplication, Romance Irregulars & Gender)
- **Category:** 4 · 6-Language Translator Algorithm
- **Locations:** `backend/core/translator/engine.py:349`, `:374-396`, `:701-885`; `backend/core/translator/japanese.py:160-200`, `:266`, `:293-299`; `backend/core/translator/romance.py:119-147`, `:355-356`; `backend/core/translator/lexicon_data.py:130-170`
- **Mechanism & Reproduction:**
  1. **Japanese:** `ja → en` (`engine.py:823-838`) drops `active[verb_idx + 1:]` (silently dropping negation `ない`, inverting sentence polarity); `tokenize_japanese` (`japanese.py:266`) stops at length 2 (`range(..., 1, -1)`), swallowing known 1-char kanji (`水`, `本`, `猫`); `kana_to_romaji` leaks raw `っ` and `ゔ`; `en → ja` forces `を` on adverbs (`"I walk today"` → `私は今日を歩きます`); multi-sentence inputs merge sentence 2 into sentence 1's object.
  2. **Tagalog / Hiligaynon:** `mag-` future reduplication (`"Magsusulat ako"`) is misclassified as progressive (`:384`); stative/base verbs are forced into progressive (`"nagmamay"`, `"naggugusto"`); vowel-initial reduplication (`:867-885`) takes `lemma[:2]` (`"nagininom"`, `"nagararal"`) and hyphenated `nag-aaral` emits `[?]`.
  3. **French / Spanish:** `_FR_PAST_PART` and `_ES_PRETERITE_1S` (`romance.py:119-147`) are never queried by `analyze_romance_word()` (`"j'ai bu"`, `"yo hice"` emit `[?]`); alias `("es", "tu"): "tú"` (`engine.py:349`) turns `"Tu casa"` ("Your house") into `"You house"`; shared single gender column produces `"la mar"`, `"la camino"`, `"la agua"`.
- **Minimal Fix:** Split sentences before structural transfer; preserve post-verb negation in `ja → en`; change `japanese.py:266` loop bound to `0`; fix `mag-` aspect, hyphen stripping, stative verbs, and vowel reduplication; wire `_FR_PAST_PART`/`_ES_PRETERITE_1S` into `analyze_romance_word()`; remove unconditional `("es", "tu")` alias; separate FR/ES genders + handle stressed `a-` (`el agua`).

---

### H-16 — Juno Word & Slides Export/Import Fidelity Mismatches & Slides Proofread Substring Corruption
- **Category:** 4 · Office Modules (Word & Slides)
- **Locations:**
  - `frontend/src/components/DocumentStudioView.svelte:123`, `:238-280`, `:882-900`, `:1924-1925`, `:2163-2175`; `backend/core/documents.py:326-418`, `:489-675`, `:732-788`, `:1196-1341`, `:1425-1585`
  - `backend/core/decks.py:47-54`, `:946`, `:983-1028`, `:1081`, `:1140-1157`, `:1218-1389`; `frontend/src/components/SlidesStudioView.svelte:248`, `:1381-1416`, `:2546-2548`; `frontend/src/components/SlideCanvas.svelte:98-103`, `:757`, `:777`
- **Mechanism & Reproduction:**
  1. **Word DPI & Export Loss:** Canvas uses 96 px/in while `paperMarginPx`/`paperIndentStyle` use 72 px/in (25% narrower on screen than `.docx`); ruler ticks ignore page size/orientation; `export_docx_bytes()` never writes `line_spacing`; Format Painter inline `<span>` styles and `rgba`/`#fff` colors are dropped; `.docx` import discards page setup, margins, images, page breaks, and inline styles; `.md` export drops page breaks & footnotes; `<figcaption>` bleeds into the next paragraph.
  2. **Slides Theme & Round-Trip Loss:** `match_juno` exports hardcoded Paul's Blue (`#0A1329`) instead of the active Juno theme (dark-on-dark unreadable slides from light `sill` theme); gradients & background images are dropped; `.pptx` import forces `swiss_white` (white-on-white round-trip for dark decks), hardcodes charts to `bar`, and drops shapes; negative bar/line chart values clip off-canvas in `SlideCanvas.svelte:757,777`.
  3. **Slides Proofread Corruption:** Accepting a fix from `ProofreadSidebar` (`SlidesStudioView.svelte:1397-1409`) uses unanchored `indexOf`/`replace` across all textboxes—fixing lowercase `"i"` turns `"Visual Story"` into `"VIsual Story"`. Presenter mode also previews hidden slides as `nextSlide`.
- **Minimal Fix:** Unify Word screen math at 96 px/in with dynamic ruler width; export `line_spacing`, `<span>` styles, and `rgba`/3-hex colors; resolve `match_juno` via `db.get_setting("theme", "paul")` and preserve background/chart types on `.pptx` import; map slide proofread findings to `(elementId, utf16Start, utf16End)`.

---

### H-17 — Juno Study SM-2 `Again` Queue Vanishing, Timestamp/Timezone Streak Bugs & Cloze Parser Failures
- **Category:** 4 · Study & Flashcards Algorithm
- **Locations:** `backend/core/study.py:30`, `:86-120`, `:123-167`, `:175`, `:206`, `:334`, `:387`, `:474-589`; `backend/core/db.py:52-54`; `frontend/src/components/StudyView.svelte:74`, `:431`
- **Mechanism & Verified Reproduction:**
  1. Rating a card **Again** sets `next_review_at = now + 10 min`, which immediately fails `allCards.filter(c => c.is_due)` (`StudyView.svelte:74`), vanishing the card with `"All caught up!"` instead of re-queuing it in the session.
  2. `utc_now_iso()` (`db.py:54`) emits `+00:00` (`'+' = 43`) while `study.py` emits `Z` (`'Z' = 90`), breaking SQLite lexicographical `<=` equality at exact second `T`.
  3. `get_stats()` computes streaks and `history_7d` strictly in UTC, misattributing morning/evening reviews to the wrong day for non-UTC users (e.g., UTC+8 / UTC-5); intervals have no upper cap.
  4. **Verified:** `parse_cloze("The ratio is {{c1::3:2}}")` returns `has_cloze: False` because `_CLOZE_RE` (`[^}:]+?`) rejects any single colon (`3:2`, `14:30`, URLs) or `{}` brace; `_enrich_card` hardcodes `target_index=1`, so `{{c2::...}}`/`{{c3::...}}` are never tested.
- **Minimal Fix:** Standardize timestamps to a single format (`Z`); re-queue intra-session lapsed cards (`next_review_at <= now + 15 min`) in `StudyView`; compute streaks/due days in local timezone and cap `interval_days <= 36500`; update `_CLOZE_RE` to `r"\{\{c(\d+)::((?:(?!::|\}\}).)+)(?:::((?:(?!\}\}).)+))?\}\}"` and support cycling/generating cards for `c2+`.

---

### H-18 — `@media print` Leaks App Navigation Rail, Statusbar & Canvases onto Printed PDFs
- **Category:** 4 · Desktop & Web Print Parity
- **Locations:** `frontend/src/app.css:762-781`; `frontend/src/App.svelte:386`, `:392`, `:652`, `:705`, `:808`
- **Mechanism & Impact:** `app.css:769-780` hides obsolete selector `#canvasBg` instead of `#ambientCanvas`, `#particleStage`, `.pc-rail`, `.mobile-subnav`, and `.pc-statusbar`, and omits `.pc-shell-main` margin resets—overlaying app chrome and background canvases onto Word/Slides PDF prints in both Desktop and Web modes.
- **Minimal Fix:** Add `#ambientCanvas, #particleStage, .pc-rail, .mobile-subnav, .pc-statusbar` to `@media print { display: none !important; }` and reset `.pc-shell-main { margin: 0 !important; padding: 0 !important; }`.

---

### H-19 — Severe Theme Contrast Failures Across `sill` Light Mode, `mirage`, and Light-Accent Dark Themes
- **Category:** 5 · Theme & Contrast Compliance
- **Locations:**
  - `frontend/src/components/DocumentStudioView.svelte:3358-3362` (`.paper-sheet.paper-dark`: `#111827` bg + `var(--ink)` `#102033` in `sill` → **~1.1:1 invisible text**)
  - `frontend/src/components/SlideCanvas.svelte:689`, `:1064-1067` (`<th style="background: {theme.accent}; color: #ffffff;">` → **~1.27–1.8:1 invisible headers** in 8/10 Juno themes + `monochrome_noir`)
  - `frontend/src/components/LedgerStudioView.svelte:1110`, `:1255`, `:1856-1864`, `:1952-1955`, `:2112-2122`, `:2178-2197`, `:2268` (dark-only pastels `#34d399`/`#f87171`/`#93c5fd`/`#fca5a5`/`#38bdf8` + 16%-alpha modal over 65% dark backdrop in `sill`)
  - `frontend/src/components/PianoStudioView.svelte:824-827`, `:916-957`, `:1033`, `:1108-1125` (`.white-key.pressed` white on pastel `--accent`, `.k-hint` invisible gray in `mirage`, `.black-key` dark blue on `#0f172a` in `sill`, `#fca5a5` `.stop-btn`)
  - `frontend/src/app.css:16`, `:32-37` (`--warn: #ff9f7a` un-overridden in `sill`), plus dark modal backdrops in `DocumentStudioView.svelte:3573`, `SlidesStudioView.svelte:3327`, `StudyView.svelte:1279`, and hardcoded `#fca5a5`/`#f87171` danger buttons across Word/Slides/Translator.
- **Minimal Fix:**
  - Set `color: #e8f0fb;` on `.paper-sheet.paper-dark` (or use `rgba(var(--panel-rgb), 0.86)`).
  - Add a luminance helper in `SlideCanvas.svelte` (`luminance(hex) > 0.45 ? '#0b0b0d' : '#ffffff'`) for table headers.
  - Define light-mode semantic tokens (`--warn: #b45309; --danger: #b91c1c; --ok: #047857; --transfer: #1d4ed8;`) and opaque light modal surfaces (`rgba(236, 243, 250, 0.94)` over `rgba(16, 32, 51, 0.34)` backdrop) under `html[data-scheme='light']`.
  - Fix Piano keys: `.white-key.pressed { background: var(--brand); color: var(--brand-ink); }`, `.k-hint { color: #0f172a; }`, `.black-key { color: #e2e8f0; }`.

---

## MEDIUM Findings

### M-01 — Unverified Receipt Uploads & Inline Same-Origin `/receipts/*.pdf` Serving
- **Category:** 1 · File Handling
- **Locations:** `backend/core/ledger.py:26-27`, `:1217-1252`; `backend/api/server.py:140`
- **Mechanism:** `attach_receipt()` checks only filename extension (`.png`/`.jpg`/`.webp`/`.pdf`) without Pillow verification or `%PDF-` magic-byte validation, and `/receipts` is mounted via `StaticFiles` without `Content-Disposition: attachment` or `X-Content-Type-Options: nosniff`, allowing active PDF content to render inline on Juno's origin.
- **Minimal Fix:** Verify image receipts with Pillow `Image.open(...).verify()` and PDFs with `raw_bytes.startswith(b"%PDF-")`; serve `/receipts/{filename}` via a dedicated route with `X-Content-Type-Options: nosniff` and `Content-Disposition: attachment` for PDFs.

### M-02 — Unbounded File Uploads, Zip-Bomb / Stdlib XML Parsing & Unverified `.pptx` Image Extraction
- **Category:** 1 & 2 · File Handling / Memory DoS
- **Locations:** `backend/api/gallery.py:65`, `documents.py:79,112`, `decks.py:100`, `dictionary.py:88`, `ledger_api.py:313,406`, `routes.py:311`; `backend/core/gallery.py:138-193`, `documents.py:1217`, `decks.py:1205,1228-1235`, `ledger_automation.py:137-183`
- **Mechanism:** Most upload endpoints call `await file.read()` with zero byte limit (or check 15 MB only after buffering entire body into RAM). Gallery stores unscaled 8K+ images (132+ MB RGBA decode in WebView2). `.docx`/`.pptx`/`.xlsx` importers open ZIP archives without capping total uncompressed size (zip-bomb), `_read_xlsx_rows()` uses stdlib `xml.etree.ElementTree`, and `decks.py:1228-1235` writes raw `shape.image.blob` to `media/` without Pillow verification.
- **Minimal Fix:** Implement a chunked `read_upload_limited(file, max_bytes)` helper returning HTTP 413; verify `ZipFile.infolist()` total uncompressed size (`<= 50 MB`) and use `defusedxml`; verify `.pptx` extracted images with Pillow; cap gallery uploads to `<= 20 MB` and optionally thumbnail to `<= 2048px`.

### M-03 — Silent `.wav` Overwrite in `music/` via Colliding Composition Title
- **Category:** 1 · File Handling
- **Locations:** `backend/core/music_studio.py:710-714`, `:817-846`
- **Mechanism:** `save_wav_to_music_folder()` overwrites an existing `music/<title>.wav` silently if titles collide (and returns unencoded `f"/music/{filename}"` instead of `quote(filename)`).
- **Minimal Fix:** Append an incremental suffix (`_2`, `_3`) if `dest.exists()` unless overwrite is explicitly confirmed, and URL-encode `filename` with `urllib.parse.quote`.

### M-04 — Missing Security Headers (CSP, `nosniff`, `X-Frame-Options`) & WebView2 Navigation Guard
- **Category:** 1 · Localhost & Desktop Hardening
- **Locations:** `backend/api/server.py:117-159`; `app_desktop.py:362-372`, `:414-418`
- **Mechanism:** No `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, or `X-Frame-Options: DENY` headers are sent; clicking an external link in Word can navigate Desktop WebView2 away from localhost.
- **Minimal Fix:** Add response-header middleware setting `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, and a strict localhost-only CSP; restrict WebView2 navigation in `app_desktop.py` to `base_url`.

### M-05 — Unvalidated CSS `background.gradient` in Slides Allows External `url(...)` Network Requests
- **Category:** 1 · Offline Isolation
- **Locations:** `backend/core/decks.py:696-700`; `frontend/src/components/SlideCanvas.svelte:98-103`
- **Mechanism:** Raw `background.gradient` strings are interpolated directly into inline `style="background: ...;"`, allowing `url(https://...)` to trigger outbound network requests.
- **Minimal Fix:** Validate `gradient` in `decks.py` against `^(linear|radial)-gradient\([^;{}]*\)$` rejecting `url(` and `expression(`, and validate hex colors against `^#[0-9a-fA-F]{6}$`.

### M-06 — `voice.py` Cleanup & `C:` Temp-Directory Violations
- **Category:** 2 · Memory & Disk Hygiene
- **Locations:** `backend/core/voice.py:150-164`
- **Mechanism:** `tempfile.TemporaryDirectory(prefix="juno_voice_")` writes audio clips to `C:` `%TEMP%` (contrary to `rules.md`) without `ignore_cleanup_errors=True` (Windows `WinError 32` risk if PyAV holds a handle), and `segments` generator retains `model` during `gc.collect()` on exception.
- **Minimal Fix:** Pass `io.BytesIO(audio_bytes)` directly to `model.transcribe(...)` (or store temp dir under `G:\june\juno_v2\data\_tmp` with `ignore_cleanup_errors=True`) and `del segments` before `del model; gc.collect()`.

### M-07 — `ambientEngine` Runs 60 fps Behind Opaque 3D Gallery & `createJellyPhysics` Can Spin Forever
- **Category:** 2 · GPU / Memory Leaks
- **Locations:** `frontend/src/App.svelte:155-161`; `frontend/src/lib/ambientEngine.ts:154-171`, `:234-328`
- **Mechanism:** `ambientCtrl` keeps animating (including 26 `createRadialGradient()` allocations/frame in `lanterns` mode) behind the opaque full-viewport 3D Gallery. In `createJellyPhysics`, releasing a pointer outside the window or detaching an animated node keeps `live = true` in a permanent 60 fps RAF loop retaining detached DOM nodes (and never checks `document.hidden`).
- **Minimal Fix:** Add `setPaused(boolean)` to `ambientEngine` when `page === 'gallery'`; prune `!el.isConnected` entries, pause on `document.hidden`, and reset on `window.blur` in `createJellyPhysics`.

### M-08 — `GalleryView.svelte` Always-Mounted `backdrop-filter` Layers Over WebGL, Unrevoked Error Blob URL & Async Unmount Race
- **Category:** 2 · WebView2 60fps & Memory Hygiene
- **Locations:** `frontend/src/components/GalleryView.svelte:207-246`, `:392-411`, `:563`, `:747`, `:1249-1264`, `:1469-1496`
- **Mechanism:** `.drop-overlay` (`backdrop-filter: blur(10px)`) and `.settings-panel` (`blur(16px)`) stay permanently mounted over the 60 fps WebGL canvas; `img.onerror` does not revoke `uploadPreviewUrl`; `onMount` lacks a `destroyed` guard before calling `onZenChange()`.
- **Minimal Fix:** Conditionally render `.drop-overlay` only while dragging (and remove `backdrop-filter` when panels are closed); revoke `uploadPreviewUrl` in `img.onerror`; guard `onMount` with a `destroyed` flag.

### M-09 — `OrchestraEngine` Loop Drift (~90–115 ms/cycle) & Missing Per-Voice `.disconnect()`
- **Category:** 2 · Web Audio Accuracy & Node Cleanup
- **Locations:** `frontend/src/lib/audio/OrchestraEngine.ts:310-320`, `:338-558`
- **Mechanism:** Loop wrap waits until `ctx.currentTime >= endTime + 0.05` and restarts at `ctx.currentTime + 0.04` (drifting 90–115 ms per loop), and voice nodes never `.disconnect()` in `onended`.
- **Minimal Fix:** Advance `this.startAudioTime = endTime` when `horizonTime >= endTime` while looping, and disconnect per-voice nodes in `osc.onended`.

### M-10 — Non-Atomic `ReminderTicker`, Unsynchronized `_slang_cache`, Account Rename Orphans & `reconcile_account()` TOCTOU
- **Category:** 3 · Concurrency & Ledger Consistency
- **Locations:** `backend/core/reminders_ticker.py:58-84`; `backend/core/dictionary.py:385`, `:660-688`, `:914`, `:1010`; `backend/core/ledger.py:463-496`, `:1019-1094`; `backend/core/ledger_reports.py:219-225`, `:370-375`
- **Mechanism:**
  1. `ReminderTicker` can fire deleted/completed reminders or double-fire across concurrent ticks.
  2. `OfflineDictionary._slang_cache` is mutated without a `threading.Lock` across threadpool workers.
  3. Renaming an account in `update_account()` does not cascade to `ledger_entries`/`ledger_splits`/`ledger_reconciliations`; setting `opening_balance_cents` on an `equity` account breaks `balance_sheet().balanced`.
  4. `reconcile_account()` spans 3 separate transactions (TOCTOU against concurrent entries).
- **Minimal Fix:** Claim reminders atomically with `UPDATE reminders SET notified = 1 WHERE id = ? AND done = 0 AND notified = 0`; protect `_slang_cache` with a `threading.Lock`; cascade account renames and wrap `reconcile_account()` in one `BEGIN IMMEDIATE` transaction.

### M-11 — `<think>` Stripping Edge Cases & Over-Broad Friend-Mode Intent Regexes
- **Category:** 3 · Ollama & Persona Purity
- **Locations:** `backend/core/ollama.py:34-75`, `:78-135`, `:152-158`, `:685`, `:755-781`
- **Mechanism:** `ThinkStreamFilter` uses boolean `_in_think` (nested `<think>` leaks tail, orphan `</think>` isn't stripped, `.lower()` can shift indices on length-changing Unicode); final tool round (`max_tool_rounds`) drops results without a summary turn; Friend-mode regex matches casual words (`spent`, `balance`, `theme`, `grain`), injecting tools and disabling streaming in normal chat; `list_models()` inherits 120 s timeout.
- **Minimal Fix:** Use integer `_think_depth` + `re.IGNORECASE` directly on `_buffer`; strip orphan `</think>`; run one tool-less summary request if the final tool round has no text; tighten Friend-mode intent patterns; use `timeout=5.0` for `list_models()`.

### M-12 — Grammar Secondary False Positives (Curly Apostrophes, `a CIA`/`is red`/`i.e.`, Table Cell Concatenation)
- **Category:** 4 · Grammar Engine
- **Locations:** `backend/core/grammar.py:873`, `:878-887`, `:986`, `:1056-1120`, `:1538`, `:1550`, `:1589`, `:1656-1672`; `frontend/src/lib/grammarHighlight.ts:16`
- **Mechanism:** Curly `’` splits `"don’t"` into unknown `"don"`; `"a CIA"`/`"a NATO"` flagged as `"an"`; `"An unidentified"` flagged as `"A"`; `"is red"` flagged as passive voice; `"e.g."`/`"i.e."` trigger lowercase-`i` & sentence-cap; personal dictionary misses inflections; `grammarHighlight.ts` omits `TD`/`TH`/`FIGCAPTION`/`PRE` from `BLOCK_TAGS` (merging adjacent table cells into `"AlphaBeta"`).
- **Minimal Fix:** Normalize `’` → `'` in `_WORD_TOKEN_RE`; fix `_AN_EXCEPTIONS`/`_A_EXCEPTIONS_PREFIXES`, passive-voice exclusions, and abbreviation guards; check `personal_words` in inflection loops; add `TD`/`TH`/`FIGCAPTION`/`PRE` to `BLOCK_TAGS`.

### M-13 — Juno Word Broken `Find Next`, Study Cram Summary & Pomodoro Drift
- **Category:** 4 · Word & Study UX
- **Locations:** `frontend/src/components/DocumentStudioView.svelte:1134-1156`; `frontend/src/components/StudyView.svelte:152-166`, `:256-267`, `:592-619`
- **Mechanism:** `findNextMatch()` always searches from index `0` (never advances); Study Cram never compares `quizInput` and immediately wipes score on the last card; Pomodoro decrements `pomoLeft -= 1` per `setInterval` tick (drifting when backgrounded).
- **Minimal Fix:** Track `findCursor` in Word; display a Cram summary & input diff in Study; compute Pomodoro remaining time from wall-clock `Date.now()`.

### M-14 — Desktop vs. Web Parity Gaps (Maximize Desync, Presenter Fullscreen, Duplicate Notifications, Hardcoded `:8000` Badge)
- **Category:** 4 · Dual-Target Parity
- **Locations:** `app_desktop.py:175`, `:223-231`; `frontend/src/App.svelte:344-357`, `:404-406`; `frontend/src/components/SlidesStudioView.svelte:1501-1561`; `frontend/src/lib/bridge.ts:943-1020`
- **Mechanism:** `DesktopWindowBridge._maximized` desyncs after Windows Aero Snap; Slides Presenter never calls `requestFullscreen()` / `window.toggle_fullscreen()`; Desktop mode triggers both native tray notification and in-app toast while background Web tabs miss reminders; statusbar hardcodes `'Web · localhost:8000'` regardless of `--port`.
- **Minimal Fix:** Sync `_maximized` via `window.events.maximized`/`restored`; expose `toggle_fullscreen()` + `requestFullscreen()`; suppress duplicate in-app reminder toast when `trayActive`; display `window.location.host` in `App.svelte:405`.

### M-15 — Gantt Bars Hardcode `#ffffff` Text Over Light Swatches in `mirage` & `golden`
- **Category:** 5 · Theme Contrast
- **Locations:** `frontend/src/app.css:630-631`; `frontend/src/lib/themes.ts:103`, `:208`; `frontend/src/components/WorkspaceView.svelte:120`, `:334`, `:531`
- **Mechanism:** `.tl-task` uses `color: #ffffff` with a 34% white gloss gradient over `#bcbcb6` (`mirage`, ~1.5:1 contrast) and `#cf8a0c` (`golden`).
- **Minimal Fix:** Compute `--bar-ink` by luminance per bar in `WorkspaceView.svelte:taskBarStyle()` and use `color: var(--bar-ink, #ffffff);`.

### M-16 — Hardcoded `rgba(255, 255, 255, ...)` Subtle Borders/Hover States Wash Out in `sill` Light Mode
- **Category:** 5 · Theme Contrast
- **Locations:** `frontend/src/components/ProofreadSidebar.svelte:359,385,398`; `DocumentStudioView.svelte:3096,3234-3235,3630,3671`; `SlidesStudioView.svelte:2955,3082,3248-3249,3375`
- **Mechanism:** Low-alpha white borders and table-picker cells vanish against `sill`'s `#b6cbe0` light panels.
- **Minimal Fix:** Replace with `rgba(var(--accent-rgb), 0.16..0.24)` borders/hovers and `rgba(var(--bg-rgb), 0.25)` subtle fills.

---

## LOW Findings

### L-01 — Uncapped FTS5 Token Count & Uncaught `OperationalError` + Dictionary `LIKE` Wildcards
- **Locations:** `backend/core/db.py:347-353`, `:644-660`, `:942-958`, `:1083-1099`; `backend/core/ledger.py:911-956`; `backend/core/dictionary.py:326-330`, `:733-737`
- **Issue & Fix:** Cap FTS5 tokens to `tokens[:16]` in `db.py`, catch `sqlite3.OperationalError` gracefully, strip standalone `"-"` in `dictionary.py`, and escape `%`/`_` in `LIKE` queries.

### L-02 — ReDoS Risk in User-Supplied Ledger Automation Regex Rules
- **Locations:** `backend/core/ledger_automation.py:228-232`, `:284-288`
- **Issue & Fix:** User regex rules run unbounded `re.search` on every bank-statement row. Cap regex length and reject nested quantifiers (or use bounded matching).

### L-03 — `DesktopWindowBridge.attach()` Exposed on `window.pywebview.api` & Unconditional `:5173` Dev CORS
- **Locations:** `app_desktop.py:181-182`; `backend/api/server.py:121-127`
- **Issue & Fix:** Rename `attach` → `_attach` so `pywebview` hides it from JS; gate `:5173` CORS origins behind an explicit `JUNO_DEV_CORS=1` environment variable.

### L-04 — Unbounded `juno_desktop.log` & Unclosed Tray Icon File Handle
- **Locations:** `app_desktop.py:38-50`, `:123`
- **Issue & Fix:** Rotate/truncate `data/juno_desktop.log` when oversized and open `ICON_PATH` inside `with Image.open(img_path) as img:`.

### L-05 — `particleEngine` Per-Frame GC Churn & `getBoundingClientRect()` Polling; `GalleryEngine` Missing `webglcontextlost`
- **Locations:** `frontend/src/lib/particleEngine.ts:542-574`; `frontend/src/lib/gallery/GalleryEngine.ts:689-702`, `:1395-1425`
- **Issue & Fix:** Reuse pooled draw-list entries and cache `#junoTitleAnchor` rect on resize in `particleEngine`; attach `webglcontextlost` listener and cancel pending `Image` loads in `GalleryEngine.dispose()`.

### L-06 — Sequential `repeat` Limit (>8 Blocks) & Untracked Key-Flash Timers in Juno Piano
- **Locations:** `backend/core/music_studio.py:292`; `frontend/src/components/PianoStudioView.svelte:180-187`, `:356-369`
- **Issue & Fix:** Allow >8 sequential non-nested `repeat` blocks within the char budget (C-06), clear `flashMidiKey` timeouts on `onDestroy`, and guard `onMount` async resolution with `destroyed`.

### L-07 — Multi-Transaction Non-Snapshot Reads When Publishing Ledger Reports to Word/Slides
- **Locations:** `backend/core/ledger_advanced.py:334-337`, `:399-405`
- **Issue & Fix:** Reuse a single read-only SQLite snapshot connection across report calls during publishing so concurrent writes cannot skew numbers between sections.

### L-08 — Duplicate User Chat Rows on Error Retry
- **Locations:** `backend/api/routes.py:640-646`; `frontend/src/components/ChatView.svelte:132-143`
- **Issue & Fix:** Delete the pre-saved user message on immediate stream error (or persist user + assistant rows together once streaming starts).

### L-09 — `SlidesStudioView` `"Match Juno Theme"` Swatch Dot Displays Static `paul` Colors
- **Locations:** `frontend/src/components/SlidesStudioView.svelte:49-56`, `:1955-1968`
- **Issue & Fix:** Render the swatch dot for `tk === 'match_juno'` from `JUNO_THEMES[themeKey]`.

### L-10 — Minor `prefers-reduced-motion` Gaps in Newer Studio Animations
- **Locations:** `frontend/src/components/HoverDiffCard.svelte:163`, `SlideCanvas.svelte:888-896`, `SlidesStudioView.svelte:3536-3544`, `PoemBox.svelte:44`, `GalleryEngine.ts`
- **Issue & Fix:** Add `@media (prefers-reduced-motion: reduce) { animation: none !important; }` to newer studio transitions, use `behavior: 'auto'` in `PoemBox.svelte:44` when reduced motion is active, and dampen continuous fabric wave motion in `GalleryEngine.ts`.

---

## 2026-12-18 Independent Re-Audit Addendum

The existing findings above were present before this pass and have been retained. The items below are additional or independently verified evidence from the read-only review on 2026-12-18. Previously recorded automated-test results were not rerun as part of this pass; Windows WebView2 process-orphan behavior was not runtime-tested.

### HIGH

#### H-20 — Web launcher accepts non-loopback bind addresses, exposing unauthenticated API and local files

- **Category:** 1 · Localhost & Offline Isolation
- **Locations:** `app_web.py:31,36`; static mounts in `backend/api/server.py:137-140`
- **Mechanism & Reproduction:** The launcher defaults to `127.0.0.1`, but it accepts any `--host` value and passes it directly to Uvicorn. With `python app_web.py --host 0.0.0.0 --port 8000`, another reachable machine can access the unauthenticated API and static `/receipts`, `/media`, `/gallery`, and `/music` mounts. CORS does not protect non-browser clients or prevent the listener from being reachable.
- **Minimal Fix:** Reject every host except `127.0.0.1` in the local launcher. If remote hosting is intentionally supported later, require authentication/authorization and do not expose private static directories anonymously.

### MEDIUM

#### M-17 — Ledger automation regex ReDoS should be prioritized Medium, not Low

- **Category:** 1 & 4 · Security / Algorithmic DoS
- **Locations:** `backend/core/ledger_automation.py:209-231,265-286,304-357`; routes in `backend/api/ledger_api.py:386-411`
- **Mechanism & Reproduction:** The existing L-02 finding is severity-understated: a syntactically valid nested-quantifier pattern such as `^(a+)+$` is executed with unbounded `re.search` on every imported description/payee. A near-matching long field can monopolize a worker. No pathological regex was run during this pass.
- **Minimal Fix:** Use bounded-time matching or a restricted linear-time regex syntax; cap both pattern and input-field lengths.

### Independently Verified Evidence

| # | Severity | File | Lines | Vulnerability | Confidence |
|---|----------|------|-------|---------------|------------|
| 1 | 🔴 CRITICAL | `frontend/src/components/DocumentStudioView.svelte` | 526 | Persisted `content_html` is assigned to `innerHTML` without sanitization; an `img onerror` payload can execute when a document is opened (supports C-01). | 9/10 |
| 2 | 🟠 HIGH | `backend/core/music_studio.py` | 288-298, 443, 457 | Nested repeat expansion lacks a total expansion budget; `@bar` accepts huge values (supports C-06/H-09). | 9/10 |
| 3 | 🟡 MEDIUM | `backend/api/gallery.py` | 59-65 | Gallery route reads the entire upload with no route/service byte cap (supports M-02). | 9/10 |
| 4 | 🟠 HIGH | `backend/core/ledger_excel.py` | 34-40, 112-118 | Untrusted ledger text is written to CSV/XLSX without formula neutralization (supports H-03). | 9/10 |
| 5 | 🟡 MEDIUM | `backend/core/ledger.py` | 584-625, 773-849 | Ledger mutation/reversal commits before its separate Undo record transaction (supports H-11). | 9/10 |
| 6 | ⚪ LOW | `backend/core/translator/engine.py` | 96, 239-260 | Non-Japanese tokenization changes emoji/unsupported symbols rather than preserving them. | 8/10 |

#### Probe notes

- An isolated parser probe of `@bar 999999` returned `total_beats=3999992.0625` and `duration_seconds=2499995.04` (about 28.9 days). The nested-repeat exhaustion payload was not executed.
- An isolated en-to-en translation probe of `I ❤️ you`, using a temporary SQLite database, returned `I?? you`.
- The existing repeat count clamp (`repeat 999999` → at most 32 for that individual block) does not bound the combined expansion of nested blocks.
- FTS5 query construction in `backend/core/db.py:347-356` and `backend/core/dictionary.py:326-330` sanitizes operator syntax and binds the resulting query as a parameter; no FTS injection was confirmed in this pass.
- First-party frontend runtime calls inspected were local/relative, with Ollama at localhost. Whisper model loading can still make a model-host request when the cache is absent, as already documented in H-02.


---

## Remediation Summary (Waves 1–3 Complete — 2026-12-19)

All **13 Critical (`C-01`–`C-13`)** and all **20 High (`H-01`–`H-20`, covering the original 19 High findings plus Independent Re-Audit Addendum `H-20`)** findings have been resolved across three remediation waves, each verified with dedicated regression tests while preserving 100% offline operation, the Landing Page (with 8-line Poem), About Me, Background Music player, 10 original themes, and Chat interface intact.

### Resolution Matrix

| Wave | Resolved IDs | Key Changes | Regression Suite |
|---|---|---|---|
| **Wave 1 — Security, Desktop Lifecycle & Streaming** | `C-01`, `C-02`, `C-03`, `C-13`, `H-01`, `H-02`, `H-04`, `H-05`, `H-12`, `H-13`, `H-20` | Strict allowlist HTML sanitizer for Word load/paste/gallery/export; `ALLOW_DOWNLOADS=True` in Desktop WebView2; non-blocking native `_on_closing()` honoring `close_to_tray`, clean `pythonw.exe` teardown & `OrchestraEngine` silence hook; `isContentEditable`/Study shortcut guards; `try/catch/finally` + `AbortController` + `aclosing()` streaming; `TrustedHostMiddleware`, cross-site `Origin`/`Sec-Fetch-Site` check, `app_web.py` loopback-by-default (`--allow-lan` opt-in), and `voice.py` `offline_only=True`. | `tests/test_wave1_security.py` |
| **Wave 2 — Data Integrity, Grammar/Translator & Audio/GPU Hygiene** | `C-04`, `C-05`, `C-06`, `C-07`, `C-08`, `C-09`, `C-10`, `C-11`, `C-12`, `H-03`, `H-06`, `H-07`, `H-08`, `H-09`, `H-10`, `H-11`, `H-14`, `H-15` | `dictionary.py` explicit connection closing; symmetric negative FX rounding; uniform `ledger_closed_periods` enforcement & `YYYY-MM-DD` validation; true calendar month-end (`calendar.monthrange`) Balance Sheets; `.xlsx`/`.csv` formula injection neutralization; `BEGIN IMMEDIATE` transactions, atomic FK-safe Undo & double-post guards; UTF-16 grammar offsets, ReDoS removal & false-positive fixes; atomic `word[?]` translator tokens, emoji/CJK/negation/morphology fixes; Piano repeat/WAV budgets & finite `@bar`/`tempo` validation; active-voice tracking, post-unmount audio guard, `MediaStream` cleanup, WebGL `forceContextLoss()`, and `TwinkleCanvas` RAF pause. | `tests/test_wave2_integrity.py` |
| **Wave 3 — Office Fidelity, Study SM-2, Print & 10-Theme Contrast** | `H-16`, `H-17`, `H-18`, `H-19` | Word 96 DPI margin/indent alignment, dynamic ruler, `.docx` `line_spacing`/inline `<span>`/3-hex+`rgba`/`<figcaption>`/import page-setup/breaks & `.md` page-breaks/footnotes; Slides `match_juno` active-theme binding, luminance-aware table header ink, `.pptx` dark-bg/chart/shape import, negative chart `zeroY` baseline, hidden-slide Presenter skip & exact-span Proofread replacement; Study `Z` timestamps, `MAX_SM2_INTERVAL_DAYS=36500`, intra-session `Again` re-queue (`is_learning_due` + `sessionLapsedIds`), local-timezone streaks, colon-safe Cloze parsing & multi-index Cloze cycling; `@media print` chrome/canvas hiding; 10-theme & `sill` light-mode contrast tokens across Word, Slides, Ledger, Study, and Piano. | `tests/test_wave3_polish.py` |

### Final Verification Gates (2026-12-19)
- **`npm.cmd run check` (`svelte-check`):** **0 errors, 0 warnings**
- **`npm.cmd run build` (`vite build`):** **Passed** (`164 modules transformed`, offline bundle emitted to `frontend/dist`)
- **`pytest -q`:** **78 passed, 0 failed** (covering core, API, gallery, documents, decks, grammar, translator, dictionary, study, piano, ledger, and Waves 1–3 regression suites)
- **`app_desktop.py --smoke-test`:** **Passed (exit code `0`)** — `SMOKE_HEALTH` WAL/FK active, `SMOKE_WEBVIEW_TITLE='Juno'`, `SMOKE_PYWEBVIEW_BRIDGE=True`, `SMOKE_TRAY_ACTIVE=True`, `SMOKE_AEROGEL_UI_RENDERED=True`, clean process exit with zero orphan processes.

### Deferred Backlog (Not Blocking Sign-Off)
- **Medium (`M-01`–`M-17`):** Receipt Pillow/`%PDF-` validation & attachment headers, chunked upload byte limits/zip-bomb caps, `.wav` collision suffixing, CSP/security headers, Slides `background.gradient` allowlist, `voice.py` `BytesIO` transcription, ambient/jelly/gallery micro-optimizations, `OrchestraEngine` loop precision, `ReminderTicker` atomic claim & `_slang_cache` lock, `ThinkStreamFilter` nesting depth, secondary grammar heuristics, Word `Find Next` cursor / Study Cram summary / wall-clock Pomodoro, Desktop Aero-snap maximize sync, Gantt `--bar-ink`, subtle light-mode hairline borders, and bounded ledger regex rules (`M-17`).
- **Low (`L-01`–`L-10`):** FTS5 token cap, `_attach` bridge rename & dev CORS gating, desktop log rotation, `particleEngine` object pooling, >8 sequential `repeat` blocks, multi-query report snapshot connection, chat retry deduplication, `match_juno` swatch dot, and minor `prefers-reduced-motion` refinements.
