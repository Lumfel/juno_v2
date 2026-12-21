# How to Run Juno v2 (`G:\june\juno_v2`)

Juno v2 runs **100% offline** from `G:\june\juno_v2` with **zero `.bat` files** (so Windows Smart App Control never blocks startup) and keeps all Python packages inside `G:\june\juno_v2\.venv` so `C:` stays clean.

---

## 1. Launch Desktop App Mode (Recommended)

Opens a native frameless Windows WebView2 window with the Clam & Pearl taskbar/titlebar icon, Windows System Tray (`Show Juno` / `Hide to Tray` / `Quit Juno`), and background reminder notifications.

Open **PowerShell** and run:

```powershell
cd G:\june\juno_v2
.\.venv\Scripts\pythonw.exe app_desktop.py
```

- **Closing `×`**: Exits Juno completely (immediately stops background music, tray icon, local FastAPI server, and WebView2 process).
- **Optional tray minimization**: Enable **Minimize to tray on close** in Settings (or right-click the tray icon → **Hide to Tray**); hiding to tray automatically pauses background music while reminders stay active. Right-click the Clam & Pearl tray icon → **Quit Juno** to exit anytime.
- **Debug with console logs**:
  ```powershell
  cd G:\june\juno_v2
  .\.venv\Scripts\python.exe app_desktop.py
  ```
- **Optional flags**: `--framed` (standard Windows titlebar), `--no-tray` (disable system tray).

---

## 2. Launch Local Web Mode

Runs the exact same FastAPI backend, SQLite database (`data\juno.db`), music library, and Svelte 5 UI in your browser:

```powershell
cd G:\june\juno_v2
.\.venv\Scripts\python.exe app_web.py
```

Then open **http://127.0.0.1:8000** in Edge, Chrome, or Firefox.

If port `8000` is already in use, pick another port:

```powershell
cd G:\june\juno_v2
.\.venv\Scripts\python.exe app_web.py --port 8080
```

---

## 3. Optional: 1-Click Windows Shortcut (No `.bat` File)

To launch Juno Desktop from your Desktop or Start Menu with the Clam & Pearl icon:

1. Right-click your Desktop → **New → Shortcut**.
2. **Target**:
   ```text
   G:\june\juno_v2\.venv\Scripts\pythonw.exe G:\june\juno_v2\app_desktop.py
   ```
3. Name it **Juno** and click **Finish**.
4. Right-click the shortcut → **Properties**:
   - Set **Start in** to `G:\june\juno_v2`
   - Click **Change Icon…** → browse to `G:\june\juno_v2\assets\juno.ico` → **OK**.

---

## 4. Local AI (Ollama), Music, Voice & Data Paths

| Feature | Location / Notes |
| :--- | :--- |
| **Ollama (Chat & AI Tools)** | Make sure Ollama is running locally (`http://localhost:11434`). Uses your existing `OLLAMA_MODELS` (`G:\june\models`) untouched. |
| **SQLite Database** | `G:\june\juno_v2\data\juno.db` (WAL mode + FTS5 search). |
| **Background Music** | Drop `.mp3`, `.ogg`, `.opus`, `.wav`, `.m4a`, `.aac`, `.flac`, or `.webm` files into `G:\june\juno_v2\music\`, then click **Rescan** in Settings (or toggle `♪` in the titlebar). |
| **3D Gallery Artworks** | Uploaded images are stored as files in `G:\june\juno_v2\gallery\` and indexed in `data\juno.db`. |
| **Offline Translator** | Runs 100% algorithmically (0 AI / 0 VRAM) — works even if Ollama is stopped. |

### Optional One-Time Offline Voice Cache (`faster-whisper` CPU `int8`, 0 GB VRAM)

To pre-download the `small` Whisper CPU model into `G:\june\juno_v2\models\whisper` while online so voice input works with Wi-Fi off:

```powershell
cd G:\june\juno_v2
.\.venv\Scripts\python.exe -c "from faster_whisper import WhisperModel; WhisperModel('small', device='cpu', compute_type='int8', download_root=r'G:\june\juno_v2\models\whisper'); print('Whisper small cached!')"
```

---

## 5. Keyboard Shortcuts Inside Juno

- `1` — Home (Landing + 8-line Poem)
- `2` — Chat
- `3` — Workspace (Gantt, Tasks, Reminders, Calendar, Workflow, Accounting)
- `4` — Word (Offline `.docx` Editor, US/UK Grammar Underlines & 6-Language Translate)
- `5` — Slides (Offline `.pptx` Deck Studio, 6 Layouts, Gallery Images, Present Mode)
- `6` — Offline Translator & US/UK Grammar Lab (EN · HIL · TL · FR · ES · JA)
- `7` — 3D Gallery (Kunsthalle · drag & drop artworks, 5 modes, Gallery Sub-Settings)
- `8` — 3D Morph
- `9` — About
- `Esc` — Close open drawers/modals or exit Present Mode

---

## 6. Developer Checks & Rebuild Commands

- **Run backend & API test suite**:
  ```powershell
  cd G:\june\juno_v2
  .\.venv\Scripts\python.exe -m pytest -v
  ```
- **Type-check & rebuild Svelte 5 frontend** (use `npm.cmd` in PowerShell):
  ```powershell
  cd G:\june\juno_v2\frontend
  npm.cmd run check
  npm.cmd run build
  ```
- **Automated Desktop window + tray smoke test**:
  ```powershell
  cd G:\june\juno_v2
  .\.venv\Scripts\python.exe app_desktop.py --smoke-test
  ```
