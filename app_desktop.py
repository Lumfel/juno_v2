r"""Juno v2 — Native Windows Desktop App Mode Launcher (pywebview + FastAPI + pystray).

Run directly without a console window (zero .bat reliance):
    .\.venv\Scripts\pythonw.exe app_desktop.py

Or with console logs for debugging:
    .\.venv\Scripts\python.exe app_desktop.py

Automated Phase 4 smoke test (verifies frameless WebView2, tray, voice status & reminder hook):
    .\.venv\Scripts\python.exe app_desktop.py --smoke-test
"""

from __future__ import annotations

import ctypes
import json
import os
import socket
import sys
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import uvicorn
import webview

from backend.api import create_app

ROOT_DIR = Path(__file__).resolve().parent
ICON_PATH = ROOT_DIR / "assets" / "juno.ico"
TRAY_PNG_PATH = ROOT_DIR / "assets" / "juno-256.png"
DESKTOP_LOG_PATH = ROOT_DIR / "data" / "juno_desktop.log"
APP_USER_MODEL_ID = "Juno.Desktop.v2"


def get_webview_storage_dir() -> Path:
    """Keep WebView2 user-data cache strictly off G:\\ so msedgewebview2.exe never locks the external drive."""
    base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    path = Path(base) / "JunoV2" / "WebView2"
    path.mkdir(parents=True, exist_ok=True)
    return path


