# Antigravity Prompt Pack for Juno v2 (`F:\june\juno-v2`)

Drop all files from `juno_v2_antigravity_pack.zip` into **`F:\june\juno-v2`**, open that folder in Antigravity, and run one phase at a time.

---

## Starter Prompt (Phase 0 — Setup & Windows Smart App Control Check)

```text
You are building Juno v2 inside my external hard drive folder `F:\june\juno-v2` on Windows 11 (16 GB RAM, RTX 4050 6 GB VRAM).

Before writing any code, read `rules.md` and `phase.md` in full, and treat `juno_web_reference.html`, `juno_pc_app_concept.html`, and `JUNO_logo.svg` in this folder as the visual/UX references.

Hard boundaries:
- Work ONLY inside `F:\june\juno-v2`. Never modify or delete `F:\june\juno`, `F:\june\models`, or the `OLLAMA_MODELS` environment variable.
- Preserve the approved Landing Page and About Me page closely as designed, and keep the original themes and Chat interface from `F:\june\juno` intact without heavy modifications.
- Keep everything 100% offline with zero `.bat` file reliance (Windows Smart App Control blocks `.bat` files).
- Optimize for external hard drive I/O: if Rust builds are slow on `F:`, configure or suggest a local `CARGO_TARGET_DIR` for scratch builds while keeping source, `data\juno.db`, and final release binaries on `F:\june\juno-v2`.

Start with **Phase 0 ONLY** from `phase.md`:
1. Check that `rustc`, `cargo`, `node`, and `npm` are installed (tell me exact Windows install commands if any are missing).
2. Scaffold the Rust workspace (`Cargo.toml`, `crates/juno-core`, `crates/juno-web`, `src-tauri`) and minimal Svelte 5 + Vite `frontend/`.
3. Run `cargo check --workspace` and a minimal `cargo tauri build` smoke test so I can verify Windows Smart App Control allows my locally compiled `Juno.exe`.

Stop after Phase 0 passes and report the exact commands to run and what to verify before we move to Phase 1.
```

---

## Phase 1 Prompt — Shared Rust Core (`crates/juno-core`)

```text
Phase 0 passed. Proceed to Phase 1 in `phase.md`: build `crates/juno-core` (SQLite WAL + FTS5, Ollama streaming + Unified Intent Router, reversible ledger + Undo stack, and the 6-stage non-AI EN/TL/HIL translator) and run `cargo test -p juno-core`. Stop after tests pass.
```

## Phase 2 Prompt — Dual Shells (`src-tauri` + `juno-web` + `bridge.ts`)

```text
Proceed to Phase 2 in `phase.md`: wire `src-tauri` IPC commands, `crates/juno-web` (Axum 0.8 `{id}` routes + SSE + `rust-embed`), and `frontend/src/lib/bridge.ts`. Verify both `cargo tauri dev` and `cargo run -p juno-web`. Stop after both verify.
```

## Phase 3 Prompt — Shared Svelte 5 UI (Preserving Landing, About, Themes & Chat)

```text
Proceed to Phase 3 in `phase.md`: port `juno_web_reference.html` and `juno_pc_app_concept.html` into modular Svelte 5 views connected to `bridge.ts`. Keep the Landing Page and About Me page faithful to the references, keep the original themes and Chat interface from `F:\june\juno` intact without heavy modifications, keep the 3D Clam & Pearl canvas outside Svelte reactivity, and preserve all 10 themes, flickering film grain, ambient animations, jelly physics, and the spacious Gantt chart. Run `npm run build` and verify zero errors.
```

## Phase 4 Prompt — PC Native Polish & Voice Sidecar

```text
Proceed to Phase 4 in `phase.md`: add the Windows System Tray, background SQLite reminder toast loop, and on-demand CPU `whisper-cli.exe` sidecar (0 GB VRAM), then build release binaries for both `Juno.exe` and `juno-web.exe`.
```
