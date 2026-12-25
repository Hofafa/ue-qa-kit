import json
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from qa import lock


class Commands(unittest.TestCase):
    def invoke(self, expected, *args):
        p = subprocess.run([sys.executable, "-B", "qa.py", *args],
                           capture_output=True, text=True, timeout=15)
        self.assertEqual(p.returncode, expected, p.stdout + p.stderr)
        self.assertNotIn("HiddenLabel", p.stdout + p.stderr)
        return json.loads(p.stdout)

    def test_examples(self):
        self.invoke(0, "rig", "sample.json", "rules.json")
        self.invoke(0, "assets", "sample.json")
        self.invoke(0, "build", "--resource", "unit-build", "--", sys.executable, "-c", "print('HiddenLabel')")

    def test_budgets(self):
        for option, value in [("--max-triangles","11"), ("--max-materials","0"),
                              ("--min-lods","2"), ("--min-collision","2")]:
            self.invoke(1, "assets", "sample.json", option, value)

    def test_perf(self):
        self.assertEqual(self.invoke(0, "perf", "frames.csv")["p95"], 16)
        self.invoke(1, "perf", "frames.csv", "--budget", "15")
        with tempfile.TemporaryDirectory() as folder:
            csv = Path(folder, "HiddenLabel.csv")
            csv.write_text("FrameTime\n10\n")
            self.invoke(1, "perf", "frames.csv", "--baseline", csv)
            csv.write_text("FrameTime\nnan\n")
            self.invoke(2, "perf", csv)

    def test_profiler_footer(self):
        with tempfile.TemporaryDirectory() as folder:
            csv = Path(folder, "capture.csv")
            csv.write_text("FrameTime,Events\n12,A\n13,B\nFrameTime,Events\n[HasHeaderRowAtEnd],1,[commandline],HiddenLabel\n")
            self.assertEqual(self.invoke(0, "perf", csv)["frames"], 2)

    def test_build(self):
        self.invoke(1, "build", "--resource", "unit-build", "--", sys.executable, "-c", "exit(3)")
        self.invoke(1, "build", "--resource", "unit-build", "--timeout", "0.2", "--", sys.executable,
                    "-c", "import time; time.sleep(3)")

    def test_concurrency(self):
        command = ["build", "--resource", "TestSlot", "--", sys.executable, "-V"]
        with lock("testslot"):
            self.assertEqual(self.invoke(1, *command)["issues"], ["resource busy"])
        self.invoke(0, *command)

    def test_play(self):
        for code, text in [(0, "LogTemp: HiddenLabel\nLog file closed"),
                           (1, "LogTemp: HiddenLabel"),
                           (1, "Log file closed"),
                           (1, "LogTemp: HiddenLabel\nLogX: Error: bad\nLog file closed")]:
            script = ("import sys,pathlib; pathlib.Path(sys.argv[-1].split('=',1)[1])"
                      f".write_text({text!r})")
            self.invoke(code, "play", "--resource", "unit-play", "--expect", "HiddenLabel", "--", sys.executable,
                        "-c", script)

    def test_capture(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp, "frame.png")
            command = ["play", "--resource", "unit-play", "--expect", "Ready", "--capture", image, "--", sys.executable, "-V"]
            image.write_bytes(b"existing")
            self.invoke(2, *command)
            self.assertEqual(image.read_bytes(), b"existing")

    def test_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            sample = json.loads(Path("sample.json").read_text())["assets"]
            items = [SimpleNamespace(asset_class_path=SimpleNamespace(asset_name=r["type"]),
                                     package_name=k, get_tag_value=r.get)
                     for k, r in sample.items()]
            registry = SimpleNamespace(search_all_assets=lambda x: None,
                                       wait_for_completion=lambda: None,
                                       get_assets_by_path=lambda *a, **kw: items)
            fake = SimpleNamespace(AssetRegistryHelpers=SimpleNamespace(get_asset_registry=lambda: registry),
                                   Paths=SimpleNamespace(project_saved_dir=lambda: tmp,
                                                         convert_relative_path_to_full=str))
            with patch.dict(sys.modules, unreal=fake):
                runpy.run_path("export_registry.py")
                with self.assertRaises(FileExistsError):
                    runpy.run_path("export_registry.py")
            self.assertEqual(json.loads(Path(tmp, "registry.private.json").read_text())["assets"], sample)
