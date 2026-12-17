"""FT integration tests. Run under env.sh after build.sh."""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = (ROOT / "work/f-threads-build/current").resolve()
sys.path.insert(0, str(BUILD))
from geometry import validate


def read(path):
    return json.loads(path.read_text())


class Threads(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.tmp = Path(folder.name)
        self.src = ROOT / "data/train/set_000359.json"
        self.out = self.tmp / "run"

    def test_crash_preserves_valid_layout(self):
        # The old worker executable is gone. Fail the real geometry service
        # immediately after it writes a checked, nonempty checkpoint.
        script = self.tmp / "schedule_geometry.py"
        script.write_text(f"""import sys
sys.path.insert(0,{str(BUILD)!r})
import schedule_geometry as service
original = service.Geometry.receive
def crash(self, request):
    response=original(self,request)
    if self.score["n"]:
        raise RuntimeError("test checkpoint recovery")
    return response
service.Geometry.receive=crash
service.main()
""")
        r = subprocess.run(
            [
                BUILD / "sparrow/target/release/ft",
                self.src,
                self.out,
                "--root",
                self.tmp,
                "--workers",
                "1",
                "--hard",
                "7",
            ],
            cwd=self.tmp,
            capture_output=True,
            check=False,
            timeout=8,
        )
        self.assertNotEqual(r.returncode, 0)
        self.assertIn(b"test checkpoint recovery", r.stderr)
        self.assertEqual(read(self.out / "fallback.json")["reason"], "crash")
        score = validate(read(self.src), read(self.out / "result.json"))
        self.assertGreater(score["n"], 0)
        self.assertTrue((self.out / f"best-{score['n']}.json").exists())

    @unittest.skipIf(len(os.sched_getaffinity(0)) < 3, "requires three logical CPUs")
    def test_parallel_search(self):
        subprocess.run(
            [
                ROOT / "run-f-threads.sh",
                self.src,
                self.out,
                "--workers",
                "3",
                "--seed",
                "2026",
                "--soft",
                "6",
                "--hard",
                "10",
            ],
            check=True,
            cwd=self.tmp,
            timeout=11,
        )
        info = read(self.out / "metrics.json")
        score = validate(read(self.src), read(self.out / "result.json"))
        self.assertEqual(info["n"], score["n"])
        self.assertGreater(score["n"], 0)
        self.assertFalse(info["rejected"])
        jobs = [read(self.out / f"job-{i}/thread.json") for i in (1, 2, 3)]
        self.assertEqual(len({r["pid"] for r in jobs}), 1)
        self.assertEqual(len({r["tid"] for r in jobs}), 3)
        self.assertLess(max(r["start_s"] for r in jobs), min(r["end_s"] for r in jobs))
        for j in jobs:
            self.assertIsNone(j["error"])
            self.assertGreater(j["cpu_s"], 0)


if __name__ == "__main__":
    unittest.main()
