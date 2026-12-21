# Juno v2 — Design & Build Phases (`G:\june\juno_v2`)

## 1. Target Architecture & External Drive Layout

Juno v2 runs 100% offline from external drive **`G:\june\juno_v2`** using **Python + FastAPI + `pywebview` + Svelte 5** and supports **both a standalone Windows PC App mode (`pythonw.exe app_desktop.py`) and a local Web mode (`python.exe app_web.py`)** from one shared codebase.

| Path on `G:\june` | Role | Mutability |
| :--- | :--- | :--- |
| `G:\june\juno` | Existing working Juno app | **Read-only backup** (reference assets only) |
| `G:\june\models` | Ollama models (`OLLAMA_MODELS`) | **Untouched** (never modify env var or files) |
| `G:\june\Datasets` | Training & lexicon datasets | **Read-only** |
| `G:\june\juno_v2` | Active Python + FastAPI + `pywebview` + Svelte 5 workspace | **Active build root** |
| `G:\june\juno_v2\.venv` | Local Python virtual environment (keeps `C:` clean) | **Active runtime env** |
| `G:\june\juno_v2\data` | SQLite databases (`juno.db` + Phase 5 `dictionary.db` with FTS5) | **Active local data** |
| `G:\june\juno_v2\gallery` | Uploaded 3D Gallery artwork image files (referenced by `data\juno.db`) | **Active user media** |
| `G:\june\juno_v2\music` | Local background music tracks & Phase 9 Piano `.wav` exports | **Active user audio** |

