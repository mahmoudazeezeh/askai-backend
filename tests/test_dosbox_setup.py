import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from windows_gui import installer_ops as ops

CONF = "[sdl]\nfullscreen=false\n\n[autoexec]\n# Lines in this section will be run at startup.\n"


class AutoexecLinesTests(unittest.TestCase):
    def test_fresh_config_gets_mount_drive_and_path(self):
        self.assertEqual(ops.autoexec_lines(CONF, r"C:\tasm"),
                         ['mount e "C:\\tasm"', "e:", "set path=z:\\;e:\\"])

    def test_existing_mount_only_adds_path(self):
        text = CONF + "mount e c:\\tasm\ne:\n"
        self.assertEqual(ops.autoexec_lines(text, r"C:\tasm"), ["set path=z:\\;e:\\"])

    def test_complete_config_is_left_alone(self):
        text = CONF + "MOUNT E C:\\TASM\nE:\nSET PATH=Z:\\;E:\\\n"
        self.assertEqual(ops.autoexec_lines(text, r"C:\tasm"), [])


class AddAutoexecTests(unittest.TestCase):
    def setUp(self):
        self.local = Path(tempfile.mkdtemp())
        (self.local / "DOSBox").mkdir()
        self.conf = self.local / "DOSBox" / "dosbox-0.74-3.conf"
        self.conf.write_text(CONF)
        patcher = mock.patch.dict(os.environ, {"LOCALAPPDATA": str(self.local)})
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_appends_lines_and_keeps_backup(self):
        msg = ops.add_dosbox_autoexec(r"C:\Program Files (x86)\DOSBox-0.74-3\DOSBox.exe", r"C:\tasm")
        text = self.conf.read_text()
        self.assertTrue(text.endswith('mount e "C:\\tasm"\ne:\nset path=z:\\;e:\\\n'))
        self.assertTrue(self.conf.with_suffix(".conf.askai.bak").is_file())
        self.assertIn("added", msg)

    def test_second_run_changes_nothing(self):
        exe = r"C:\Program Files (x86)\DOSBox-0.74-3\DOSBox.exe"
        ops.add_dosbox_autoexec(exe, r"C:\tasm")
        before = self.conf.read_text()
        self.assertIn("left unchanged", ops.add_dosbox_autoexec(exe, r"C:\tasm"))
        self.assertEqual(self.conf.read_text(), before)


class DosNamesTests(unittest.TestCase):
    def test_command_mode_copy_is_tasm1(self):
        self.assertEqual(ops.DOS_NAMES, ("ASKAI.EXE", "TASM1.EXE"))
        self.assertIn("ASKAI1.EXE", ops.OLD_DOS_NAMES)


if __name__ == "__main__":
    unittest.main()
