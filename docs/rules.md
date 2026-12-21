# Juno v2 — Engineering, Design & Safety Rules (`rules.md`)

All coding agents (including Antigravity) MUST read and follow these rules before creating or editing any file in `G:\june\juno_v2`.

## 1. External Drive & System Guardrails

* **Work only inside `G:\june\juno_v2`**. Treat `G:\june\juno` as a read-only backup; never refactor, overwrite, or delete files inside `G:\june\juno`.

* **Never touch `G:\june\models` or the `OLLAMA_MODELS` environment variable.**

* **Keep Python dependencies on `G:`**: Store the local virtual environment inside `G:\june\juno_v2\.venv` (always install packages such as `python-docx`, `python-pptx`, and `XlsxWriter` with `--no-cache-dir`) so `C:` stays clean. Store uploaded 3D Gallery artworks in `G:\june\juno_v2\gallery\`, document/slide media in `G:\june\juno_v2\media\`, ledger receipt attachments in `G:\june\juno_v2\receipts\`, and background music / Piano `.wav` exports in `G:\june\juno_v2\music\` as files on disk (never as SQLite blobs) while storing app metadata, personal dictionary, documents, storyboards, slide decks, study flashcards, piano sheets, and ledgers in `G:\june\juno_v2\data\juno.db` and the standalone FTS5 offline dictionary lexicon in `G:\june\juno_v2\data\dictionary.db`.

* **Do not rely on `.bat` files.** Windows Smart App Control blocks downloaded `.bat` scripts; provide direct terminal commands (`.\.venv\Scripts\pythonw.exe app_desktop.py`, `.\.venv\Scripts\python.exe app_web.py`, `npm.cmd ...`) or standard Windows shortcuts.

* **100% Offline Requirement**: Zero cloud APIs, zero external telemetry, zero CDN script or font dependencies in production builds (bundle CSS/JS and `three` locally via Vite; strip all `cdnjs` and Google Fonts links from reference files).

## 2. Hardware & Performance Optimization Rules

Target hardware: Windows 11 laptop, 13th-gen Intel CPU, 16 GB RAM, NVIDIA RTX 4050 (6 GB VRAM), running from external drive `G:`.

* **Protect the 6 GB VRAM Budget**: Reserve the GPU exclusively for Ollama (`qwen3:4b`, ~3 GB VRAM). Run local voice transcription via in-process **`faster-whisper`** (`small`, **CPU `int8`**, `device="cpu"`, `compute_type="int8"`, 0 GB VRAM) on demand only, releasing/unloading when idle so VRAM overhead is always 0 MB. For the **3D Gallery** (`Three.js`), cap uploaded texture dimensions at `2048px`, cap `devicePixelRatio` at `1.5`, pause `requestAnimationFrame` when hidden, and run full `.dispose()` cleanup (geometries, materials, textures, `reflectRT`, WebGL renderer) immediately upon leaving the Gallery view so **0% GPU/VRAM** is held while Ollama runs.

* **Keep 3D, Audio & Ambient Canvas Outside Framework Reactivity**: Run `particleStage`, `ambientCanvas`, `GalleryEngine` (`frontend/src/lib/gallery/GalleryEngine.ts`), and Phase 9's `OrchestraEngine` (`frontend/src/lib/audio/OrchestraEngine.ts`) + **Twinkle & Pop Canvas** in plain TypeScript/JS modules strictly outside Svelte `$state` runes. Schedule all Web Audio notes on `AudioContext.currentTime` with 100 ms lookahead for zero drift and stop/release all audio nodes immediately on view unmount or app exit. Cap `devicePixelRatio` at `1.5` and pause `requestAnimationFrame` whenever `document.hidden` is true. Use modern `THREE.SRGBColorSpace` / `renderer.outputColorSpace` (never deprecated `sRGBEncoding`).

* **Avoid Nested `backdrop-filter`**: Apply frosted blur only to outer card containers; use lightweight semi-transparent fills on inner rows, inputs, and pills to keep WebView2 at 60fps.

* **SQLite Optimization**: Always enable `PRAGMA journal_mode=WAL; PRAGMA synchronous=NORMAL; PRAGMA mmap_size=67108864;` on both `data\juno.db` and `data\dictionary.db`, and use `FTS5` for searching chat history, the offline translator lexicon, and the full offline dictionary + generational slang lexicon (never load huge JSON dictionaries into browser RAM).

* **Dual-Target Parity**: Every feature must work identically in both Desktop App mode (`pythonw.exe app_desktop.py` via `pywebview` + FastAPI) and Web mode (`python.exe app_web.py` via FastAPI HTTP/SSE) through `frontend/src/lib/bridge.ts`.

## 3. UI, UX & Theme Preservation Rules

* **Locked Reference Pages & Original Continuity (Do Not Overhaul)**: The **Landing Page** and **About Me** page in `juno_web_reference.html` / `juno_pc_app_concept.html` are approved and should be kept as-is without redesigning them. Likewise, preserve the **original themes** and **Chat interface** from `G:\june\juno` without modifying them heavily—layer new controls (mode pill, voice mic, daily brief, undo toast) subtly into the existing clean Chat experience rather than replacing its look and feel.

* **Core Visual Identity**: Japanese-Swiss + frosted raindrop glass with subtle rainbow prism refraction over persistent deep space cosmos.

* **Logo & Symbolism**: Use the exact authentic `JUNO_logo.svg` geometry (**clam shell wrapping a central pearl**, including both the upper sweeping shell and the lower clam lip). Never substitute generic rings or icons.

* **Typography**: Display headings in `Georgia, "Times New Roman", serif` (uppercase, tracked); body UI in `system-ui, "Segoe UI", sans-serif`.

* **Color Discipline**: Keep orange (`#ff7a3d`) strictly for subtle pop accents/CTAs. Avoid unnecessary micro-labels; align layouts with the eye using the **Law of Uniform Connectedness**.

