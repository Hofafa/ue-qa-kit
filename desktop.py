"""UE QA Kit desktop. All checks run through the public CLI."""
import json
from pathlib import Path
import subprocess
import sys
import tkinter as tk
from tkinter import filedialog, messagebox

ROOT = Path(__file__).resolve().parent
BG, PANEL, EDGE = "#0e1520", "#172331", "#304259"
WHITE, MUTED, GREEN, RED = "#edf4fc", "#a4b8cd", "#67e4c4", "#ff947c"
MODES = {
    "perf": ("Frame timing", "Compare frame times in milliseconds against a budget or baseline.",
             [("CSV file", "frames.csv", ""), ("Column", "FrameTime", "--column"),
              ("Budget (ms)", "16.67", "--budget"), ("Baseline file", "", "--baseline"),
              ("Tolerance (%)", "5", "--tolerance")]),
    "assets": ("Mesh budgets", "Check static meshes in an Asset Registry export.",
               [("Registry file", "sample.json", ""), ("Max triangles", "100000", "--max-triangles"),
                ("Max materials", "8", "--max-materials"), ("Min LODs", "1", "--min-lods"),
                ("Min collision primitives", "0", "--min-collision")]),
    "rig": ("Rig validation", "Match skeleton references and check animation durations.",
            [("Registry file", "sample.json", ""), ("Rules file", "rules.json", "")]),
    "play": ("Smoke test", "Run a trusted local target that logs a checkpoint and exits.",
             [("Checkpoint", "QA_READY", "--expect"), ("Timeout (s)", "120", "--timeout"),
              ("Resource", "editor", "--resource"), ("Executable file", "", "--"),
              ("Arguments (JSON array)", "[]", None)]),
    "build": ("Build lock", "Run a trusted command in an exclusive local slot.",
              [("Timeout (s)", "600", "--timeout"), ("Resource", "editor", "--resource"),
               ("Executable file", "", "--"), ("Arguments (JSON array)", "[]", None)])
}


def arguments(mode, values):
    result = [mode]
    for (name, _, flag), value in zip(MODES[mode][2], values):
        if not value.strip():
            if flag == "--baseline":
                continue
            raise ValueError
        if flag is None:
            extra = json.loads(value)
            if not isinstance(extra, list) or not all(isinstance(s, str) for s in extra):
                raise ValueError
            result.extend(extra)
        else:
            if flag:
                result.append(flag)
            if flag == "--" and not Path(value).is_file():
                raise ValueError
            result.append(value)
    return result


def label(parent, text, size=10, color=WHITE, bold=False):
    return tk.Label(parent, text=text, bg=parent["bg"], fg=color,
                    font=("Segoe UI", size, "bold" if bold else "normal"), anchor="w")


