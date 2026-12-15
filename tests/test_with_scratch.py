import json
import os
import pathlib
import signal
import time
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


    @unittest.skipUnless(os.name == "posix", "requires a delivered, catchable SIGTERM")
    def test_sigterm_to_wrapper_stops_direct_child_and_cleans_scratch(self):
        with tempfile.TemporaryDirectory() as dest:
            durable = pathlib.Path(dest) / "durable.json"
            child = None
            wrapper = subprocess.Popen(
                [sys.executable, str(SCRIPT), "--", sys.executable, "-c",
                 "import json,os,pathlib,sys,time;"
                 "p=pathlib.Path(os.environ['CODEX_TASK_TMP']);"
                 "(p/'scratch.txt').write_text('rebuildable');"
                 "h=pathlib.Path(sys.argv[1]);t=h.with_suffix('.tmp');"
                 "t.write_text(json.dumps([os.getpid(),str(p)]));t.replace(h);"
                 "time.sleep(12)", str(durable)],
                env=dict(os.environ, TMPDIR=dest),
            )
            try:
                deadline = time.monotonic() + 4
                while not durable.exists() and time.monotonic() < deadline:
                    time.sleep(0.02)
                self.assertTrue(durable.exists())
                child, scratch = json.loads(durable.read_text())
                wrapper.terminate()
                self.assertEqual(wrapper.wait(timeout=4), 128 + signal.SIGTERM)
                self.assertFalse(pathlib.Path(scratch).exists())
                self.assertTrue(durable.is_file())
                with self.assertRaises(ProcessLookupError):
                    os.kill(child, 0)
            finally:
                if wrapper.poll() is None:
                    wrapper.kill()
                    wrapper.wait(timeout=4)
                if child is not None:
                    try:
                        os.kill(child, signal.SIGKILL)
                    except ProcessLookupError:
                        pass


if __name__ == "__main__":
    unittest.main()
