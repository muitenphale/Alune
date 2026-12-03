# GEMINI.md — Alune

Teamfight Tactics (TFT) mobile automation bot targeting Android / emulators (e.g., LDPlayer 14) and TFT Vietnam (VNG `com.riotgames.league.teamfighttacticsvn`, Set 19). Built in Python (`pyproject.toml`, no `package.json`).

## Tech Stack & Key Libraries
- **Language / Runtime:** Python `>= 3.12` (`.python-version`: `3.12`, version `0.3.11` in `pyproject.toml`)
- **ADB & Capture:** `adb-shell[async,usb]==0.4.4`, `libusb1==3.1.0`, `av==14.0.0` (optional H.264 live stream), `psutil==6.0.0`
- **Computer Vision:** `opencv-python==4.10.0.84` (`TM_CCOEFF_NORMED` grayscale template matching), `numpy==1.26.4`, `imutils==0.5.4` (NMS)
- **Desktop GUI & Input:** Stdlib `tkinter` (dark sidebar UI, no console window), `pynput==1.8.1` (global hotkeys `<alt>+p`, `<alt>+n`)
- **Config, Logging & Metadata:** `ruamel.yaml==0.18.6` (comment-preserving YAML), `loguru==0.7.2`, `google-play-scraper==1.2.7`
- **Dev / Packaging (`pip install .[dev]`):** `black==26.3.1`, `isort==5.13.2`, `flake8==7.0.0`, `pylint==3.1.0`, `pyinstaller==6.13.0`

## Directory Map
- `main.py` — Entrypoint (`_run_with_ui` on main thread + `asyncio.run` bot thread; headless fallback on `tk.TclError`), device preconditions (`1280x720`, `240` dpi), GitHub/Play Store version checks, `handle_exit`.
- `alune/ui.py` — `AluneUI` (sidebar navigation: Dashboard, Live Logs, Traits Set 19, Settings) and custom `ToggleSwitch`.
- `alune/adb.py` — `ADB` async TCP/USB client, RSA keygen (`alune-output/adb_key`), screen capture/recording, tap/back actions, LDPlayer 14 / VNG foreground detection & dynamic launcher resolution.
- `alune/screen.py` — `ImageSearchResult`, `get_on_screen`, `get_button_on_screen`, `get_all_on_screen`, `_filter_stderr`.
- `alune/images.py` — `Coordinate`, `BoundingBox`, `Image` (`StrEnum`), `Trait` (`StrEnum`, 39 Set 19 traits, `get_traits_by_set`), `ClickButton`, `ImageButton`, `Button` (auto-binds `image_path` on module load).
- `alune/config.py` — `AluneConfig` (copies/migrates `alune/resources/config.yaml` -> `alune-output/config.yaml`, sanitizes values, live `set_traits`, `set_surrender_early`, `update_settings`).
- `alune/helpers.py` — `get_application_path` (config/logs next to exe), `get_resource_path` (`sys._MEIPASS` bundled assets), `is_version_string_newer`, `raise_and_exit`.
- `alune/tft/app.py` — `GameState` (`StrEnum`), `TFTApp` state machine (`get_app_state`, `take_app_decision`, `queue`, `loop`), hotkey setup, game-completed / pause callbacks.
- `alune/tft/game.py` — `TFTGame` in-match decisions (`handle_augments`, `buy_from_shop`, `check_surrender_state` at stage `3-2`, `surrender_game`, carousel/choice handling).
- `alune/images/` — Static `1280x720` templates (`buttons/*.png`, UI indicators, and `traits/*.png` at `16x16` grayscale).
- `alune/resources/config.yaml` — Default config template (`version: 16`, `set: 19`, default traits `hyperpop`, `frontman`).
- `Alune.spec` — PyInstaller onefile spec (`console=False`, bundles `alune/images` and `alune/resources`, icon `alune.ico`).
- `.github/workflows/` — `lint.yml` (Ubuntu Python 3.12 lint gate) and `build.yml` (Windows `Alune.exe` build + draft GitHub release on `workflow_dispatch`).

