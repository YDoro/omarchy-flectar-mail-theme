import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import flectar_theme as ft  # noqa: E402

COLORS = {
    "accent": "#679760",
    "dark_background": "#080b17",
    "background": "#0A0F1F",
    "foreground": "#FFFFFF",
    "selection_background": "#232735",
}
SETTINGS = {"theme": "system", "themePreset": "teal", "customTheme": {"lightPrimary": "#0969DA"}, "showTabs": True}


class TmpCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.db = Path(tmp.name) / "flectar mail.db"  # a space checks the URI quoting

    def make_db(self, settings=SETTINGS):
        with sqlite3.connect(self.db) as conn:
            conn.execute("CREATE TABLE app_settings (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
            if settings is not None:
                conn.execute("INSERT INTO app_settings VALUES ('settings', ?)", (json.dumps(settings),))
        conn.close()

    def settings(self):
        conn = sqlite3.connect(self.db)
        try:
            return json.loads(conn.execute("SELECT value FROM app_settings").fetchone()[0])
        finally:
            conn.close()


class BuildTest(unittest.TestCase):
    def test_both_modes_get_the_theme(self):
        theme = ft.build_custom_theme(COLORS)
        self.assertEqual(list(theme)[:5], ["lightPrimary", "lightPageBackground", "lightSurface",
                                           "lightText", "lightBorder"])
        for mode in ("light", "dark"):
            self.assertEqual(theme[mode + "Primary"], "#679760")
            self.assertEqual(theme[mode + "PageBackground"], "#080b17")
            self.assertEqual(theme[mode + "Surface"], "#0A0F1F")
            self.assertEqual(theme[mode + "Text"], "#FFFFFF")
            self.assertEqual(theme[mode + "Border"], "#232735")

    def test_rejects_missing_or_malformed_color(self):
        for bad in ({**COLORS, "accent": "red"}, {k: v for k, v in COLORS.items() if k != "foreground"}):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                ft.build_custom_theme(bad)


class WriteTest(TmpCase):
    def test_selects_custom_palette_and_keeps_other_settings(self):
        self.make_db()
        self.assertTrue(ft.write_theme(COLORS, self.db))
        settings = self.settings()
        self.assertEqual(settings["themePreset"], "custom")
        self.assertEqual(settings["customTheme"], ft.build_custom_theme(COLORS))
        self.assertEqual(settings["theme"], "system")
        self.assertIs(settings["showTabs"], True)

    def test_second_write_changes_nothing(self):
        self.make_db()
        ft.write_theme(COLORS, self.db)
        self.assertFalse(ft.write_theme(COLORS, self.db))

    def test_no_settings_row_is_an_error_and_writes_nothing(self):
        self.make_db(settings=None)
        with self.assertRaises(ValueError):
            ft.write_theme(COLORS, self.db)
        conn = sqlite3.connect(self.db)
        self.assertEqual(conn.execute("SELECT count(*) FROM app_settings").fetchone()[0], 0)
        conn.close()


class ApplyTest(TmpCase):
    def run_apply(self, pids, window):
        with mock.patch.object(ft, "DATABASE", self.db), \
             mock.patch.object(ft, "read_colors", return_value=COLORS), \
             mock.patch.object(ft, "flectar_pids", return_value=pids), \
             mock.patch.object(ft, "has_window", return_value=window), \
             mock.patch.object(ft, "notify") as notify, \
             mock.patch.object(ft, "restart", return_value=0) as restart:
            self.assertEqual(ft.apply(), 0)
        return notify, restart

    def test_no_database_does_nothing(self):
        notify, restart = self.run_apply(pids=[1], window=True)
        self.assertFalse(self.db.exists())
        notify.assert_not_called()
        restart.assert_not_called()

    def test_open_window_asks_to_restart(self):
        self.make_db()
        notify, restart = self.run_apply(pids=[1], window=True)
        self.assertTrue(notify.call_args.kwargs["restart_button"])
        restart.assert_not_called()

    def test_tray_only_restarts_in_background(self):
        self.make_db()
        notify, restart = self.run_apply(pids=[1], window=False)
        notify.assert_not_called()
        restart.assert_called_once_with(background=True)

    def test_not_running_or_unchanged_stays_quiet(self):
        self.make_db()
        for pids in ([], [1]):  # first: not running; second: colors already in place
            with self.subTest(pids=pids):
                notify, restart = self.run_apply(pids=pids, window=True)
                notify.assert_not_called()
                restart.assert_not_called()


if __name__ == "__main__":
    unittest.main()