* **Home Layout**: Symmetrical diagonal composition—top-left `JUNO` title with a **light, shapeless Gaussian canvas bokeh blur** over the enlarged left-half 3D Clam & Pearl, balanced against the bottom-right description, CTAs, and compact preview card.

* **Landing Page Poem (Preserved from `G:\june\juno\js\poem.js` & `css/poem.css`)**: Keep the 8-line lyric box on the start page with delayed fade-in, line-by-line highlight, smooth programmatic auto-centering (look-only, non-interactive), and a **Play poem in a loop** toggle in Settings.

* **Background Music Player (Preserved from `G:\june\juno\js\music.js` & `music/`)**: Keep local audio tracks in `G:\june\juno_v2\music\` (copied from `G:\june\juno\music\`, never modifying the original folder), served via `GET /api/music` and `/music`, with a titlebar `♪` toggle plus Play/Pause, Next, Rescan, Shuffle, and Volume controls in Settings.

* **Spacious Gantt Chart**: Never squish Gantt bars. Maintain generous row height (`>= 52px`), glossy theme-colored bars (`>= 32px` tall), zoom controls (`Week / 2 Weeks / Month`), a dedicated Reminders lane, and a live bottom bar inspector.

* **3D Fabric Swiss Art Gallery (`kunsthalle_3d_fabric_swiss_art_gallery.html` Reference)**: Add a **Gallery** navigation entry without altering the approved Landing Page (including Poem box), About Me page, Background Music player, 10 original themes, or original Chat interface. Preserve the reference Swiss HUD (`ALL` / `01`–`04` rooms, 5 spatial modes `ORBIT`/`PINCH`/`SOLID`/`FAN`/`WARP`, 3D-tracked floating Swiss bullet label, far-right micro-tick index, aspect-ratio-preserving drag-and-drop Hang modal for any ratio including `2560×1440` and `1223×2700`, plus edit/delete for hung artworks) and keep its dedicated **Gallery Sub-Settings drawer** separate from Juno's global Settings drawer (persisted in `data/juno.db`).

* **Juno Word, Slides, Study & Piano Studios (Phases 6–9)**: Add **Word** (`DocumentStudioView.svelte`), **Slides** (`SlidesStudioView.svelte`), **Study** (`StudyView.svelte`), and **Piano** (`PianoStudioView.svelte`) navigation entries cleanly without modifying the approved Landing Page (including Poem box), About Me page, Background Music player, 10 original themes, or original Chat interface. Slides and Study cards may pull image artworks directly from `G:\june\juno_v2\gallery\`, and Juno Piano may export offline `.wav` files directly to `G:\june\juno_v2\music\`. All studios must keep AI assistance strictly optional (explicit button-triggered only; zero automatic LLM calls while editing, studying, or composing).

* **Theme-Reflective Design Rule (All Modules, Phases 3–9)**:
  - **Every view must dynamically reflect all 10 Juno themes** (`paul`, `warm`, `golden`, `far`, `cool`, `sill` light mode, `paris`, `mirage`, `lantern`, `cherry`) using Juno's shared theme CSS variables (`--bg`, `--panel`, `--panel-rgb`, `--line`, `--ink`, `--muted`, `--brand`, `--brand-ink`, `--accent`, `html[data-scheme='light']`, frosted glass tokens, film grain, and ambient backgrounds)—never hardcode static colors that ignore theme switches.
  - **Juno Word**: Desk chrome, Storyboard cards, Anticipation Updates Bar, indentation ruler, and Grammar/Dictionary/Translate sidebar follow the active theme (keep an optional **"White Paper Sheet"** toggle for the document page itself so printing/reading stays crisp).
  - **Juno Slides**: Editor workspace and Proofread/Dictionary/Translate sidebar follow the active theme, plus include a **"Match Active Juno Theme"** slide-deck palette preset.
  - **Juno Study & Flashcards**: Frosted card surfaces, progress bars, retention charts, and Pomodoro ring adapt to all 9 dark themes and `sill` (Window Sill light theme) with readable contrast.
  - **Juno Piano & Pocket Orchestra**: Keyboard accents, Juno Sheet code-editor highlights, metronome pulse, interactive `? Manual` panel, and the **Twinkle & Pop** canvas particle colors dynamically pull from the active theme's brand/accent palette (e.g., warm amber/lantern glow in `lantern`, sakura pink in `cherry`, azure in `paul`, crisp light contrast in `sill`).
  - **3D Gallery**: Keep the `Match Juno Theme` vs. `Swiss White` atmosphere toggle in Gallery Sub-Settings.

* **Preserve All 10 Existing Themes Intact** (do not drop or alter palettes):

| Key | Name | Scheme | BG | Brand | Accent | Grain | Ambient `bgMode` |
| ----- | ----- | ----- | ----- | ----- | ----- | ----- | ----- |
| `paul` | Paul's Blue | dark | `#0a1329` | `#0b72a8` | `#b9d3ee` | `0` | `waves` |
| `warm` | Warm Hue | dark | `#151236` | `#c9453b` | `#f8b255` | `0` | `aurora` |
| `golden` | Golden Shadows | dark | `#070a47` | `#e8a117` | `#f7ba25` | `0` | `waves` |
| `far` | Far Side | dark | `#12101c` | `#4a5cc0` | `#f2b04e` | `0.22` | `aurora` |
| `cool` | Cool Ambient | dark | `#0e1030` | `#5a5fd6` | `#b6c0ff` | `0` | `stars` |
| `sill` | Window Sill | light | `#9eb4cc` | `#1d5a94` | `#164e82` | `0` | `aurora` |
| `paris` | Raining Paris | dark | `#070c17` | `#286aa4` | `#82ccfc` | `0` | `rain` |
| `mirage` | Sleep Mirage | dark | `#0b0b0d` | `#d8d8d2` | `#e4e4df` | `0.28` | `stars` |
| `lantern` | Japanese Lantern | dark | `#110a06` | `#b84c1e` | `#d9883d` | `0.16` | `lanterns` |
| `cherry` | Cherry Bough | dark | `#1a0c13` | `#cf5672` | `#ffba8c` | `0.14` | `petals` |

