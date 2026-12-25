# UE QA Kit

[![Checks](https://github.com/Hofafa/ue-qa-kit/actions/workflows/checks.yml/badge.svg)](https://github.com/Hofafa/ue-qa-kit/actions/workflows/checks.yml) · [Release notes](CHANGELOG.md) · [Contribute](CONTRIBUTING.md)

![Example report for the four synthetic frames bundled in the kit](demo.svg)

## Desktop quick start

From the extracted folder, run **python desktop.py** with Python 3.10+ and Tk. Click **Load demo** for a passing frame-time chart. Change the budget to 14 ms and click **Run check**. The p95 bar turns orange and the report flags the regression. Export the result as JSON or reproduce it in a terminal.

    python qa.py perf frames.csv --budget 14

Switch to **Mesh budgets** and set Max triangles to 10 for another intentional failure. For **Rig validation**, use the sample catalog and rules as supplied. File paths in the desktop app resolve relative to the kit directory. For executables, browse to a trusted local file and enter arguments as a JSON list, for example ["-V"] for Python. The desktop asks for confirmation before launching a build or play command.

## Command line

Five local quality checks for Unreal teams. Run them from a terminal or a private CI worker with Python 3.10+ and the standard library. The included examples are synthetic. No account or network service is required.

## Try it in one minute

    python qa.py rig sample.json rules.json
    python qa.py assets sample.json --max-triangles 100
    python qa.py perf frames.csv --budget 16.67
    python qa.py build -- python -V
    python -B -m unittest

Try lowering the triangle limit to 10. The sample cube exceeds that budget and the command exits with 1. Exit 0 means the configured checks passed. Exit 2 indicates invalid arguments, unreadable input or a launch failure. Reports use zero-based positions in input order. For example, asset[2] is the third entry including non-mesh assets.

## Registry checks

Run export_registry.py inside Unreal Editor with Python scripting enabled after asset discovery. It reads /Game and creates Saved/registry.private.json once. Archive the old file privately before refreshing. Tag availability depends on the engine version and import settings.

* **rig** takes the export and a rules file. Copy rules.json outside this checkout and replace sample keys with full package names. Specify expected pairs independently of current skeleton values. The check requires identical skeleton references and positive finite clip durations. It cannot judge retargeting or animation quality.
* **assets** checks all static meshes. Defaults are --max-triangles 100000, --max-materials 8, --min-lods 1 and --min-collision 0. Missing numeric tags fail even with a zero minimum. CollisionPrims measures simple primitive count. It cannot establish gameplay collision correctness.

## Frame timing

    python qa.py perf current.csv --column FrameTime --baseline previous.csv --tolerance 5

Supply clean UTF-8 CSV with a single header and one positive time in milliseconds per frame. The reader skips a repeated header and stops at [HasHeaderRowAtEnd]. Remove other metadata before analysis. Use the same hardware, scene and warmup for both runs. The report includes nearest-rank percentiles, maximum and count over budget. A p95 above the budget or more than 5 percent above baseline fails by default.

## Coordinate builds and smoke tests

    python qa.py build --resource editor --timeout 1200 -- MyBuildTool MyTarget
    python qa.py play --expect QA_READY --timeout 120 -- MyGame.exe -windowed

Replace placeholders with trusted local executables. Both wrappers reserve the same named slot by default using a file lock in the user temp directory. A conflicting run fails immediately. Only cooperating processes participate. Timeouts stop the direct child and may leave descendants running. Use a foreground executable that waits for work to finish.

The play target must support -abslog, log a line such as "LogTemp: QA_READY" for each repeated --expect value, and quit cleanly by itself. The wrapper adds unattended and no-splash flags, checks a fresh log for common errors and requires a log closure marker. It discards child output and the temporary log. For troubleshooting run the target privately.

Optional --capture C:/QA/frame.png before -- requests a startup HighResShot via ExecCmds. Use an existing directory, a new PNG name and a path without spaces. The check verifies size and signature only. Rendering must be enabled. Startup timing may produce a loading screen.

## Validation and privacy

See [validation limits](CHANGELOG.md) for engine coverage. The offline suite uses real child processes, a fake editor registry and simulated game logs. Editor export, game launch and startup screenshot are experimental. Validate them on a disposable project before using release gates.

Keep exports, rules, logs, screenshots and command lines private. The allowlist in .gitignore protects new files only. Never replace tracked examples with project data. Parser errors and CI command echoes may reveal arguments. Use synthetic reproductions for issues and include a regression test with changes.

MIT licensed. Independent community project.
