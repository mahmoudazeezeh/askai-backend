import tempfile
import unittest
from pathlib import Path

from windows_bridge import communication as c

REQ = (b"ASKAI/1\r\nID=0A1B0002\r\nSESSION=1234ABCD\r\nEXEDIR=E:\\ASKAI\\\r\nMODE=DEBUG\r\n"
       b"CWD=E:\\SUB\r\nFILE=FUN.ASM\r\nLOG=\r\n---\r\nwhy does it crash?\r\n")


class ParseTests(unittest.TestCase):
    def test_parse(self):
        r = c.parse_request(REQ)
        self.assertEqual((r.id, r.session, r.mode, r.cwd, r.file, r.log, r.text),
                         ("0A1B0002", "1234ABCD", "DEBUG", "E:\\SUB", "FUN.ASM", "", "why does it crash?"))

    def test_rejects_garbage(self):
        for bad in (b"", b"hello", REQ.replace(b"ASKAI/1", b"X"), REQ.replace(b"ID=0A1B0002", b"ID=zz"),
                    REQ.replace(b"MODE=DEBUG", b"MODE=RM"), REQ.replace(b"\r\n---\r\n", b"\r\n")):
            with self.assertRaises(c.ProtocolError):
                c.parse_request(bad)


class PathTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "SUB").mkdir()
        self.m = c.PathMapper(self.root, "E:\\ASKAI\\")

    def tearDown(self):
        self.tmp.cleanup()

    def test_mapping(self):
        r = self.root.resolve()
        self.assertEqual(self.m.dos_to_host("E:\\", "FUN.ASM"), r / "FUN.ASM")
        self.assertEqual(self.m.dos_to_host("E:\\SUB", "fun.asm"), r / "SUB" / "FUN.ASM")
        self.assertEqual(self.m.dos_to_host("E:\\SUB", "..\\X.ASM"), r / "X.ASM")
        self.assertEqual(self.m.dos_to_host("E:\\SUB", "\\Y.ASM"), r / "Y.ASM")
        self.assertEqual(self.m.dos_to_host("E:\\SUB", "E:\\Z.ASM"), r / "Z.ASM")
        self.assertEqual(self.m.host_to_dos(r / "SUB" / "A.ASM"), "E:\\SUB\\A.ASM")

    def test_other_drive_letter(self):
        m = c.PathMapper(self.root, "F:\\ASKAI\\")       # not hard-coded to E:
        self.assertEqual(m.dos_to_host("F:\\", "A.ASM"), self.root.resolve() / "A.ASM")

    def test_dotdot_cannot_leave_root(self):
        # like real DOS, ".." at the drive root stays at the root -> still inside TASM dir
        for name in ("..\\..\\WINDOWS\\WIN.INI", "\\..\\..\\X"):
            p = self.m.dos_to_host("E:\\", name)
            p.relative_to(self.root.resolve())

    def test_escape_blocked(self):
        for name in ("C:\\AUTOEXEC.BAT", "D:\\X.ASM", "C:..\\X"):
            with self.assertRaises(c.ProtocolError, msg=name):
                self.m.dos_to_host("E:\\", name)


class TextTests(unittest.TestCase):
    def test_ascii(self):
        t, ar = c.to_ascii("“Hi” – x→y ≤ 5 مرحبا بك")
        self.assertTrue(ar)
        self.assertTrue(all(ord(ch) < 128 for ch in t))
        self.assertIn('"Hi" - x->y <= 5', t)
        self.assertIn(c.ARABIC_NOTE, t)

    def test_format_width_and_crlf(self):
        out = c.format_for_dos("# Title\n**bold** " + "word " * 60 + "\n```asm\nMOV AX, BX\n```\n")
        lines = out.split("\r\n")
        self.assertTrue(all(len(l) <= 78 for l in lines))
        self.assertIn("TITLE", lines)
        self.assertNotIn("**", out)
        self.assertIn("MOV AX, BX", out)
        self.assertNotIn("\n", out.replace("\r\n", ""))

    def test_extract_program(self):
        ans = "x\n```asm\nMOV AX,1\n```\ntext\n```asm\n.MODEL SMALL\n.CODE\nMAIN PROC\nMAIN ENDP\nEND MAIN\n```"
        self.assertIn("END MAIN", c.extract_program(ans))
        self.assertIsNone(c.extract_program("```python\nprint(1)\n```"))


class SaveTests(unittest.TestCase):
    def test_fixed_copy_never_overwrites(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "FILE.ASM"
            src.write_bytes(b"ORIGINAL")
            (Path(d) / "FILE_F.ASM").write_bytes(b"USER EDITED")
            p1 = c.save_fixed_copy(src, "NEW1")
            p2 = c.save_fixed_copy(src, "NEW2")
            self.assertEqual(src.read_bytes(), b"ORIGINAL")
            self.assertEqual((Path(d) / "FILE_F.ASM").read_bytes(), b"USER EDITED")
            self.assertEqual((p1.name, p2.name), ("FILE_F2.ASM", "FILE_F3.ASM"))
            self.assertTrue(all(len(p.stem) <= 8 for p in (p1, p2)))

    def test_fixed_copy_name_differs_from_source(self):
        with tempfile.TemporaryDirectory() as d:
            src = Path(d) / "ABCDEF_F.ASM"
            src.write_bytes(b"X")
            p = c.save_fixed_copy(src, "Y")
            self.assertNotEqual(p.name, src.name)
            self.assertEqual(src.read_bytes(), b"X")

    def test_generated_numbering(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "FILE.ASM").write_bytes(b"MINE")
            p = c.save_generated(Path(d), "CODE")
            self.assertEqual(p.name, "FILE1.ASM")
            self.assertEqual((Path(d) / "FILE.ASM").read_bytes(), b"MINE")

    def test_response_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            c.write_response(Path(d), "0A1B0002", True, "Hello\r\nWorld “x”")
            data = (Path(d) / "RESP.TXT").read_bytes()
            self.assertTrue(data.startswith(b"ID=0A1B0002\r\nSTATUS=OK\r\n---\r\n"))
            self.assertIn(b'Hello\r\nWorld "x"', data)
            self.assertFalse((Path(d) / "RESP.TMP").exists())

    def test_take_request_deletes(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "REQ.TXT").write_bytes(REQ)
            self.assertEqual(c.take_request(Path(d)), REQ)
            self.assertFalse((Path(d) / "REQ.TXT").exists())
            self.assertIsNone(c.take_request(Path(d)))


if __name__ == "__main__":
    unittest.main()