## Commands (Dev, Build, Lint, Test)
```bash
# Install (editable + dev tools)
pip install -e ".[dev]"

# Run locally (launches Tkinter UI + async bot)
python main.py

# Lint (exact CI sequence from .github/workflows/lint.yml)
isort --check .
flake8
black . --check --verbose --diff
pylint --persistent n --fail-under 10 -sn main.py alune

# Auto-format
isort . && black .

# Build Windows executable
pyinstaller Alune.spec   # outputs dist/Alune.exe

# Tests: no unit test suite exists in repo; validate with py_compile + OpenCV template checks
python -m py_compile main.py alune/*.py alune/tft/*.py
```

## Core Architectural Patterns & Conventions
- **Resolution Contract:** All screen captures, `BoundingBox` coordinates, and image templates are strictly calibrated to **`1280x720` at `240` dpi** (`REQUIRED_SCREEN_SIZE` / `REQUIRED_SCREEN_DENSITY` in `main.py`).
- **Template Auto-Resolution:** `Image` and `Trait` use `StrEnum._generate_next_value_` to map member names to `alune/images/{name}.png` and `alune/images/traits/{name}.png`. `Button` module-load loop binds every `ImageButton` attribute name to `alune/images/buttons/{name}.png`.
- **Threading Model:** Tkinter `AluneUI` runs on the main thread; the `asyncio` bot loop runs in a daemon thread. Cross-thread UI updates go exclusively through `AluneUI._queue` (polled every `100ms`); UI -> bot actions use `loop.call_soon_threadsafe(...)`.
- **State Machine:** `TFTApp.loop()` polls `get_app_state(screenshot)` and dispatches via `match` in `take_app_decision()`. Priority order in `get_app_state()` matters (e.g., `Button.check_choice` and `Button.check` precede `OPENGL_UPDATE_NOTICE` and `LOBBY`).
- **Formatting Rules:** Line length `120` (`pyproject.toml`, `.flake8`, `.pylintrc`). `isort` enforces `force_single_line = true` (one import per line, excluding `typing`). `black` targets `py312`. `pylint` requires **10.00/10** (`--fail-under 10`).

## Strict Rules & Gotchas
1. **Windowed Mode (`console=False`) `sys.stderr` is `None`:** Never assume `sys.stderr` exists or has `.fileno()`. Both `main.py` (Loguru sink) and `alune/screen.py` (`_filter_stderr`) must guard `sys.stderr is None`.
2. **PyInstaller Path Separation:** Always use `helpers.get_resource_path(...)` for read-only bundled images/defaults and `helpers.get_application_path(...)` for writable user files (`alune-output/config.yaml`, `adb_key`, logs).
3. **Never Break `1280x720` / `16x16` Scales:** UI templates must be cropped at `1280x720`; Set 19 shop trait icons must be `16x16` grayscale (matched at `precision = 0.85` inside `BoundingBox(295, 110, 1275, 230)`).
4. **Keep State Detection Resilient to Dynamic UI:** Do not tie `LOBBY` or `IN_QUEUE` to arena-dependent or battle-pass regions (`_is_lobby` uses `Button.play` + `Image.BACK`; `IN_QUEUE` uses `CANCEL_QUEUE` in its bottom-right box). Always bound `IN_GAME` / `POST_GAME` template searches to prevent loading-screen false positives.
5. **Non-Hanging Shutdown:** `handle_exit(adb_instance)` must stay wrapped in `asyncio.wait_for(..., timeout=4.0)` and `AluneUI._handle_stop` must retain its fallback close timer so ADB stalls never hang the GUI.
6. **Config Persistence:** Mutate user settings via `AluneConfig` setters (`set_traits`, `set_surrender_early`, `update_settings`) to keep `alune-output/config.yaml` comments intact and re-run `_sanitize()`. Bump `version` in `alune/resources/config.yaml` when schema/set defaults change.
7. **Pylint 10/10 Gate:** CI fails on any pylint score `< 10` or unsorted single-line imports. Run all four linters before pushing.