* **Effects & Motion**: Include the animated dual-layer flickering film grain (`grainmove`), theme-matched ambient animations, gentle workflow node bobbing, and optional jelly spring physics—all toggleable in Settings and respecting `prefers-reduced-motion`.

## 4. AI, Translator & Persona Safety Rules

* **Ollama Configuration**: Send `think: false` (`THINK_OFF = true`), keep `THINK_SWITCH = false` (never append `/no_think`), and strip any `<think>...</think>` blocks cleanly.

* **Modelfile Purity in Pure Chat**: In `Friend` mode with no action intent, send **no JS/Python system prompt** and **no tool definitions** so `Modelfile-juno-friend` controls Juno’s gentle counseling-friend persona.

* **Unified Intent Router**: Only attach the 3–5 tools matching the detected category (`settings`, `workspace`, `ledger`) so `qwen3:4b` stays fast and accurate. Always pass explicit short IDs (`#1`, `#2`) alongside names for safe edits, and record an **Undo snapshot** for every AI mutation.

* **Accounting Integrity (Ledger Advancement Track)**: Always store monetary amounts as exact integer minor units (`amount_cents` / `signed_cents`) and FX rates as integer `rate_micros` (`rate * 1_000_000`), enforce `SUM(signed_cents) == 0` on double-entry split transactions, enforce fiscal period close locks (`ledger_closed_periods`) against back-dating, keep reversals immutable, store uploaded receipts/media strictly on disk (`G:\june\juno_v2\receipts\` and `G:\june\juno_v2\media\`, never SQLite blobs), and run auto-categorization rules, financial statements, reconciliation, forecasting, and `.xlsx` export 100% deterministically (0 AI). Keep `LEDGER_TOOLS` at `<= 5` tools for `qwen3:4b`.

* **Safety Boundaries**: Never put phone numbers or hotlines inside Juno, prompts, or Modelfiles. Preserve Juno’s supportive, non-clinical friend role (no diagnosing or medication advice).

* **Dedicated Offline Translator, US/UK Grammar Engine, Full Offline Dictionary & SM-2 Study (Zero-AI Core)**:
  - The offline translator (`backend/core/translator/`) must run **100% algorithmically (zero AI/LLM)** across 6 languages (**EN, HIL, TL, FR, ES, JA**) via English-pivot + family-direct rules (`tl ↔ hil`, `fr ↔ es`, and pure-algorithm Japanese tokenization + SOV↔SVO reordering + particle mapping + Romaji), preserving `[?]` unknown-word markers and inline SQLite FTS5 user dictionary additions across all 6 languages. Only invoke Ollama if the user explicitly clicks **"Ask Juno AI to polish"** or asks in Chat.
  - The US/UK Grammar Engine (`backend/core/grammar.py`, Phase 5) must run **100% deterministically with zero LLM and zero JVM/Java dependency**, supporting `en-US` and `en-GB`, categorized findings (**Spelling/Red**, **Grammar & Punctuation/Blue**, **Style/Passive/Wordiness/Readability/Purple**, **US↔UK Dialect/Teal**), a **`Formal` vs. `Casual/Creative` register toggle** (recognizing valid slang in creative writing), SQLite personal dictionary, readability metrics, and 1-click dialect conversion.
  - The Full Offline Dictionary (`backend/core/dictionary.py`, `data/dictionary.db` with FTS5, Phase 5) must run **100% offline with zero AI**, covering **EN (`en-US`/`en-GB`), HIL, TL, and ES** (definitions, POS, synonyms/antonyms, usage examples, cross-language lookups), a tagged **Generational Slang & Era Lexicon** (**Boomer 1960s–70s**, **Gen X 1980s–90s**, **Millennial 2000s–10s**, **Gen Z 2020s+** with era badges, plain-English meanings, and register tags), and offline CSV/JSONL pack import.
  - Juno Study & Flashcards (`backend/core/study.py`, Phase 8) must compute **SM-2 spaced repetition**, Cloze parsing, Quiz/Cram sessions, and streaks **100% algorithmically (0 AI)** in `data/juno.db`; AI remains strictly opt-in.

* **Voice Input UX**: Always place transcribed text into the input field for **edit-before-send** (never auto-send).

## 5. Agent Workflow & Verification Rules

* **One Phase at a Time**: Never build multiple phases in one pass. Stop at each phase’s Exit Gate and report status before continuing.

* **Mandatory Checks After Edits**: Run `.\.venv\Scripts\python.exe -m pytest` (where applicable) and smoke checks for Python backend changes, and `npm.cmd run build` inside `frontend/` for UI changes.

* **FastAPI Conventions**: Use standard `{id}` path parameters, typed Pydantic v2 models, and clean SSE streaming (`text/event-stream`).

* **Keep Comments Clear & Ask Before Restructuring**: Preserve readable file headers/comments and ask the user before changing the folder layout defined in `phase.md`.
