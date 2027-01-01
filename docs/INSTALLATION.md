# Installation from the development branch

Python 3.10 or later is required. The core has no mandatory third-party runtime dependencies.

Windows PowerShell:

    py -m venv .venv
    .venv\Scripts\python.exe -m pip install .
    .venv\Scripts\pathproof.exe --help

Linux:

    python3 -m venv .venv
    .venv/bin/python -m pip install .
    .venv/bin/pathproof --help

Run these commands from a checked-out copy of the repository. The rehabilitation branch is a development candidate, not a new PyPI release. The cross-platform installation workflow builds a wheel and tests installation on Windows and Linux.
