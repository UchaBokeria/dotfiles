"""The editors' colours go into a file that is not ours."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from blackwall_theme.__main__ import merge  # noqa: E402


class Merge(unittest.TestCase):
    def test_keeps_what_is_there(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            ours = json.dumps({"workbench.colorCustomizations": {"a": "#000000"}})
            self.assertEqual(json.loads(merge(path, ours)), json.loads(ours))
            path.write_text('{"editor.fontSize": 14, "workbench.colorCustomizations": {"b": "#111111"}}')
            self.assertEqual(json.loads(merge(path, ours)),
                             {"editor.fontSize": 14, "workbench.colorCustomizations": {"a": "#000000"}})
            path.write_text('{\n  // mine\n  "editor.fontSize": 14\n}')
            self.assertIsNone(merge(path, ours))


if __name__ == "__main__":
    unittest.main()
