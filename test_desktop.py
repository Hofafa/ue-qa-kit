import sys
import time
import unittest
from unittest.mock import patch

from desktop import App, arguments


class DesktopTests(unittest.TestCase):
    def test_baseline_optional(self):
        args = arguments("perf", ["demo.csv", "ms", "17", "", "2"])
        self.assertNotIn("--baseline", args)
        self.assertEqual(args[-2:], ["--tolerance", "2"])

    def test_separate_arguments(self):
        args = arguments("build", ["10", "worker", sys.executable, '["a b", "c"]'])
        self.assertEqual(args[-3:], [sys.executable, "a b", "c"])

    def test_reject_invalid_array(self):
        for value in ("{}", "bad", "[1]"):
            with self.assertRaises(ValueError):
                arguments("build", ["20", "worker", sys.executable, value])


def smoke():
    app = App()
    try:
        for mode in ("assets", "rig", "perf", "build", "play"):
            app.select(mode)
            app.update()
            assert app.go.winfo_ismapped()
            if mode in ("build", "play"):
                app.inputs[-3].set("desktop-smoke")
                app.inputs[-2].set(sys.executable)
                app.inputs[-1].set('["-V"]')
            with patch("desktop.messagebox.askokcancel", return_value=True):
                app.start()
            deadline = time.monotonic() + 15
            while app.busy and time.monotonic() < deadline:
                app.update()
                time.sleep(.02)
            assert not app.busy and "issues" in app.report, mode
            assert bool(app.report["issues"]) == (mode == "play"), mode
            print(mode, "OK")
    finally:
        app.destroy()


if __name__ == "__main__":
    if "--smoke" in sys.argv:
        smoke()
    else:
        unittest.main()
