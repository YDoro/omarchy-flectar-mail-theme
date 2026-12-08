#!/usr/bin/env python3
"""Paint Flectar Mail with the colors of the active Omarchy theme."""

import argparse
import fcntl
import json
import os
import re
import signal
import sqlite3
import subprocess
import sys
import time
from pathlib import Path

COLORS = Path.home() / ".local/state/omarchy/current/theme/colors.toml"
# Flectar keeps its settings in its main database (dirs::data_dir()/flectar-mail).
DATABASE = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share") / "flectar-mail/flectar-mail.db"
RUNTIME_DIR = Path(os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}")
# Outside the plugin folder, so removing the plugin does not take the user's old palette with it.
BACKUP = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "flectar-mail-theme/previous-theme.json"
BACKUP_KEYS = ("themePreset", "customTheme")
LOCK_NAME = "flectar-mail-theme.lock"
NOTIFICATION_ID_NAME = "flectar-mail-theme.notification"
PROCESS = "flectar-mail"
WINDOW_CLASS = "com.flectar.mail"

# Flectar's five custom-theme colors -> the Omarchy color each one takes. The light and dark
# slots both get them, so Flectar shows the theme whichever mode it is in. Order follows
# Flectar's CustomTheme struct, which is how Flectar itself writes them back.
FIELDS = {
    "Primary": "accent",
    "PageBackground": "dark_background",
    "Surface": "background",
    "Text": "foreground",
    "Border": "selection_background",
}


def read_colors(colors_file: Path) -> dict[str, str]:
    """Resolve a theme's colors, including Omarchy's derived shades."""
    if not colors_file.is_file():
        raise ValueError(f"no theme colors at {colors_file}")
    try:
        done = subprocess.run(
            ["omarchy-theme-color", "--file", str(colors_file), "--all"],
            capture_output=True, text=True, check=True, timeout=10,
        )
    except (OSError, subprocess.SubprocessError) as error:
        raise ValueError(f"could not read theme colors: {error}") from error
    return dict(line.split("\t", 1) for line in done.stdout.splitlines() if "\t" in line)


def build_custom_theme(colors: dict[str, str]) -> dict[str, str]:
    theme = {}
    for mode in ("light", "dark"):
        for field, name in FIELDS.items():
            value = colors.get(name, "")
            if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
                raise ValueError(f"theme color '{name}' is missing or not #rrggbb: {value!r}")
            theme[mode + field] = value
    return theme


def save_backup(settings: dict, backup: Path) -> None:
    """Keep the palette choice Flectar had before the plugin's first write; later writes keep it."""
    if backup.exists():
        return
    backup.parent.mkdir(parents=True, exist_ok=True)
    partial = backup.with_suffix(".tmp")
    partial.write_text(json.dumps({key: settings[key] for key in BACKUP_KEYS if key in settings}))
    partial.replace(backup)  # all or nothing: a half-written backup would restore garbage


def write_theme(colors: dict[str, str], database: Path, backup: Path) -> bool:
    """Select Flectar's custom palette with these colors; True only when something changed."""
    theme = build_custom_theme(colors)
    # mode=rw never creates a database; isolation_level=None leaves the transaction to us.
    conn = sqlite3.connect(database.as_uri() + "?mode=rw", uri=True, timeout=10, isolation_level=None)
    try:
        # Take the write lock before reading, so Flectar cannot save settings in between.
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute("SELECT value FROM app_settings WHERE key = 'settings'").fetchone()
        if row is None:
            raise ValueError("Flectar Mail has no saved settings yet: open it once first")
        settings = json.loads(row[0])
        if settings.get("themePreset") == "custom" and settings.get("customTheme") == theme:
            return False
        save_backup(settings, backup)  # raises before anything is overwritten
        # json_set touches only these two keys and keeps every other setting as it is.
        conn.execute(
            "UPDATE app_settings SET value = json_set(value, '$.themePreset', 'custom', '$.customTheme', json(?))"
            " WHERE key = 'settings'",
            (json.dumps(theme),),
        )
        conn.execute("COMMIT")
        return True
    finally:
        conn.close()  # rolls back anything not committed


