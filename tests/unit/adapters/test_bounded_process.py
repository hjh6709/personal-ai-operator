import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from pao.adapters.shell.bounded_process import BoundedProcessRunner
from pao.domain.process import ProcessLimits


class BoundedProcessRunnerTest(unittest.TestCase):
    def test_explicit_argv_runs_in_trusted_root_with_isolated_environment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            script = (
                "import json,os; print(json.dumps({"
                "'home':os.environ.get('HOME'),"
                "'api':os.environ.get('SECRET_API_KEY'),"
                "'token':os.environ.get('ACCESS_TOKEN'),"
                "'password':os.environ.get('DB_PASSWORD'),"
                "'aws':os.environ.get('AWS_SECRET_ACCESS_KEY'),"
                "'git':os.environ.get('GIT_ASKPASS'),"
                "'ssh':os.environ.get('SSH_AUTH_SOCK')}))"
            )
            with patch.dict(
                os.environ,
                {
                    "SECRET_API_KEY": "secret",
                    "ACCESS_TOKEN": "token",
                    "DB_PASSWORD": "password",
                    "AWS_SECRET_ACCESS_KEY": "cloud",
                    "GIT_ASKPASS": "helper",
                    "SSH_AUTH_SOCK": "socket",
                },
            ):
                result = BoundedProcessRunner(root).run(
                    ("python3", "-c", script),
                    root,
                    {},
                    ProcessLimits(2.0, 4096),
                )
            observed = json.loads(result.stdout)

        self.assertEqual(0, result.exit_code)
        self.assertFalse(result.timed_out)
        self.assertTrue(result.argv)
        self.assertEqual(str(root), result.cwd)
        self.assertNotEqual(os.environ.get("HOME"), observed["home"])
        self.assertTrue(all(observed[key] is None for key in observed if key != "home"))

    def test_cwd_outside_trusted_root_and_empty_argv_are_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            runner = BoundedProcessRunner(root / "trusted")

            with self.assertRaises(ValueError):
                runner.run((), root, {}, ProcessLimits(1.0, 1024))
            with self.assertRaises(PermissionError):
                runner.run(("python3", "--version"), root, {}, ProcessLimits(1.0, 1024))

    def test_timeout_terminates_managed_process_group(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            marker = root / "descendant-marker"
            script = (
                "import subprocess,time; "
                f"subprocess.Popen(['python3','-c',\"import time,pathlib;time.sleep(0.4);pathlib.Path({str(marker)!r}).write_text('escaped')\"]); "
                "time.sleep(5)"
            )
            result = BoundedProcessRunner(root).run(
                ("python3", "-c", script),
                root,
                {},
                ProcessLimits(0.1, 4096),
            )
            time.sleep(0.5)
            marker_exists = marker.exists()

        self.assertTrue(result.timed_out)
        self.assertIsNone(result.exit_code)
        self.assertTrue(result.descendants_terminated)
        self.assertFalse(marker_exists)

    def test_combined_output_is_bounded_and_truncation_is_explicit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            result = BoundedProcessRunner(root).run(
                ("python3", "-c", "import sys;print('a'*80);print('b'*80,file=sys.stderr)"),
                root,
                {},
                ProcessLimits(2.0, 64),
            )

        self.assertTrue(result.output_truncated)
        self.assertLessEqual(len(result.stdout.encode()) + len(result.stderr.encode()), 64)

    def test_output_overflow_terminates_process_group_before_descendant_effect(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            marker = root / "overflow-descendant-marker"
            child = (
                "import time,pathlib;"
                "time.sleep(0.5);"
                f"pathlib.Path({str(marker)!r}).write_text('escaped')"
            )
            script = (
                "import os,subprocess,time;"
                f"subprocess.Popen(['python3','-c',{child!r}]);"
                "os.write(1,b'x'*(1024*1024));"
                "time.sleep(5)"
            )

            result = BoundedProcessRunner(root).run(
                ("python3", "-c", script),
                root,
                {},
                ProcessLimits(2.0, 1024),
            )
            time.sleep(0.6)
            marker_exists = marker.exists()

        self.assertFalse(result.timed_out)
        self.assertTrue(result.output_truncated)
        self.assertTrue(result.descendants_terminated)
        self.assertIsNone(result.exit_code)
        self.assertLessEqual(
            len(result.stdout.encode()) + len(result.stderr.encode()),
            1024,
        )
        self.assertFalse(marker_exists)


if __name__ == "__main__":
    unittest.main()
