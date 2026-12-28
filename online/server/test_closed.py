"""Ctrl+C reaches the caller of the closed box, but no process inside."""
from pathlib import Path
import select
import signal
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest


@unittest.skipUnless(sys.platform == "linux", "needs Linux")
class Closed(unittest.TestCase):
    def test_the_box_ends_before_its_caller(self):
        with TemporaryDirectory() as work:
            command = [sys.executable, "-B", Path(__file__).with_name("closed.py"), "--work", work,
                       "--", "/bin/sh", "-c", "echo ready; exec sleep 30"]
            with subprocess.Popen(command, stdout=subprocess.PIPE) as box:
                self.assertEqual(box.stdout.readline(), b"ready\n")
                box.send_signal(signal.SIGINT)
                self.assertEqual(box.wait(), 130)
                # The output ends with the last process that could write.
                self.assertTrue(select.select([box.stdout], [], [], 0)[0])


if __name__ == "__main__":
    unittest.main()