def restore_theme(database: Path, backup: Path) -> None:
    """Put back the palette choice saved before the plugin's first write, then drop the backup."""
    saved = json.loads(backup.read_text())
    if not isinstance(saved, dict):
        raise ValueError(f"backup is not a JSON object: {backup}")
    conn = sqlite3.connect(database.as_uri() + "?mode=rw", uri=True, timeout=10, isolation_level=None)
    try:
        conn.execute("BEGIN IMMEDIATE")
        if conn.execute("SELECT 1 FROM app_settings WHERE key = 'settings'").fetchone() is None:
            raise ValueError("Flectar Mail has no saved settings to restore into")
        for key in BACKUP_KEYS:
            if key in saved:
                conn.execute("UPDATE app_settings SET value = json_set(value, ?, json(?)) WHERE key = 'settings'",
                             (f"$.{key}", json.dumps(saved[key])))
            else:  # Flectar had no value of its own: back to its default
                conn.execute("UPDATE app_settings SET value = json_remove(value, ?) WHERE key = 'settings'",
                             (f"$.{key}",))
        conn.execute("COMMIT")
    finally:
        conn.close()
    backup.unlink()  # only after the commit, so a failed restore keeps the backup


def flectar_pids() -> list[int]:
    done = subprocess.run(["pgrep", "-u", str(os.getuid()), "-x", PROCESS],
                          capture_output=True, text=True, timeout=10)
    return [int(pid) for pid in done.stdout.split()]


def has_window() -> bool:
    try:
        done = subprocess.run(["hyprctl", "clients", "-j"], capture_output=True, text=True, check=True, timeout=10)
        return any(client.get("class") == WINDOW_CLASS for client in json.loads(done.stdout))
    except (OSError, subprocess.SubprocessError, ValueError):
        return True  # unsure: ask instead of restarting under the user


def launch(background: bool) -> None:
    command = ["setsid", "-f", "uwsm-app", "--", PROCESS] + (["--background"] if background else [])
    subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def wait_for(condition, seconds: float = 20) -> bool:
    for _ in range(int(seconds / 0.5)):
        if condition():
            return True
        time.sleep(0.5)
    return condition()


def notify(headline: str, body: str, restart_button: bool) -> None:
    id_file = RUNTIME_DIR / NOTIFICATION_ID_NAME
    command = ["omarchy-notification-send", "-p"]
    try:
        previous = id_file.read_text().strip()
    except OSError:
        previous = ""
    if previous.isdigit():
        command += ["-r", previous]
    command += [headline, body]
    if restart_button:
        command += ["--action", "Restart now", "python3", "-I", "-B", str(Path(__file__).resolve()), "restart"]
    try:
        done = subprocess.run(command, capture_output=True, text=True, check=True, timeout=10)
        id_file.write_text(done.stdout.strip())
    except (OSError, subprocess.SubprocessError) as error:
        print(f"flectar_theme: could not notify: {error}", file=sys.stderr)


def restart(background: bool = False) -> int:
    with open(RUNTIME_DIR / LOCK_NAME, "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return 0  # a restart is already under way
        pids = flectar_pids()
        if not pids:
            return 0
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if not wait_for(lambda: not flectar_pids()):
            notify("Flectar Mail did not restart", "Close and open it again to apply the new colors.",
                   restart_button=False)
            return 1
        launch(background)
    return 0


def apply(notify_user: bool = True) -> int:
    if not DATABASE.is_file():
        return 0  # Flectar Mail is not installed or was never opened
    try:
        changed = write_theme(read_colors(COLORS), DATABASE, BACKUP)
    except (ValueError, OSError, sqlite3.Error) as error:
        print(f"flectar_theme: {error}", file=sys.stderr)
        return 1
    # Flectar reads its colors only at startup.
    if not (notify_user and changed and flectar_pids()):
        return 0
    if not has_window():
        return restart(background=True)  # only in the tray: nothing on screen to lose
    notify("Flectar Mail theme updated", "Restart Flectar Mail to apply the new colors", restart_button=True)
    return 0


def restore() -> int:
    if not BACKUP.is_file():
        print(f"flectar_theme: nothing to restore, no backup at {BACKUP}", file=sys.stderr)
        return 1
    try:
        restore_theme(DATABASE, BACKUP)
    except (ValueError, OSError, sqlite3.Error) as error:
        print(f"flectar_theme: {error}", file=sys.stderr)
        return 1
    print("Restored Flectar Mail's previous palette. Restart Flectar Mail to see it.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("apply").add_argument("--no-notify", action="store_true")
    commands.add_parser("restart")
    commands.add_parser("restore")
    args = parser.parse_args(argv)
    if args.command == "restart":
        return restart()
    if args.command == "restore":
        return restore()
    return apply(notify_user=not args.no_notify)


if __name__ == "__main__":
    sys.exit(main())
