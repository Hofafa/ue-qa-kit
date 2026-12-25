# 1.0.0

First desktop and CLI release. Run mesh budgets, skeleton checks and frame timing analysis offline. Launch a local command with a cooperative build lock or verify smoke-test checkpoints in a fresh log.

- Interactive timing demo, percentile chart, baseline comparison and JSON export
- CSV support for repeated headers and the HasHeaderRowAtEnd footer
- CI matrix for Python 3.10 and 3.13 on Windows and Ubuntu
- 18 automated tests plus a five-view desktop smoke test on Windows

The Unreal adapter and screenshot path remain experimental. A UE 5.9 commandlet started under the build lock but fixture setup failed during skeletal mesh discovery. Full editor validation is pending. No engine content is included.