def ensure_windowless_stdio(log_path: Path = DESKTOP_LOG_PATH) -> None:
    """Guard against `sys.stdout` / `sys.stderr` being None under Windows `pythonw.exe`."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    try:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        stream = open(log_path, "a", encoding="utf-8", buffering=1)
    except Exception:
        stream = open(os.devnull, "w", encoding="utf-8")
    if sys.stdout is None:
        sys.stdout = stream
    if sys.stderr is None:
        sys.stderr = stream

_JS_PAUSE_AUDIO = """
(() => {
  try { window.dispatchEvent(new Event('juno:pause-audio')); } catch {}
  try { if (typeof window.__junoPauseAudio === 'function') window.__junoPauseAudio(); } catch {}
  try {
    document.querySelectorAll('audio, video').forEach((el) => {
      try { el.pause(); } catch {}
    });
  } catch {}
  return true;
})()
"""

_JS_SHUTDOWN_AUDIO = """
(() => {
  try { window.dispatchEvent(new Event('juno:shutdown-audio')); } catch {}
  try { if (typeof window.__junoShutdownAudio === 'function') window.__junoShutdownAudio(); } catch {}
  try {
    document.querySelectorAll('audio, video').forEach((el) => {
      try {
        el.pause();
        el.removeAttribute('src');
        el.src = '';
        el.load();
      } catch {}
    });
  } catch {}
  return true;
})()
"""


_JS_REQUEST_EXIT = """
(() => {
  try { window.dispatchEvent(new CustomEvent('juno:request-exit')); } catch {}
  return true;
})()
"""

_JS_OPEN_CROSS_APP_ORB = """
(() => {
  try {
    window.dispatchEvent(new CustomEvent('juno:open-voice-orb', {
      detail: { mode: 'dictate', crossApp: true, autoStart: true }
    }));
  } catch {}
  return true;
})()
"""

_HOTKEY_MAP: dict[str, tuple[int, int]] = {
    # (Win32 MOD_* flags, VK_* code)
    "ctrl+alt+space": (0x0002 | 0x0001, 0x20),
    "ctrl+shift+space": (0x0002 | 0x0004, 0x20),
    "alt+shift+space": (0x0001 | 0x0004, 0x20),
    "ctrl+alt+j": (0x0002 | 0x0001, 0x4A),
    "ctrl+shift+d": (0x0002 | 0x0004, 0x44),
}


def _write_windows_clipboard(text: str) -> bool:
    """Safely place UTF-16 text on the Windows clipboard via 64-bit-safe ctypes calls."""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        kernel32.GlobalAlloc.argtypes = [ctypes.c_uint, ctypes.c_size_t]
        kernel32.GlobalAlloc.restype = ctypes.c_void_p
        kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalLock.restype = ctypes.c_void_p
        kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]
        kernel32.GlobalUnlock.restype = ctypes.c_int
        kernel32.GlobalFree.argtypes = [ctypes.c_void_p]
        kernel32.GlobalFree.restype = ctypes.c_void_p
        user32.OpenClipboard.argtypes = [ctypes.c_void_p]
        user32.OpenClipboard.restype = ctypes.c_int
        user32.SetClipboardData.argtypes = [ctypes.c_uint, ctypes.c_void_p]
        user32.SetClipboardData.restype = ctypes.c_void_p

        data = (text + "\0").encode("utf-16-le")
        hmem = kernel32.GlobalAlloc(0x0002, len(data))  # GMEM_MOVEABLE
        if not hmem:
            return False
        ptr = kernel32.GlobalLock(hmem)
        if not ptr:
            kernel32.GlobalFree(hmem)
            return False
        try:
            ctypes.memmove(ptr, data, len(data))
        finally:
            kernel32.GlobalUnlock(hmem)

        opened = False
        for _ in range(5):
            if user32.OpenClipboard(None):
                opened = True
                break
            time.sleep(0.03)
        if not opened:
            kernel32.GlobalFree(hmem)
            return False
        try:
            user32.EmptyClipboard()
            if not user32.SetClipboardData(13, hmem):  # CF_UNICODETEXT = 13
                kernel32.GlobalFree(hmem)
                return False
            return True
        finally:
            user32.CloseClipboard()
    except Exception:
        return False


def _send_ctrl_v_windows() -> bool:
    """Send a clean synthetic Ctrl+V keystroke to the currently focused Windows app."""
    if sys.platform != "win32":
        return False
    try:
        user32 = ctypes.windll.user32
        VK_CONTROL = 0x11
        VK_V = 0x56
        KEYEVENTF_KEYUP = 0x0002
        user32.keybd_event(VK_CONTROL, 0, 0, 0)
        user32.keybd_event(VK_V, 0, 0, 0)
        time.sleep(0.02)
        user32.keybd_event(VK_V, 0, KEYEVENTF_KEYUP, 0)
        user32.keybd_event(VK_CONTROL, 0, KEYEVENTF_KEYUP, 0)
        return True
    except Exception:
        return False


class CrossAppHotkeyListener:
    """Opt-in Windows global hotkey listener for Speak-and-Write Everywhere (pure stdlib ctypes)."""

    _HOTKEY_ID = 0x4A55  # 'JU'
    _WM_HOTKEY = 0x0312
    _WM_QUIT = 0x0012

    def __init__(self, on_trigger: Any) -> None:
        self._on_trigger = on_trigger
        self._lock = threading.Lock()
        self._thread: threading.Thread | None = None
        self._thread_id: int = 0
        self._enabled = False
        self._hotkey = "ctrl+alt+space"
        self.registered = False

    def configure(self, enabled: bool, hotkey: str = "ctrl+alt+space") -> dict[str, Any]:
        clean_hk = str(hotkey or "ctrl+alt+space").strip().lower()
        if clean_hk not in _HOTKEY_MAP:
            clean_hk = "ctrl+alt+space"
        with self._lock:
            self._stop_locked()
            self._enabled = bool(enabled)
            self._hotkey = clean_hk
            if self._enabled and sys.platform == "win32":
                ready = threading.Event()
                self._thread = threading.Thread(
                    target=self._run_loop,
                    args=(clean_hk, ready),
                    daemon=True,
                    name="JunoCrossAppHotkey",
                )
                self._thread.start()
                ready.wait(timeout=1.0)
        return {
            "ok": True,
            "enabled": self._enabled,
            "hotkey": self._hotkey,
            "registered": self.registered,
        }

    def _run_loop(self, hotkey: str, ready: threading.Event) -> None:
        from ctypes import wintypes

        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        self._thread_id = int(kernel32.GetCurrentThreadId())
        mods, vk = _HOTKEY_MAP[hotkey]
        # MOD_NOREPEAT (0x4000) prevents key-repeat spam while holding the combo
        ok = bool(user32.RegisterHotKey(None, self._HOTKEY_ID, mods | 0x4000, vk))
        self.registered = ok
        ready.set()
        if not ok:
            return
        try:
            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == self._WM_HOTKEY and msg.wParam == self._HOTKEY_ID:
                    try:
                        prev_hwnd = int(user32.GetForegroundWindow() or 0)
                        threading.Thread(target=self._on_trigger, args=(prev_hwnd,), daemon=True).start()
                    except Exception:
                        pass
        finally:
            try:
                user32.UnregisterHotKey(None, self._HOTKEY_ID)
            except Exception:
                pass
            self.registered = False

    def _stop_locked(self) -> None:
        tid = self._thread_id
        thr = self._thread
        self._thread = None
        self._thread_id = 0
        self.registered = False
        if tid and sys.platform == "win32":
            try:
                ctypes.windll.user32.PostThreadMessageW(tid, self._WM_QUIT, 0, 0)
            except Exception:
                pass
        if thr is not None and thr.is_alive():
            thr.join(timeout=0.5)

    def stop(self) -> None:
        with self._lock:
            self._enabled = False
            self._stop_locked()


def handle_native_closing(
    bridge: Any,
    tray: Any,
    quitting: threading.Event,
    stop_services: Any,
    *,
    request_exit_modal: Any = None,
) -> bool:
    """Handle `window.events.closing` on the WinForms UI thread WITHOUT blocking on `evaluate_js`.

    - When `request_exit_modal` is supplied (interactive Desktop run) and `quitting` is not yet set,
      dispatches the in-app "Are you sure you want to exit Juno?" modal on a daemon thread and
      returns `False` so native X / Alt+F4 never bypasses confirmation or deadlocks WinForms.
    - When `request_exit_modal` is None (legacy / unit tests), preserves close_to_tray & immediate exit.
    """
    if quitting.is_set():
        stop_services()
        return True
    if request_exit_modal is not None:
        threading.Thread(target=request_exit_modal, daemon=True).start()
        return False
    if getattr(bridge, "_close_to_tray", False) and getattr(tray, "active", False):
        threading.Thread(target=bridge.hide_to_tray, daemon=True).start()
        return False
    quitting.set()
    stop_services()
    return True


def should_force_process_exit(server_thread: threading.Thread | None = None) -> bool:
    """Return True if non-daemon threads, uvicorn server, or ThreadPoolExecutor workers could stall exit."""
    if server_thread is not None and server_thread.is_alive():
        return True
    for t in threading.enumerate():
        if t is threading.main_thread() or not t.is_alive():
            continue
        if not t.daemon or "ThreadPoolExecutor" in t.name:
            return True
    return False


def silence_window_audio(window: Any, *, release: bool = True, timeout_s: float = 0.45) -> bool:
    """Ask the WebView2 frontend to pause (or fully release) audio without risking deadlock."""
    if window is None:
        return False
    script = _JS_SHUTDOWN_AUDIO if release else _JS_PAUSE_AUDIO
    done = threading.Event()
    ok_holder = [False]

    def _run() -> None:
        try:
            window.evaluate_js(script)
            ok_holder[0] = True
        except Exception:
            pass
        finally:
            done.set()

    worker = threading.Thread(target=_run, daemon=True)
    worker.start()
    done.wait(timeout=timeout_s)
    return ok_holder[0]


class DesktopTrayController:
    """Windows System Tray (`pystray`) with authentic Clam & Pearl icon and toast notifications."""

    def __init__(self, on_show: Any, on_hide: Any, on_quit: Any) -> None:
        self._on_show = on_show
        self._on_hide = on_hide
        self._on_quit = on_quit
        self._icon: Any = None
        self.active = False

    def start(self) -> bool:
        try:
            import pystray
            from PIL import Image

            img_path = TRAY_PNG_PATH if TRAY_PNG_PATH.is_file() else ICON_PATH
            if not img_path.is_file():
                return False
            with Image.open(img_path) as raw_img:
                image = raw_img.convert("RGBA")
            menu = pystray.Menu(
                pystray.MenuItem("Show Juno", lambda _icon, _item: self._on_show(), default=True),
                pystray.MenuItem("Hide to Tray", lambda _icon, _item: self._on_hide()),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("Quit Juno", lambda _icon, _item: self._on_quit()),
            )
            self._icon = pystray.Icon("Juno", image, "Juno — Offline Companion", menu)
            self._icon.run_detached()
            self.active = True
            return True
        except Exception:
            self.active = False
            return False

    def notify(self, title: str, message: str) -> bool:
        if self._icon is None or not self.active:
            return False
        try:
            self._icon.notify(message, title)
            return True
        except Exception:
            return False

    def stop(self) -> None:
        icon = self._icon
        self._icon = None
        self.active = False
        if icon is not None:
            try:
                icon.visible = False
            except Exception:
                pass
            try:
                icon.stop()
            except Exception:
                pass


class DesktopWindowBridge:
    """Exposed to Svelte 5 via `window.pywebview.api` for frameless window & tray controls."""

    def __init__(
        self,
        *,
        frameless: bool = True,
        close_to_tray: bool = False,
        on_quit: Any = None,
        tray_ref: DesktopTrayController | None = None,
    ) -> None:
        self._window: webview.Window | None = None
        self._frameless = frameless
        self._maximized = False
        self._hidden_to_tray = False
        self._close_to_tray = bool(close_to_tray)
        self._on_quit = on_quit
        self._tray = tray_ref
        self._overlay_windows: list[Any] = []
        self._hotkey_listener: CrossAppHotkeyListener | None = None
        self._prev_external_hwnd: int = 0

    def attach(self, window: webview.Window) -> None:
        self._window = window

    def attach_hotkey_listener(self, listener: CrossAppHotkeyListener) -> None:
        self._hotkey_listener = listener

    def record_previous_window(self, hwnd: int) -> None:
        self._prev_external_hwnd = int(hwnd or 0)

    def configure_cross_app_dictation(self, enabled: bool, hotkey: str = "ctrl+alt+space") -> dict[str, Any]:
        if self._hotkey_listener is None:
            return {"ok": False, "enabled": False, "registered": False, "error": "Desktop hotkey listener unavailable."}
        return self._hotkey_listener.configure(bool(enabled), hotkey)

    def paste_to_previous_window(self, text: str) -> dict[str, Any]:
        """Copy dictated text to clipboard and paste cleanly into the previously focused OS window."""
        clean = str(text or "")
        if not clean.strip():
            return {"ok": False, "pasted": False, "copied": False, "error": "Nothing to paste."}
        copied = _write_windows_clipboard(clean)
        if not copied:
            return {"ok": False, "pasted": False, "copied": False, "error": "Clipboard access failed."}

        pasted = False
        hwnd = self._prev_external_hwnd
        if sys.platform == "win32" and hwnd:
            try:
                user32 = ctypes.windll.user32
                if user32.IsWindow(hwnd):
                    # Minimize Juno gently so OS yields foreground cleanly to the target app
                    if self._window is not None:
                        try:
                            self._window.minimize()
                        except Exception:
                            pass
                    time.sleep(0.12)
                    user32.SetForegroundWindow(hwnd)
                    time.sleep(0.12)
                    pasted = _send_ctrl_v_windows()
            except Exception:
                pasted = False
        return {"ok": True, "copied": True, "pasted": pasted}

    def get_window_state(self) -> dict[str, Any]:
        return {
            "mode": "desktop",
            "frameless": self._frameless,
            "maximized": self._maximized,
            "tray_active": bool(self._tray and self._tray.active),
            "close_to_tray": self._close_to_tray,
            "title": self._window.title if self._window else "Juno",
        }

    def set_close_to_tray(self, enabled: bool) -> dict[str, Any]:
        self._close_to_tray = bool(enabled)
        return {"ok": True, "close_to_tray": self._close_to_tray}

    def show_window(self) -> dict[str, Any]:
        if self._window is not None:
            try:
                self._window.show()
                self._window.restore()
            except Exception:
                pass
            self._hidden_to_tray = False
        return {"ok": True}

    def hide_to_tray(self) -> dict[str, Any]:
        if self._window is not None and self._tray and self._tray.active:
            # Always pause background music when hiding to tray so audio never lingers unseen.
            silence_window_audio(self._window, release=False)
            self._window.hide()
            self._hidden_to_tray = True
            self._tray.notify("Juno", "Running quietly in the system tray. Reminders stay active.")
            return {"ok": True, "hidden": True}
        return self.minimize()

    def minimize(self) -> dict[str, Any]:
        if self._window is not None:
            self._window.minimize()
        return {"ok": True}

    def toggle_maximize(self) -> dict[str, Any]:
        if self._window is not None:
            if self._maximized:
                self._window.restore()
                self._maximized = False
            else:
                self._window.maximize()
                self._maximized = True
        return {"ok": True, "maximized": self._maximized}

    def set_title(self, title: str) -> dict[str, Any]:
        if self._window is not None and title.strip():
            self._window.set_title(title.strip())
        return {"ok": True}

    def open_web_overlay(self, url: str, title: str = "Live Web Demo") -> dict[str, Any]:
        """Open a safe native pywebview overlay window for sites that block iframe embedding."""
        clean_url = str(url or "").strip()
        if not clean_url or len(clean_url) > 2048:
            return {"ok": False, "error": "URL is empty or too long."}
        try:
            parsed = urlparse(clean_url)
        except Exception:
            return {"ok": False, "error": "Invalid URL."}
        if (parsed.scheme or "").lower() not in ("http", "https") or not parsed.netloc:
            return {"ok": False, "error": "Only http:// and https:// URLs are allowed."}

        safe_title = (str(title or "").strip() or parsed.netloc)[:80]
        try:
            overlay = webview.create_window(
                title=f"Juno Live Web — {safe_title}",
                url=clean_url,
                width=1240,
                height=780,
                resizable=True,
                on_top=True,
            )
            self._overlay_windows.append(overlay)
            return {"ok": True, "url": clean_url, "title": safe_title}
        except Exception as exc:
            return {"ok": False, "error": str(exc)}

    def close_web_overlays(self) -> None:
        overlays = list(self._overlay_windows)
        self._overlay_windows.clear()
        for win in overlays:
            try:
                win.destroy()
            except Exception:
                pass

    def close(self) -> dict[str, Any]:
        """Exit completely by default; only hide to tray when `close_to_tray` is explicitly enabled."""
        if self._close_to_tray and self._tray and self._tray.active:
            return self.hide_to_tray()
        return self.quit_app()

    def quit_app(self) -> dict[str, Any]:
        self.close_web_overlays()
        if self._on_quit is not None:
            self._on_quit()
        elif self._window is not None:
            silence_window_audio(self._window, release=True)
            self._window.destroy()
        return {"ok": True}


def _set_windows_app_id(app_id: str = APP_USER_MODEL_ID) -> None:
    """Register an explicit Windows AppUserModelID so taskbar, Alt+Tab & toasts show Juno."""
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
    except Exception:
        pass


def _find_free_port(host: str = "127.0.0.1") -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind((host, 0))
        return int(sock.getsockname()[1])


def _wait_for_health(url: str, timeout_s: float = 10.0) -> dict[str, Any] | None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(url, timeout=0.5) as resp:
                if resp.status == 200:
                    return json.loads(resp.read().decode("utf-8"))
        except Exception:
            time.sleep(0.1)
    return None


def main() -> None:
    ensure_windowless_stdio()
    _set_windows_app_id()

    smoke_test = "--smoke-test" in sys.argv
    frameless = "--framed" not in sys.argv
    no_tray = "--no-tray" in sys.argv
    host = "127.0.0.1"
    port = _find_free_port(host)

    tray_holder: dict[str, DesktopTrayController | None] = {"tray": None}
    hotkey_holder: dict[str, CrossAppHotkeyListener | None] = {"listener": None}

    def _on_reminder_due(event: dict[str, Any]) -> None:
        tray = tray_holder["tray"]
        if tray is not None:
            due_str = str(event.get("due_at", "")).replace("T", " ")
            tray.notify("Juno Reminder", f"{event.get('title', 'Reminder')} ({due_str})")

    quitting = threading.Event()
    teardown_lock = threading.Lock()
    teardown_state = {"started": False, "destroyed": False, "checkpointed": False}
    window_holder: dict[str, webview.Window | None] = {"window": None}
    server_holder: dict[str, uvicorn.Server | None] = {"server": None}
    app_holder: dict[str, Any] = {"app": None}

    def _run_final_wal_checkpoint() -> None:
        """Run authoritative SQLite WAL TRUNCATE checkpoint once off the WinForms UI thread (V2-M-01)."""
        with teardown_lock:
            if teardown_state["checkpointed"]:
                return
            teardown_state["checkpointed"] = True
        a = app_holder["app"]
        if a is not None:
            try:
                svcs = a.state.services
                svcs.db.checkpoint_and_release()
                if svcs.dictionary is not None:
                    svcs.dictionary.checkpoint_and_release()
            except Exception:
                pass

    def _stop_background_services() -> None:
        """Non-blocking signal to stop hotkey listener, tray, and uvicorn (never blocks WinForms UI thread on SQLite)."""
        hk = hotkey_holder["listener"]
        if hk is not None:
            hk.stop()
        tray = tray_holder["tray"]
        if tray is not None:
            tray.stop()
        srv = server_holder["server"]
        if srv is not None:
            srv.should_exit = True

    def _quit_everything(*, destroy_window: bool = True, silence_audio: bool = True, arm_watchdog: bool = True) -> None:
        with teardown_lock:
            first_call = not teardown_state["started"]
            teardown_state["started"] = True
            quitting.set()
            should_destroy = destroy_window and not teardown_state["destroyed"]
            if should_destroy:
                teardown_state["destroyed"] = True

        win = window_holder["window"]
        if first_call and silence_audio and win is not None:
            silence_window_audio(win, release=True)
        _stop_background_services()
        if should_destroy and win is not None:
            try:
                win.destroy()
            except Exception:
                pass
        if first_call and arm_watchdog and not smoke_test:
            # Bounded 2.0s watchdog: drain HTTP server & flush WAL checkpoint off UI thread before os._exit(0)
            def _watchdog() -> None:
                try:
                    server_thread.join(timeout=1.6)
                except Exception:
                    pass
                _run_final_wal_checkpoint()
                time.sleep(0.4)
                os._exit(0)

            threading.Thread(target=_watchdog, daemon=True).start()

    app = create_app(
        mode="desktop",
        on_reminder_due=_on_reminder_due,
        on_shutdown_request=lambda: _quit_everything(destroy_window=True, silence_audio=False, arm_watchdog=True),
    )
    app_holder["app"] = app
    initial_close_to_tray = bool(app.state.services.db.get_setting("close_to_tray", False))
    initial_cross_app_enabled = bool(app.state.services.db.get_setting("cross_app_dictation_enabled", False))
    initial_cross_app_hotkey = str(app.state.services.db.get_setting("cross_app_dictation_hotkey", "ctrl+alt+space"))

    config = uvicorn.Config(
        app,
        host=host,
        port=port,
        log_level="warning",
        use_colors=False,
        log_config=None,
        timeout_graceful_shutdown=1,
    )
    server = uvicorn.Server(config)
    server_holder["server"] = server
    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()

    base_url = f"http://{host}:{port}"
    health = _wait_for_health(f"{base_url}/api/health")
    if health is None:
        server.should_exit = True
        server_thread.join(timeout=2.0)
        raise RuntimeError("Juno local FastAPI backend failed to start within timeout.")

    if smoke_test:
        print(f"SMOKE_HEALTH={json.dumps(health)}")

    bridge = DesktopWindowBridge(
        frameless=frameless,
        close_to_tray=initial_close_to_tray,
        on_quit=_quit_everything,
    )

    tray = DesktopTrayController(
        on_show=bridge.show_window,
        on_hide=bridge.hide_to_tray,
        on_quit=_quit_everything,
    )
    if not no_tray:
        tray.start()
    tray_holder["tray"] = tray
    bridge._tray = tray

    window = webview.create_window(
        title="Juno",
        url=base_url,
        js_api=bridge,
        width=1280,
        height=820,
        min_size=(960, 640),
        frameless=frameless,
        easy_drag=False,
        background_color="#0a1329",
    )
    window_holder["window"] = window
    bridge.attach(window)

    def _on_cross_app_hotkey(prev_hwnd: int) -> None:
        bridge.record_previous_window(prev_hwnd)
        bridge.show_window()
        win = window_holder["window"]
        if win is not None:
            try:
                win.evaluate_js(_JS_OPEN_CROSS_APP_ORB)
            except Exception:
                pass

    hotkey_listener = CrossAppHotkeyListener(_on_cross_app_hotkey)
    hotkey_holder["listener"] = hotkey_listener
    bridge.attach_hotkey_listener(hotkey_listener)
    if initial_cross_app_enabled and not smoke_test:
        hotkey_listener.configure(True, initial_cross_app_hotkey)

    def _dispatch_exit_modal() -> None:
        win = window_holder["window"]
        if win is not None:
            try:
                win.evaluate_js(_JS_REQUEST_EXIT)
            except Exception:
                _quit_everything()

    def _on_closing() -> bool:
        # Fires on native close (Alt+F4 / taskbar close) as well as programmatic destroy.
        # Never call evaluate_js synchronously on the WinForms UI thread (deadlocks WebView2).
        return handle_native_closing(
            bridge,
            tray,
            quitting,
            _stop_background_services,
            request_exit_modal=None if smoke_test else _dispatch_exit_modal,
        )

    def _on_closed() -> None:
        window_holder["window"] = None
        _quit_everything(destroy_window=False, silence_audio=False)

    window.events.closing += _on_closing
    window.events.closed += _on_closed
    icon_arg = str(ICON_PATH) if ICON_PATH.is_file() else None
    storage_dir = get_webview_storage_dir()
    # Enable native Windows Save dialog for Word/Slides/Ledger/Piano exports (C-02)
    webview.settings["ALLOW_DOWNLOADS"] = True

    def _run_smoke_probe() -> None:
        time.sleep(1.8)
        try:
            title = window.evaluate_js("document.title")
            body_text = window.evaluate_js("document.body.innerText")
            has_bridge = window.evaluate_js(
                "Boolean(window.pywebview && window.pywebview.api && typeof window.pywebview.api.quit_app === 'function')"
            )
            print(f"SMOKE_WEBVIEW_TITLE={title!r}")
            print(f"SMOKE_PYWEBVIEW_BRIDGE={has_bridge!r}")
            print(f"SMOKE_TRAY_ACTIVE={tray.active!r}")
            print(f"SMOKE_STORAGE_OFF_G={not str(storage_dir).upper().startswith('G:')!r}")
            print(
                "SMOKE_AEROGEL_UI_RENDERED="
                + repr(
                    "LOCAL · QUIET · YOURS" in str(body_text or "").upper()
                    and "START CHATTING" in str(body_text or "").upper()
                )
            )
            # Runtime-verify Exit Confirmation Modal opens on request-exit and Cancel keeps Juno open
            window.evaluate_js("window.dispatchEvent(new CustomEvent('juno:request-exit'))")
            time.sleep(0.35)
            modal_visible = window.evaluate_js(
                "Boolean(document.getElementById('exitModalTitle') && document.body.innerText.includes('Are you sure you want to exit Juno?'))"
            )
            window.evaluate_js("document.querySelector('.exit-cancel')?.click()")
            time.sleep(0.2)
            modal_closed_alive = window.evaluate_js(
                "Boolean(!document.getElementById('exitModalTitle') && document.body.innerText.toUpperCase().includes('START CHATTING'))"
            )
            print(f"SMOKE_EXIT_MODAL_OPENED={modal_visible!r}")
            print(f"SMOKE_EXIT_MODAL_CANCEL_STAYS_OPEN={modal_closed_alive!r}")
        finally:
            time.sleep(0.3)
            _quit_everything()

    try:
        if smoke_test:
            webview.start(_run_smoke_probe, gui="edgechromium", icon=icon_arg, storage_path=str(storage_dir))
        else:
            webview.start(gui="edgechromium", icon=icon_arg, storage_path=str(storage_dir))
    finally:
        _quit_everything(destroy_window=False, silence_audio=False, arm_watchdog=False)
        server_thread.join(timeout=2.0)
        if server_thread.is_alive():
            server.force_exit = True
            server_thread.join(timeout=1.5)
        _run_final_wal_checkpoint()
        try:
            sys.stdout.flush()
            sys.stderr.flush()
        except Exception:
            pass

    # If a non-daemon CLR/pystray thread, Uvicorn server, or asyncio ThreadPoolExecutor worker
    # lingers after clean teardown, force process exit so zero orphan pythonw.exe processes remain.
    if should_force_process_exit(server_thread):
        os._exit(0)


if __name__ == "__main__":
    main()
