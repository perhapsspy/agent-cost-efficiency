import pathlib
import subprocess
import sys
import tempfile
import unittest

SCRIPT = pathlib.Path(__file__).resolve().parents[1] / "skills/agent-cost-efficiency/scripts/with_scratch.py"


class ScopedScratchTests(unittest.TestCase):
    def test_success_and_failure_remove_only_owned_scratch(self):
        with tempfile.TemporaryDirectory() as dest:
            destination = pathlib.Path(dest) / "kept"
            for code in (0, 7):
                with self.subTest(code=code):
                    result = subprocess.run(
                        [sys.executable, str(SCRIPT), "--", sys.executable, "-c",
                         "import os,pathlib,sys,tempfile;"
                         "p=pathlib.Path(os.environ['CODEX_TASK_TMP']);"
                         "assert p==pathlib.Path(tempfile.gettempdir());"
                         "(p/'scratch.txt').write_text('rebuildable');"
                         "pathlib.Path(sys.argv[1]).write_text(str(p));"
                         "print(p);sys.exit(int(sys.argv[2]))",
                         str(destination), str(code)],
                        capture_output=True, text=True,
                    )
                    self.assertEqual(result.returncode, code, result.stderr)
                    self.assertFalse(pathlib.Path(result.stdout.strip()).exists())
                    self.assertEqual(destination.read_text(), result.stdout.strip())


if __name__ == "__main__":
    unittest.main()
