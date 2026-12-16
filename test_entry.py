import ast
import os
import struct
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import main


class EntryTest(unittest.TestCase):
    def test_gate_caps_and_determinism(self):
        with tempfile.TemporaryDirectory() as tmp:
            a = os.path.join(tmp, "nested", "a.png")
            b = os.path.join(tmp, "b.png")
            size_a = main.render(a)
            size_b = main.render(b)
            self.assertEqual(size_a, size_b)
            self.assertLessEqual(size_a, 1024 * 1024)
            with open(a, "rb") as fh:
                data = fh.read()
            with open(b, "rb") as fh:
                self.assertEqual(data, fh.read())
            self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
            width, height = struct.unpack(">II", data[16:24])
            self.assertLessEqual(width, 1024)
            self.assertLessEqual(height, 1024)

    def test_stdlib_only(self):
        path = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            "main.py")
        with open(path) as fh:
            tree = ast.parse(fh.read())
        allowed = {"math", "os", "random", "struct", "sys", "zlib"}
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertIn(alias.name.split(".")[0], allowed)
            elif isinstance(node, ast.ImportFrom):
                self.assertIn((node.module or "").split(".")[0], allowed)


if __name__ == "__main__":
    unittest.main()
