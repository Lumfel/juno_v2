# Juno v2 — 100% Offline Local Companion & Productivity Suite

Juno v2 is a local-first, 100% offline desktop and web studio built with **Python + FastAPI + `pywebview`** and **Svelte 5 + TypeScript + Vite**. All data stays on disk in local SQLite (`data/juno.db` and `data/dictionary.db` in WAL + FTS5 mode) with zero cloud telemetry, zero `.bat` files, and optional local Ollama AI strictly on demand.

## Features

- **10 Curated Aerogel Themes** (including `Window Sill` light mode, `Paul's Blue`, `Raining Paris`, `Sleep Mirage`, `Japanese Lantern`, `Cherry Bough`) with an optional **3D Clam & Pearl Particle Stage** (disableable for 0-CPU static gradients).
- **Landing Space**: 8-line interactive Poem box + local Background Music player scanning `music/`.
- **Offline Companion Chat**: Streams from local Ollama (`http://localhost:11434`) with optional CPU `faster-whisper` (`int8`, 0 GB VRAM) voice dictation and 1-click Undo for workspace actions.
- **Workspace & Accounting Ledger**: Gantt timeline, tasks, reminders, calendar, node workflow, double-entry reversible accounting ledger with budgets, reconciliations, multi-currency FX, `.xlsx`/`.csv` exports, and fiscal period locks.
- **Juno Word Pro**: Offline `.docx`/`.md`/`.html`/PDF editor with multi-page layout, rulers, Storyboard progressions, **Versh-style Songwriting Mode** (inline chords with Web Audio playback, transpose, syllable counter, rhyme highlighting, alternate takes, per-section voice memos), 0-AI US/UK Grammar engine, offline 4-language Dictionary, and 6-language Translator.
- **Juno Slides Pro**: Offline `.pptx` presentation studio with freeform objects, native charts/tables, Gallery artwork integration, and Presenter Mode.
- **Juno Study**: 100% offline SM-2 spaced repetition flashcards, Cloze deletions, Cram mode, and Pomodoro timer.
- **Juno Piano & Pocket Orchestra**: Row-by-row orchestration grid across 5 orchestral sections, offline Web Audio synthesis, live **MusicXML 4.0** SVG sheet engraving (`opensheetmusicdisplay`), floating musical note pop-outs, and `.wav`/`.musicxml` export.
- **3D Kunsthalle Gallery**: Offline Three.js cloth-physics exhibition gallery with 5 spatial modes and full WebGL VRAM disposal on tab switch.

## Quick Setup (Windows / Linux / macOS)

### Prerequisites
- **Python 3.11+**
- **Node.js 20+** (only needed to rebuild `frontend/dist`)
- *(Optional)* **Ollama** running locally on `http://localhost:11434` for Chat.

### 1. Create a local virtual environment & install Python dependencies
```powershell
# Windows (PowerShell)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```
```bash
# Linux / macOS
python3 -m venv .venv
./.venv/bin/python -m pip install -r requirements.txt
```

### 2. Build the offline frontend bundle (if `frontend/dist` is not already built)
```powershell
cd frontend
npm.cmd install   # or `npm install` on Linux/macOS
npm.cmd run build # or `npm run build` on Linux/macOS
cd ..
```

### 3. Run Juno v2
- **Desktop App Mode (recommended — native window + system tray):**
  ```powershell
  # Windows (windowless)
  .\.venv\Scripts\pythonw.exe app_desktop.py
  # Linux / macOS (or Windows with console logs)
  ./.venv/bin/python app_desktop.py
  ```
- **Local Web Mode (`http://127.0.0.1:8000`):**
  ```powershell
  .\.venv\Scripts\python.exe app_web.py
  ```

See [HOW_TO_RUN.md](HOW_TO_RUN.md) for full keyboard shortcuts, desktop shortcut instructions, voice model caching, and developer test commands.

## Architecture & Docs
- `backend/core/`: Shared offline SQLite WAL/FTS5 services, grammar, dictionary, translator, ledger, documents, decks, songs, study, and MusicXML/WAV studio.
- `backend/api/`: Shared FastAPI REST + SSE routers with localhost CSRF/Origin protection and clean shutdown WAL checkpointing.
- `frontend/src/`: Svelte 5 UI with modular API clients (`src/lib/api/`), plain-TS audio/3D engines outside Svelte reactivity, and single-active-tab lifecycle scheduling.
- `docs/`: Internal design notes, reference prototypes, and security audit reports.