def button(parent, text, action, primary=False):
    return tk.Button(parent, text=text, command=action, bg=GREEN if primary else EDGE,
                     fg=BG if primary else WHITE, font=("Segoe UI", 10, "bold"),
                     activebackground=WHITE, activeforeground=BG, padx=14, pady=8,
                     cursor="hand2", relief="flat", borderwidth=0)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("UE QA Kit   /   1.0")
        self.configure(bg=BG)
        self.geometry("1080x670")
        self.minsize(1000, 620)
        self.busy = False
        self.cache = {}
        self.mode = None
        self.report = None
        nav = tk.Frame(self, bg=PANEL, padx=16, pady=25)
        nav.pack(side="left", fill="y")
        label(nav, "UE QA KIT", 18, GREEN, True).pack(anchor="w")
        label(nav, "LOCAL   /   1.0.0", 9, MUTED).pack(anchor="w", pady=(0, 45))
        self.buttons = {}
        for key, (title, _, _) in MODES.items():
            b = button(nav, title, lambda k=key: self.select(k))
            b.configure(width=16, anchor="w")
            b.pack(fill="x", pady=3)
            self.buttons[key] = b
        button(nav, "Load demo", self.demo).pack(side="bottom", fill="x")
        self.body = tk.Frame(self, bg=BG, padx=28, pady=24)
        self.body.pack(fill="both", expand=True)
        self.protocol("WM_DELETE_WINDOW", self.close)
        self.select("perf")

    def close(self):
        if not self.busy or messagebox.askyesno("Check running", "Close and let the job finish in the background?"):
            self.destroy()

    def demo(self):
        if not self.busy:
            self.mode = None
            self.cache.pop("perf", None)
            self.select("perf")
            self.start()

    def select(self, key):
        if self.busy:
            return
        if self.mode:
            self.cache[self.mode] = [v.get() for v in self.inputs]
        self.mode = key
        self.report = None
        for child in self.body.winfo_children():
            child.destroy()
        for k, b in self.buttons.items():
            b.configure(bg=EDGE if k == key else PANEL, fg=GREEN if k == key else MUTED)
        title, note, fields = MODES[key]
        label(self.body, title, 23, WHITE, True).pack(anchor="w")
        label(self.body, note, 11, MUTED).pack(anchor="w", pady=(4, 24))
        form = tk.Frame(self.body, bg=BG)
        form.pack(side="left", fill="both", expand=True, padx=(0, 20))
        self.inputs = []
        defaults = self.cache.get(key, [item[1] for item in fields])
        for (name, _, _), value in zip(fields, defaults):
            label(form, name, 10, MUTED, True).pack(anchor="w")
            line = tk.Frame(form, bg=PANEL)
            line.pack(fill="x", pady=(4, 12))
            var = tk.StringVar(value=value)
            self.inputs.append(var)
            if name.endswith("file"):
                button(line, "...", lambda v=var: self.browse(v)).pack(side="right")
            entry = tk.Entry(line, textvariable=var, font=("Consolas", 11), width=20,
                             bg=PANEL, fg=WHITE, insertbackground=GREEN, relief="flat")
            entry.pack(fill="x", expand=True, padx=9, ipady=8)
        self.go = button(form, "Run check", self.start, True)
        self.go.pack(fill="x", pady=8)
        panel = tk.Frame(self.body, bg=PANEL, padx=20, pady=18, width=370)
        panel.pack(side="right", fill="both")
        panel.pack_propagate(False)
        label(panel, "LAST RUN", 9, MUTED, True).pack(anchor="w")
        self.status = label(panel, "Ready", 19, GREEN, True)
        self.status.pack(anchor="w", pady=6)
        self.save = button(panel, "Export JSON", self.export)
        self.save.pack(side="bottom", fill="x")
        self.save.configure(state="disabled")
        self.chart = tk.Canvas(panel, bg=PANEL, height=145, highlightthickness=0)
        self.chart.pack(fill="x")
        self.details = tk.Text(panel, bg=PANEL, fg=WHITE, font=("Consolas", 10),
                               relief="flat", wrap="word", state="disabled")
        self.details.pack(fill="both", expand=True, pady=8)

    def browse(self, var):
        path = filedialog.askopenfilename()
        if path:
            var.set(path)

    def export(self):
        path = filedialog.asksaveasfilename(defaultextension=".json", initialfile="report.private.json")
        if path:
            try:
                Path(path).write_text(json.dumps(self.report, indent=2), encoding="utf-8")
            except OSError:
                messagebox.showerror("Export failed", "Choose a writable location.")

    def start(self):
        if self.busy:
            return
        try:
            args = arguments(self.mode, [v.get() for v in self.inputs])
            self.budget = float(self.inputs[2].get()) if self.mode == "perf" else None
            if self.mode in ("play", "build") and not messagebox.askokcancel(
                    "Run local executable?", subprocess.list2cmdline(args[args.index("--")+1:])):
                return
            self.proc = subprocess.Popen([sys.executable, "-B", str(ROOT / "qa.py"), *args],
                                         cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                         creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        except (ValueError, OSError):
            self.show({"error": "Check required fields, executable path and JSON arguments."})
            return
        self.busy = True
        self.go.configure(state="disabled")
        self.save.configure(state="disabled")
        self.status.configure(text="Running...", fg=MUTED)
        import threading
        self.worker = threading.Thread(target=self.collect, daemon=True)
        self.worker.start()
        self.after(80, self.poll)

    def collect(self):
        self.raw = self.proc.communicate()[0]

    def poll(self):
        if self.worker.is_alive():
            self.after(80, self.poll)
            return
        self.busy = False
        self.go.configure(state="normal")
        try:
            result = json.loads(self.raw)
        except ValueError:
            result = {"error": "Check command options and numeric limits."}
        self.show(result)

    def show(self, report):
        self.report = report
        self.save.configure(state="normal")
        errors = report.get("issues", []) or ([report["error"]] if "error" in report else [])
        self.status.configure(text="Needs attention" if errors else "Passed", fg=RED if errors else GREEN)
        c = self.chart
        c.delete("all")
        if "p95" in report:
            scale = max(self.budget, report["worst"])
            for i, key in enumerate(("p50", "p95", "p99", "worst")):
                y = 18 + i * 31
                value = report[key]
                c.create_text(0, y, text=key.upper(), anchor="w", fill=MUTED)
                c.create_rectangle(57, y-5, 57+175*value/scale, y+5, width=0,
                                   fill=GREEN if value <= self.budget else RED)
                c.create_text(325, y, text=f"{value:.2f} ms", anchor="e", fill=WHITE)
            x = 57 + 175*self.budget/scale
            c.create_line(x, 6, x, 125, fill=WHITE, dash=(3, 4))
        else:
            c.configure(height=1)
        lines = [f"{k.replace('_', ' '):<18} {v}" for k, v in report.items()
                 if k not in ("p50", "p95", "p99", "worst", "issues", "error")]
        lines += [f"{len(errors)} issue(s)", ""] + errors[:200]
        if len(errors) > 200:
            lines.append("Export for all issues.")
        self.details.configure(state="normal")
        self.details.delete("1.0", "end")
        self.details.insert("end", "\n".join(lines))
        self.details.configure(state="disabled")


if __name__ == "__main__":
    App().mainloop()