### External Drive & Windows Smart App Control Note
- Keep all source code, virtual environment (`G:\june\juno_v2\.venv`), SQLite database (`G:\june\juno_v2\data\juno.db`), uploaded Gallery artwork files (`G:\june\juno_v2\gallery\`), local music (`G:\june\juno_v2\music\`), and built frontend (`frontend/dist`) inside **`G:\june\juno_v2`**.
- Never rely on `.bat` files; launch directly via `.\.venv\Scripts\pythonw.exe app_desktop.py` (Desktop App) or `.\.venv\Scripts\python.exe app_web.py` (Web mode).

### Dual-Mode Workspace Structure

| Module | Stack | Purpose |
| :--- | :--- | :--- |
| `frontend/` | Svelte 5 + Vite + Three.js | Single shared UI (compiled 100% offline static assets in `frontend/dist`) |
| `frontend/src/lib/bridge.ts` | TypeScript | Unified API client talking to local FastAPI HTTP/SSE + optional `pywebview.api` window/tray controls |
| `frontend/src/lib/gallery/GalleryEngine.ts` | Three.js (Plain TS) | Standalone 3D Fabric Swiss Art Gallery engine outside Svelte reactivity (`ORBIT`/`PINCH`/`SOLID`/`FAN`/`WARP`, planar reflection marble shader, full `.dispose()` cleanup) |
| `frontend/src/lib/audio/OrchestraEngine.ts` | Web Audio API (Plain TS) | Phase 9 offline Web Audio orchestra synthesizer & `AudioContext.currentTime` (100 ms lookahead) scheduler + Twinkle & Pop canvas engine strictly outside Svelte reactivity |
| `backend/core/` | Python 3 | Shared SQLite WAL/FTS5, Ollama streaming client, Unified Intent Router, Reversible Ledger + Undo stack, Offline RBMT Translator (`translator/` — 6 languages in Phase 5), US/UK Grammar Engine (`grammar.py` — Phase 5), Full Offline Dictionary (`dictionary.py` + `data/dictionary.db` — Phase 5), file-backed Gallery store (`gallery.py`), Word Documents & Storyboard (`documents.py` — Phase 6), Slide Decks (`decks.py` — Phase 7), SM-2 Study & Flashcards (`study.py` — Phase 8), Piano & Pocket Orchestra (`music_studio.py` — Phase 9), in-process CPU `faster-whisper` (`int8`) |
| `backend/api/` | FastAPI + Uvicorn | Shared local REST + SSE API (`/api/*`, including `gallery.py`, `dictionary.py` in Phase 5, `documents.py` in Phase 6, `decks.py` in Phase 7, `study.py` in Phase 8, `music_studio.py` in Phase 9), static `/music`, `/gallery`, `/media`, `/receipts`, and static serving of `frontend/dist` |
| `app_desktop.py` | `pywebview` + `pystray` | Desktop App launcher (`pythonw.exe app_desktop.py`): starts FastAPI locally, opens native frameless WebView2 window, Windows system tray, native reminder toasts |
| `app_web.py` | FastAPI + Uvicorn | Local Web server launcher (`python.exe app_web.py`): serves `frontend/dist`, `/api/*`, and SSE on `http://127.0.0.1:8000` |

## 2. Phased Build Plan

### Phase 0 — Environment, Local Venv & Smoke Test
- **Goal**: Confirm Python, `G:\june\juno_v2\.venv`, FastAPI, `pywebview`, and Svelte 5 build cleanly on `G:\june\juno_v2` and verify native WebView2 window launch under Windows 11.
- **Deliverables**:
  - Local venv at `G:\june\juno_v2\.venv` with minimal Phase 0 packages (`fastapi`, `uvicorn`, `pywebview`).
  - Minimal `backend/core/`, `backend/api/`, `app_web.py`, and `app_desktop.py` exposing `GET /api/health` and serving `frontend/dist`.
  - Minimal Svelte 5 + Vite app in `frontend/` built into `frontend/dist`.
- **Exit Gate**: `/api/health` returns valid JSON and `app_desktop.py` opens a native `pywebview` window rendering the built Svelte 5 app cleanly.

### Phase 1 — Shared Python Core (`backend/core/`)
- **Goal**: Implement all offline data, translation, ledger, and AI orchestration logic once with unit tests (`pytest`).
- **Deliverables**:
  - **SQLite (`db.py`)**: Standard-library `sqlite3` with `WAL`, `synchronous=NORMAL`, `mmap_size=67108864`, and `FTS5` tables for `chats`, `tasks`, `reminders`, `workflow_nodes`, `workflow_edges`, `ledger_entries`, `memory_notes`, `settings`, `undo_log`, and `lexicon`.
  - **Ollama & Unified Intent Router (`ollama.py`)**: Async streaming client to `http://localhost:11434/api/chat` (`think: false`, no `/no_think`, `<think>` stripper), plus lightweight category routing (`pure_chat`, `settings`, `workspace`, `ledger`) that sends zero tools/system prompt for pure Chat and only 3–5 relevant tools for action prompts.
  - **Reversible Ledger & Undo (`ledger.py`)**: Double-entry/simple income & expense tracking with reversal entries and 1-click Undo snapshots for AI mutations.
  - **6-Stage Offline RBMT Translator (`translator.py`)**: Pure-Python non-AI translator for **English ↔ Tagalog ↔ Hiligaynon** (Normalization → Phrase Trie → Austronesian Affix Analyzer → SQLite FTS5 Lexicon → VSO↔SVO Transfer → Target Realizer + `[?]` unknown-word tagging + Morpheme Breakdown).
- **Exit Gate**: `.\.venv\Scripts\python.exe -m pytest` passes for CRUD, ledger reversal, undo, and EN/TL/HIL translation test cases.

### Phase 2 — FastAPI Server, Dual Launchers & `bridge.ts`
- **Goal**: Expose identical functionality over both Desktop App mode (`app_desktop.py`) and Web mode (`app_web.py`).
- **Deliverables**:
  - `backend/api/`: Full FastAPI router (`/{id}` syntax), SSE streaming endpoint for chat, editable local memory (`GET/POST/PATCH/DELETE /api/memory`), `GET /api/music` folder scanner (`.mp3/.ogg/.oga/.opus/.wav/.m4a/.aac/.flac/.webm`) + static `/music` route serving `G:\june\juno_v2\music\`, and static serving of `frontend/dist`.
  - **3D Gallery Backend (`backend/core/gallery.py` + `backend/api/gallery.py`)**:
    - Persist uploaded artwork files in `G:\june\juno_v2\gallery\` (never as SQLite blobs) and store metadata (`id`, `title`, `year`, `room`, `filename`, `width`, `height`, `created_at`) plus persisted Gallery sub-settings in `G:\june\juno_v2\data\juno.db`.
    - Expose `GET /api/gallery` (items + settings), `POST /api/gallery` (multipart image upload + metadata), `PATCH /api/gallery/{id}` (edit `title`/`year`/`room`), `DELETE /api/gallery/{id}` (remove DB row + disk file), `PATCH /api/gallery/settings` (save sub-settings), and static `/gallery/{filename}` serving in both Desktop (`app_desktop.py`) and Web (`app_web.py`) modes.
  - `app_desktop.py` & `app_web.py`: Clean dual entry points sharing the exact same FastAPI app instance, plus a `pywebview` JS API bridge for frameless window minimize/maximize/close/drag.
  - `frontend/src/lib/bridge.ts`: Unified typed API client connecting to FastAPI HTTP/SSE (including Gallery upload/edit/delete/settings helpers) and detecting Desktop (`window.pywebview`) vs. Web mode.
- **Exit Gate**: Same API, Gallery upload/static serving, and streaming smoke test succeeds in both `app_desktop.py` and `app_web.py`.

### Phase 3 — Shared Svelte 5 Aerogel UI & UX
- **Goal**: Port the finalized Aerogel Space Prism design (`juno_pc_app_concept.html` / `juno_web_reference.html`) and the **3D Fabric Swiss Art Gallery** (`kunsthalle_3d_fabric_swiss_art_gallery.html`) into modular Svelte 5 components while preserving the approved Landing Page (including the 8-line **Landing Page Poem** box with line-by-line highlight, smooth auto-center, and loop toggle in Settings), **Background Music Player** (titlebar `♪` toggle + Rescan, Shuffle, Play/Pause, Next, and Volume in Settings), About Me page, all 10 original themes, and the clean Chat interface from `G:\june\juno`.
- **Deliverables**:
  - **App Shell**: Frameless PC titlebar (draggable in Desktop mode, PC/Web indicator, Windows `— □ ×` controls), slim left icon rail (`Home`, `Chat`, `Work`, `Translate`, `Gallery`, `3D`, `About`), bottom status bar (`Ollama · qwen3:4b`, `SQLite WAL`, `Voice`, `Tray`).
  - **Visual Engine (Plain JS outside Svelte reactivity)**: Persistent 3D Clam & Pearl particle field (`JUNO_logo.svg` geometry, enlarged left-half on Home, dynamic page poses, light shapeless Gaussian bokeh behind `JUNO`), all 10 themes, dual-layer flickering film grain, theme-matched ambient animations (waves, aurora, stars, rain, lanterns, petals), and optional jelly spring physics.
  - **3D Gallery Engine & View (`frontend/src/lib/gallery/GalleryEngine.ts` + `GalleryView.svelte`)**:
    - Bundle `three` and `@types/three` locally in `frontend/package.json` (100% offline — zero `cdnjs` or Google Fonts links; local/system fonts; modern `THREE.SRGBColorSpace` / `renderer.outputColorSpace`).
    - Run the Three.js scene, cloth vertex physics, planar ray-traced reflection marble shader, 20 procedural Swiss starter artworks, and all 5 spatial modes (`ORBIT`, `PINCH`, `SOLID`, `FAN`, `WARP`) in plain TypeScript strictly outside Svelte `$state` reactivity.
    - Preserve the reference Swiss HUD: room filter tabs (`ALL`, `01`–`04`), 5 mode switchers, 3D-tracked floating Swiss bullet label, far-right micro-tick index, aspect-ratio-preserving drag-and-drop Hang modal (supporting `2560×1440`, `1223×2700`, or any ratio), plus edit/delete controls for hung artworks.
    - **RTX 4050 VRAM Guardrails**: Cap uploaded texture dimensions at `2048px`, cap `dpr` at `1.5`, pause `requestAnimationFrame` when hidden, and run full `.dispose()` cleanup (geometries, materials, textures, `reflectRT`, WebGL renderer) when leaving the Gallery view so 0% GPU/VRAM is held while Ollama runs.
    - **Dedicated Gallery Sub-Settings Drawer** (triggered from the Gallery HUD, separate from Juno's global Settings drawer, persisted to `data/juno.db`):
      - *Atmosphere & Display*: `Swiss White` vs. `Match Juno Theme` (auto-adapts background/fog/accents and switches to `NERO` dark marble on dark themes or `CARRARA` on Window Sill), Zen/Fullscreen toggle (hides Juno's side rail while browsing), and `Show Sample Collection` toggle (show/hide the 20 procedural Swiss starter artworks).
      - *Ray-Traced Reflection & Floor*: Planar Ray-Trace (`ON`/`OFF`), Reflection Intensity (`0–100%`), Surface Gloss Blur (`0–100%`), Floor Surface (`ON`/`OFF`), and Marble Finish (`CARRARA`, `TRAVERTINE`, `NERO`).
      - *Physics & Optics*: Fabric Motion (`0–150%`), Optical FOV (`36°–60°`), and Default Spatial Mode (`ORBIT`, `PINCH`, `SOLID`, `FAN`, `WARP`).
      - *Rooms & Reset*: Customizable display names for Rooms `01`–`04` plus `Reset Gallery Defaults`.
  - **Other Views**:
    - **Home**: Symmetrical top-left `JUNO` ↔ bottom-right description, CTAs, frosted preview card, and 8-line Landing Page Poem box.
    - **Chat**: Friend / Editor / Translate mode pill, 1-click Daily Brief, push-to-talk Voice Mic (edit-before-send), Undo AI Action toast.
    - **Workspace**: Multi-workspace switcher, Tasks, Reminders (quick-time chips), Calendar, full-width spacious zoomable Gantt chart (glossy theme bars, Reminders lane, bottom inspector), bobbing Workflow nodes, Accounting (templates + reversible ledger), and floating Ask Juno helper.
    - **Translator**: Dedicated 0-AI 6-stage translator with live morpheme breakdown, inline `+ Add word` lexicon editor, and explicit "Ask Juno AI to polish" handoff.
    - **3D Morph** & **About** (Japanese Y2K editorial left-edge fade-blur cards).
- **Exit Gate**: `npm.cmd run build` succeeds with zero warnings/errors; all 7 views (including 3D Gallery with full WebGL `.dispose()` cleanup) and all 10 themes render smoothly at 60fps in both Desktop App and Web modes.

### Phase 4 — PC Native Polish & Local CPU Voice (`faster-whisper`)
- **Goal**: Complete desktop integration while protecting the 6 GB VRAM budget.
- **Deliverables**:
  - Windows System Tray via `pystray` (minimize/close to tray, Show/Quit menu) with authentic `JUNO_logo.svg`-derived icon.
  - Background asyncio reminder ticker firing native Windows toast notifications even when minimized.
  - On-demand in-process **`faster-whisper`** (`small`, CPU `int8`, 0 GB VRAM) triggered only on mic press, returning text into the input box for edit-before-send.
- **Exit Gate**: Both `pythonw.exe app_desktop.py` and `python.exe app_web.py` work 100% offline from `G:\june\juno_v2`.

---

> **Implementation Gate:** Keep newly added items in **Phases 5–9** as planned phases—do **not** implement them until explicitly approved by the user. (Base Phases 0–4, base Grammar/Translator/Word/Slides, Office Overhaul Phases A–D3, and Ledger Advancement I–III are already implemented; newly appended features in Phases 5–9 remain planned.)

### Phase 5 — Pure-Algorithm Grammar (`en-US`/`en-GB`), 6-Language Translator & Offline Dictionary
- **Goal**: Provide a 100% deterministic, zero-AI US/UK Grammarly-style engine (with register awareness), a 6-language offline RBMT translator, and a full FTS5 offline dictionary with generational slang coverage—with zero LLM or JVM/Java dependency.
- **Deliverables**:
  - **US/UK Grammar Engine (`backend/core/grammar.py`)**:
    - 100% deterministic, non-AI checking supporting **American English (`en-US`)** and **British English (`en-GB`)** with zero LLM or JVM/Java dependency.
    - Categorized findings with distinct severity/highlight bands: **Spelling (Red)**, **Grammar & Punctuation (Blue)**, **Style / Passive / Wordiness / Readability (Purple)**, and **US↔UK Dialect (Teal)**.
    - **`Formal` vs. `Casual/Creative` register toggle** so recognized slang and creative idioms are not flagged as spelling errors in casual/creative writing.
    - Persisted personal dictionary in `G:\june\juno_v2\data\juno.db`, readability metrics, and **1-click US↔UK dialect conversion**.
  - **6-Language Offline RBMT Translator (`backend/core/translator/`)**:
    - Pure-algorithm translator for **6 languages**: **English (`en`)**, **Hiligaynon (`hil`)**, **Tagalog (`tl`)**, **French (`fr`)**, **Spanish (`es`)**, and **Japanese (`ja`)**.
    - **English-pivot + family-direct** architecture:
      - Direct Austronesian transfer (`tl ↔ hil`).
      - Direct Romance transfer (`fr ↔ es`) with gender agreement, adjective placement, and conjugation rules.
      - Pure-algorithm Japanese tokenization + SOV↔SVO reordering + particle mapping + Romaji output.
    - Preserve `[?]` unknown-word markers and the SQLite FTS5 user dictionary across all 6 languages.
  - **Full Offline Dictionary (`backend/core/dictionary.py`, `data/dictionary.db` with FTS5)**:
    - Dedicated SQLite FTS5 lexicon stored at `G:\june\juno_v2\data\dictionary.db` (WAL mode, zero browser RAM bloat).
    - Covers **English (`en-US`/`en-GB`)**, **Hiligaynon (`hil`)**, **Tagalog (`tl`)**, and **Spanish (`es`)** with definitions, part of speech, synonyms/antonyms, usage examples, and cross-language lookups.
    - Tagged **Generational Slang & Era Lexicon** spanning **Boomer (1960s–70s)**, **Gen X (1980s–90s)**, **Millennial (2000s–10s)**, and **Gen Z (2020s+)** slang and idioms (with era badges, plain-English meanings, and register tags; shared with the grammar engine's `Casual/Creative` register).
    - Ships with a rich bundled offline core lexicon AND supports importing larger open-source offline dictionary packs (CSV/JSONL) into `data/dictionary.db` later.
  - **FastAPI & Frontend Wiring**: Expose grammar-check (`register` + `dialect`), dialect-convert, personal dictionary, 6-language translation, and offline dictionary search/lookup/pack-import endpoints via `backend/api/` and `frontend/src/lib/bridge.ts`.
- **Exit Gate**: `.\.venv\Scripts\python.exe -m pytest` passes deterministic US/UK grammar (including `Formal` vs. `Casual/Creative` slang handling), dialect conversion, readability, 6-language RBMT translation, and `dictionary.db` FTS5 lookup/slang/pack-import tests with 0 AI calls; `npm.cmd run check` and `npm.cmd run build` pass with 0 warnings.

### Phase 6 — Juno Word (Multi-Page Editor, Storyboard, Grammar, Dictionary & Translate)
- **Goal**: Complete an offline multi-page Word & creative-writing studio with `.docx` import/export, Storyboard Note Progressions, and a theme-reflective 3-tab writing sidebar while keeping AI strictly opt-in.
- **Deliverables**:
  - **Backend (`backend/core/documents.py` + `backend/api/documents.py`)**:
    - Uses `python-docx` (installed into `G:\june\juno_v2\.venv` with `--no-cache-dir`, keeping `C:` clean).
    - Persists documents, page setup/margins/indents, Storyboard scenes/beats/anticipation data, and metadata in `G:\june\juno_v2\data\juno.db` with offline `.docx` import and `.docx` export.
  - **Multi-Page & Layout (`DocumentStudioView.svelte`)**:
    - True paginated pages with selectable page sizes (**`A4`**, **`US Letter`**, **`Legal`**, **`A5`**, **`B5`**), **Portrait / Landscape** orientation, custom margins, and manual page breaks (**`Ctrl+Enter`**).
    - Interactive horizontal **indentation ruler** (first-line, hanging, left, and right indents) preserved cleanly on `.docx` export and `@media print` PDF output.
    - Theme-reflective desk chrome with an optional **"White Paper Sheet"** toggle for crisp reading/printing.
  - **Storyboard Note Progressions**:
    - Toggleable Storyboard panel under Juno Word with draggable scene/beat cards linked directly to document sections.
    - Live **Anticipation Updates Bar** tracking per-scene anticipation/tension (`1–10` curve), beat completion %, foreshadowing/payoff checklist, and word-target progress.
  - **3-Tab Writing Sidebar**:
    - **Grammar**: Inline colored squiggles, 1-click Fix / Ignore / Add to Dictionary popover, `en-US`/`en-GB` switcher, and `Formal`/`Casual` register toggle.
    - **Dictionary**: Offline `EN / HIL / TL / ES` + Boomer-to-Gen-Z slang lookup, **double-click any word in the document to define**, and 1-click **"Send to Flashcards"**.
    - **Translate**: Pure-algorithm `EN / HIL / TL / FR / ES / JA` translation powered by Phase 5.
    - Optional AI assistant strictly **button-triggered only** (zero automatic LLM calls while typing).
  - Preserve Landing Page, Poem, Music player, About Me, 10 original themes, and Chat interface unchanged.
- **Exit Gate**: `pytest` passes document CRUD, page-setup/indent `.docx` round-trip, and Storyboard persistence tests; `DocumentStudioView.svelte` builds cleanly (`npm.cmd run check` & `npm.cmd run build`) and works identically in Desktop (`app_desktop.py`) and Web (`app_web.py`) modes.

### Phase 7 — Juno Slides (`decks` Module + `.pptx` Export)
- **Goal**: Provide an offline slide deck studio with `.pptx` export, Gallery artwork reuse, Fullscreen Present Mode, and shared Grammar, Dictionary, and 6-Language Translate sidebars while keeping AI strictly opt-in.
- **Deliverables**:
  - **Backend (`backend/core/decks.py` + `backend/api/decks.py`)**:
    - Uses `python-pptx` (installed into `G:\june\juno_v2\.venv` with `--no-cache-dir`).
    - Persists decks, slide layouts, freeform elements, speaker notes, and metadata in `G:\june\juno_v2\data\juno.db` and exports offline `.pptx` files (embedding artworks referenced from `G:\june\juno_v2\gallery\` cleanly).
  - **Frontend (`SlidesStudioView.svelte`)**:
    - Slide thumbnail rail, **6 layout templates**, editable text/image/shape/table/chart canvas (pulling artworks directly from `G:\june\juno_v2\gallery\`), `Match Active Juno Theme` deck preset, speaker notes editor, and **Fullscreen Present Mode**.
    - Shared **Grammar**, **Dictionary** (`EN/HIL/TL/ES` + generational slang), and **6-Language Translate (`EN/HIL/TL/FR/ES/JA`)** sidebar tabs powered by Phase 5 engines.
    - Optional AI assistant strictly **button-triggered only** (zero automatic LLM calls).
  - Preserve Landing Page, Poem, Music player, About Me, 10 original themes, and Chat interface unchanged.
- **Exit Gate**: `pytest` passes deck CRUD + `.pptx` export tests; `SlidesStudioView.svelte` builds cleanly (`npm.cmd run check` & `npm.cmd run build`) and works identically in Desktop (`app_desktop.py`) and Web (`app_web.py`) modes, 100% offline from `G:\june\juno_v2`.

### Phase 8 — Juno Study & Flashcards (`backend/core/study.py`, `StudyView.svelte`)
- **Goal**: Add a 100% offline pure-algorithm spaced-repetition study studio deeply connected to Juno Word, Dictionary, Translator, and 3D Gallery—with zero mandatory AI.
- **Deliverables**:
  - **Backend (`backend/core/study.py` + `backend/api/study.py`)**:
    - Pure-algorithm **SM-2 spaced repetition** persisted in `G:\june\juno_v2\data\juno.db` (`study_decks`, `study_cards`, `study_reviews`).
    - Supports front/back cards, **Cloze deletions** (`{{c1::...}}`), tags, and optional gallery artwork attachments (referenced by filename from `G:\june\juno_v2\gallery\`, never SQLite blobs).
    - Tracks interval, ease factor, repetitions, due dates, daily streaks, and retention statistics.
  - **Frontend (`StudyView.svelte`)**:
    - Theme-reflective frosted study workspace (full contrast across all 9 dark themes + `sill` light mode).
    - **Spaced Review** (`Again / Hard / Good / Easy`), **Quiz / Cram mode**, built-in **Pomodoro timer** (theme-adaptive ring), and retention/streak dashboard.
    - **1-click "Send to Flashcards"** integration from **Juno Word**, **Dictionary**, and **Translator**.
    - Optional AI assistant strictly **button-triggered only** (zero automatic LLM calls).
  - Add a **Study** navigation entry without modifying the Landing Page, Poem, Music player, About Me, 10 original themes, or Chat interface.
- **Exit Gate**: `pytest` passes SM-2 scheduling math, Cloze parsing, deck/card/review CRUD, and streak/retention stats; `StudyView.svelte` builds cleanly (`npm.cmd run check` & `npm.cmd run build`) and verifies identically in Desktop and Web modes.

### Phase 9 — Juno Piano & Pocket Orchestra (`backend/core/music_studio.py`, `OrchestraEngine.ts`, `PianoStudioView.svelte`)
- **Goal**: Build a 100% offline Web Audio pocket orchestra and code-style sheet notation studio with a theme-reflective Twinkle & Pop canvas, built-in interactive manual, and offline `.wav` export directly into Juno's background music folder.
- **Deliverables**:
  - **Offline Web Audio Orchestra Engine (`frontend/src/lib/audio/OrchestraEngine.ts`)**:
    - Runs **strictly outside Svelte `$state` reactivity** and schedules notes on `AudioContext.currentTime` with **100 ms lookahead** for rock-solid, zero-drift playback.
    - Synthesized offline instruments: **Piano**, **Violin**, **Viola**, **Cello**, **Flute**, **Clarinet**, **Trumpet**, and **Basic Drums / Timpani**, plus a playable on-screen keyboard (mouse + computer keyboard shortcuts).
    - Per-track / per-group **mute, solo, volume, pan**, and **humanize** toggle; full audio node teardown on unmount so zero lingering sound plays after leaving or closing the app.
  - **Easy Code-Style Juno Sheet Notation + `▶ Run` Button**:
    - Beat-count timings (`C4` = 1 beat default, `C4:2`, `C4:4`, `C4:0.5`, `C4:0.25`, `C4:1.5`, plus `:w :h :q :e :s` aliases), sustain holds (`~`), rests (`-`), triplets (`tri(...)`), bars (`|`), `repeat N { ... }`, `tempo`, `time 4/4` (`3/4`, `6/8`), `@bar` entry markers (`@bar 3`, `@bar 3.5`), dynamics (`@soft`, `@loud`), and **instrument grouping** (`group Strings { violin, cello }`) for shared sheets or solo tracks.
  - **Twinkle & Pop Canvas & Studio Controls (`PianoStudioView.svelte`)**:
    - Plain-TS canvas (strictly outside Svelte `$state` reactivity, `dpr <= 1.5`, paused when hidden) bursting starlight twinkles and soft glass pops on every triggered note using the active Juno theme's brand/accent palette.
    - **Metronome**, BPM slider, loop toggle, SQLite save/load (`backend/core/music_studio.py` + `backend/api/music_studio.py` storing compositions in `data/juno.db`), and **offline `.wav` export** (with **1-click save to `G:\june\juno_v2\music\`** so compositions immediately appear in Juno's Background Music Player).
  - **Built-in Interactive Manual (`? Manual` panel inside Juno Piano)**:
    - Complete quick-start guide covering notes, beat timings, `@bar` syncing, dynamics, and instrument grouping.
    - Clickable sound previews for every instrument and **1-click starter song templates** that load straight into the editor.
  - Add a **Piano** navigation entry without modifying the Landing Page, Poem, Music player, About Me, 10 original themes, or Chat interface.
- **Exit Gate**: `pytest` passes sheet parser/composition CRUD and offline `.wav` export tests; `OrchestraEngine.ts` + `PianoStudioView.svelte` build cleanly (`npm.cmd run check` & `npm.cmd run build`), respect theme switches across all 10 themes, and pass live Desktop + Web playback/cleanup checks with 0 warnings.

---

## 3. Completed Enhancement Tracks (Preserved Reference)

### Ledger Advancement Track (Completed — Ledger I, II, III)
- **Ledger I — Double-Entry Core, Chart of Accounts, Splits, Budgets, Reconciliation & Receipt Vault**: SQLite Migration V3 (`ledger_accounts`, `ledger_splits` enforcing `SUM(signed_cents) == 0`, `ledger_budgets` with rollover, `ledger_reconciliations`, `ledger_entries_fts`), file-backed **Receipt Vault** in `G:\june\juno_v2\receipts\` (never SQLite blobs), and CoA/Reconciliation/Split APIs in `backend/core/ledger.py` + `backend/api/ledger_api.py`.
- **Ledger II — Financial Statements, Recurring & Forecast, Smart Bank Import, Live-Formula `.xlsx` Export & Minimalist Ledger UI**: `ledger_reports.py` (P&L, Balance Sheet, Cash Flow, Trial Balance, 6/12-month trends), `ledger_automation.py` (0-AI categorization rules, SHA-256 duplicate-safe CSV/XLSX import, recurring bills synced to Reminders/Calendar, 30/60/90-day Cash-Flow Runway + What-If Simulator), `ledger_excel.py` (multi-sheet `.xlsx` with real `=SUM`/`=SUMIFS` formulas via `XlsxWriter`), and minimalist centered `LedgerStudioView.svelte`.
- **Ledger III — Multi-Currency Offline FX, Period Closing, Cross-Suite Publishing & AI Bookkeeper Polish**: `ledger_advanced.py` (integer `rate_micros` offline FX table, `ledger_closed_periods` period locks, 1-click publish to Juno Word & Juno Slides), and 5-tool `LEDGER_TOOLS` in `backend/core/ollama.py` backed by 1-click Undo.

### Office & Proofread Theme Overhaul (Completed — Phases A, B, C, D1–D3)
- **Phase A & D1 (Native 10-Theme Proofread & Hover-to-Improve Grammar)**: Sentence-level `diff_ops`, Oxford comma `punct_insert`, Clarity & Delivery rules in `backend/core/grammar.py`, plus native Juno 10-theme `HoverDiffCard.svelte` and `ProofreadSidebar.svelte` (zero Grammarly colors, zero clipped popovers, hover grammar on bulleted slides).
- **Phase B & D2 (Juno Word Pro)**: Tabbed `Home`/`Insert`/`Layout`/`Review` Ribbon, Horizontal Ruler, Focus Mode, Word Goal, Table Grid Picker + Contextual Table Tools, Floating Image Toolbar, Format Painter, Case Toggle, Checklists, 18-Symbol Picker, Inline Comments, Footnotes, Find & Replace, Version History, `.docx`/`.md`/`.html` export & import, and `@media print` PDF output.
- **Phase C & D3 (Juno Slides / PowerPoint Pro)**: Freeform 16:9 `SlideCanvas.svelte` with multi-select/group drag, copy/paste/duplicate, Arrow nudging, Floating Mini-Toolbar, extra SVG/OOXML shapes (`triangle`, `star`, `diamond`, `badge`), Drop Shadow, 5 SmartArt presets, `Match Juno Theme` live preset, Slide Sorter Grid View with drag-and-drop reordering, Hide Slide, Master Footer & Slide Numbers, click-to-reveal animations, Pro Presenter Mode (Jump Grid `G`, Blackout `B`, Whiteout `W`, Laser `L`, Ink `P`, Notes `N`), `.pptx` export/import, and `@media print` handouts.
