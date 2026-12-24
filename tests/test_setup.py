"""Installing and removing, in a pretend user folder and a scratch registry key."""
import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import winreg
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import clawd_setup as setup

SCRATCH = r"Software\ClawdTests"


def value(key, name):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as k:
            return winreg.QueryValueEx(k, name)[0]
    except FileNotFoundError:
        return None


class SetupTest(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp(prefix="clawd & co ")
        self.addCleanup(shutil.rmtree, self.home, True)
        at = lambda *p: os.path.join(self.home, *p)
        self.settings = at(".claude", "settings.json")
        os.makedirs(at(".claude"))
        with open(self.settings, "w") as f:
            json.dump({"model": "opus"}, f)
        self.source = at("download")
        os.makedirs(os.path.join(self.source, "_internal"))
        for name in ("Clawd.exe", "LICENSE.txt", "PYTHON-LICENSE.txt", "holiday.jpg",
                     os.path.join("_internal", "python.dll")):
            open(os.path.join(self.source, name), "w").close()
        app = at("Programs", "Clawd")
        self.popen = mock.Mock()
        for patch in (
                mock.patch.multiple(
                    setup, APP=app, EXE=os.path.join(app, "Clawd.exe"),
                    RUN=SCRATCH + r"\Run", LISTED=SCRATCH + r"\Listed", SHORTCUT=at("Clawd.lnk"),
                    CLAUDE=at(".claude"), MEMORY=at("Memory"), OLD=[],
                    close_pet=mock.Mock(), make_shortcut=mock.Mock()),
                mock.patch.dict(os.environ, USERPROFILE=self.home),
                contextlib.redirect_stdout(io.StringIO())):
            patch.__enter__()
            self.addCleanup(patch.__exit__, None, None, None)
        self.addCleanup(self.clear_registry)

    def clear_registry(self):
        for key in (r"\Run", r"\Listed", ""):
            with contextlib.suppress(FileNotFoundError):
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, SCRATCH + key)

    def install(self):
        with mock.patch.object(setup.subprocess, "Popen", self.popen):
            setup.install(self.source)

    def test_install_copies_only_clawd_and_starts_him(self):
        self.install()
        self.assertEqual(set(os.listdir(setup.APP)), set(setup.PARTS))
        self.assertEqual(self.popen.call_args[0][0], [setup.EXE])
        self.assertEqual(value(setup.RUN, "Clawd"), '"' + setup.EXE + '"')
        self.assertEqual(value(setup.LISTED, "UninstallString"), '"' + setup.EXE + '" remove')
        with open(self.settings) as f:
            self.assertIn("Stop", json.load(f)["hooks"])

    def test_remove_puts_everything_back(self):
        self.install()
        os.makedirs(setup.MEMORY)
        open(os.path.join(setup.MEMORY, "memory.json"), "w").close()
        setup.remove()
        self.assertFalse(os.path.exists(setup.APP))
        self.assertFalse(os.path.exists(setup.MEMORY))
        self.assertIsNone(value(setup.RUN, "Clawd"))
        self.assertIsNone(value(setup.LISTED, "DisplayName"))
        with open(self.settings) as f:
            self.assertEqual(json.load(f), {"model": "opus"})

    def test_removing_himself_deletes_his_folder_a_little_later(self):
        self.install()
        with mock.patch.object(sys, "executable", setup.EXE):
            setup.remove()
        self.assertTrue(os.path.exists(setup.APP))
        for _ in range(100):
            if not os.path.exists(setup.APP):
                break
            time.sleep(0.1)
        self.assertFalse(os.path.exists(setup.APP))
        self.assertTrue(os.path.exists(self.source))

    def test_he_cannot_be_installed_from_his_own_folder(self):
        self.install()
        with self.assertRaises(RuntimeError):
            setup.install(setup.APP)
        self.assertTrue(os.path.exists(setup.EXE))

    def test_saying_no_changes_nothing(self):
        with mock.patch.object(setup, "say", return_value=7), \
                mock.patch.object(setup, "install") as install:
            setup.run("ask")
        install.assert_not_called()


if __name__ == "__main__":
    unittest.main()
