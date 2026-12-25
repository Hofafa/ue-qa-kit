"""Local quality gates for Unreal projects."""
import argparse
import contextlib
import csv
import hashlib
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from rigcheck import check


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))


def audit(rows, limits):
    issues = []
    count = 0
    for i, row in enumerate(rows.values()):
        if row["type"] != "StaticMesh":
            continue
        count += 1
        for key, bound in limits.items():
            value = str(row.get(key))
            if not value.isdecimal():
                issues.append(f"asset[{i}] missing or invalid {key}")
            elif (int(value) > bound if key in ("Triangles", "Materials")
                  else int(value) < bound):
                issues.append(f"asset[{i}] outside budget for {key}")
    if not count:
        issues.append("no static meshes")
    return {"checked": count, "issues": issues}


def stats(path, column, budget):
    frames = []
    with open(path, encoding="utf-8-sig", newline="") as src:
        reader = csv.reader(src)
        header = next(reader, [])
        if header.count(column) != 1:
            raise ValueError
        index = header.index(column)
        for row in reader:
            if not row:
                continue
            if row[0].lower() == "[hasheaderrowatend]":
                break
            if row[0] == header[0] and column in row and frames:
                if row.index(column) != index:
                    raise ValueError
                continue
            if len(row) <= index:
                raise ValueError
            ms = float(row[index])
            if not math.isfinite(ms) or ms <= 0:
                raise ValueError
            frames.append(ms)
    if not frames:
        raise ValueError
    frames.sort()
    result = {f"p{p}": frames[math.ceil(len(frames)*p/100)-1] for p in (50, 95, 99)}
    result.update(frames=len(frames), worst=frames[-1],
                  over_budget=sum(x > budget for x in frames))
    return result


@contextlib.contextmanager
def lock(resource):
    key = hashlib.sha256(resource.casefold().encode()).hexdigest()
    with (Path(tempfile.gettempdir()) / ("ueqa-" + key)).open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            raise BlockingIOError from exc
        yield


def run(args):
    if not args.command or args.command[0] != "--" or len(args.command) < 2:
        raise ValueError
    with lock(args.resource), tempfile.TemporaryDirectory() as tmp:
        log = Path(tmp, "run.log")
        command = args.command[1:]
        if args.mode == "play":
            if args.capture:
                if (args.capture.exists() or args.capture.suffix.lower() != ".png"
                        or not re.fullmatch(r"[a-zA-Z0-9_./:\\-]+", str(args.capture.resolve()))):
                    raise ValueError
                command.append("-ExecCmds=HighResShot 1 filename=" + str(Path(args.capture).resolve()))
            command += ["-unattended", "-nosplash", "-abslog=" + str(log)]
        code = subprocess.run(command, timeout=args.timeout, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL).returncode
        errors = ["process failed"] if code else []
        if args.mode == "play":
            if args.capture:
                image = Path(args.capture)
                if not image.is_file() or image.stat().st_size < 32:
                    errors.append("missing screenshot")
                else:
                    with image.open("rb") as png:
                        if png.read(8) != bytes.fromhex("89504e470d0a1a0a"):
                            errors.append("invalid PNG signature")
            text = log.read_text(encoding="utf-8-sig", errors="replace") if log.exists() else ""
            if re.search(r":\s*Error:|Fatal error|Assertion failed|Unhandled Exception", text, re.I):
                errors.append("engine error")
            lines = [line for line in text.splitlines() if "Log" in line and "Command Line:" not in line]
            for i, marker in enumerate(args.expect):
                if not marker.strip():
                    raise ValueError
                if not any(line.rstrip().endswith(": " + marker) for line in lines):
                    errors.append(f"missing checkpoint[{i}]")
            if "Log file closed" not in text:
                errors.append("incomplete log")
        return {"issues": errors, "exit": code}


def positive(value):
    number = float(value)
    if not math.isfinite(number) or number <= 0:
        raise argparse.ArgumentTypeError("expected positive value")
    return number


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_subparsers(dest="mode", required=True)
    rig = modes.add_parser("rig")
    rig.add_argument("catalog")
    rig.add_argument("rules")
    assets = modes.add_parser("assets")
    assets.add_argument("catalog")
    assets.add_argument("--max-triangles", type=int, default=100000)
    assets.add_argument("--max-materials", type=int, default=8)
    assets.add_argument("--min-lods", type=int, default=1)
    assets.add_argument("--min-collision", type=int, default=0)
    perf = modes.add_parser("perf")
    perf.add_argument("csv")
    perf.add_argument("--column", default="FrameTime")
    perf.add_argument("--budget", type=positive, default=16.67)
    perf.add_argument("--baseline")
    perf.add_argument("--tolerance", type=positive, default=5)
    for name in ("play", "build"):
        cmd = modes.add_parser(name)
        cmd.add_argument("--resource", default="editor")
        cmd.add_argument("--timeout", type=positive, default=600)
        if name == "play":
            cmd.add_argument("--capture", type=Path)
            cmd.add_argument("--expect", action="append", required=True)
        cmd.add_argument("command", nargs=argparse.REMAINDER)
    a = parser.parse_args()
    if a.mode == "rig":
        return {"issues": check(read(a.catalog)["assets"], read(a.rules))}
    if a.mode == "assets":
        limits = dict(Triangles=a.max_triangles, Materials=a.max_materials,
                      LODs=a.min_lods, CollisionPrims=a.min_collision)
        if min(limits.values()) < 0:
            raise ValueError
        return audit(read(a.catalog)["assets"], limits)
    if a.mode == "perf":
        result = stats(a.csv, a.column, a.budget)
        result["issues"] = ["p95 exceeds budget"] if result["p95"] > a.budget else []
        if a.baseline:
            base = stats(a.baseline, a.column, a.budget)["p95"]
            result["baseline_p95"] = base
            if result["p95"] > base * (1 + a.tolerance/100):
                result["issues"].append("p95 regression")
        return result
    return run(a)


if __name__ == "__main__":
    try:
        report = main()
    except BlockingIOError:
        report = {"issues": ["resource busy"]}
    except subprocess.TimeoutExpired:
        report = {"issues": ["timeout"]}
    except (OSError, ValueError, TypeError, KeyError, AttributeError, csv.Error, OverflowError):
        print('{"error":"Check input format, files and executable"}')
        sys.exit(2)
    print(json.dumps(report))
    sys.exit(int(bool(report["issues"])))
