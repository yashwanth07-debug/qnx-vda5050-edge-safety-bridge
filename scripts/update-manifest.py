#!/usr/bin/env python3
"""Rebuild FILE_MANIFEST.txt with SHA-256 hashes for every committed file.

Run from anywhere:  python3 scripts/update-manifest.py
The manifest excludes itself, VCS/cache directories and build outputs so that it
stays stable across local builds.
"""
from pathlib import Path
import hashlib

ROOT = Path(__file__).resolve().parents[1]
EXCLUDE_DIRS = {".git", "__pycache__", "node_modules", ".venv", "venv", "release", "build", "dist", ".pytest_cache"}
EXCLUDE_NAMES = {"FILE_MANIFEST.txt", "bridge-linux", "bridge-qnx", ".env", ".DS_Store"}
EXCLUDE_SUFFIXES = {".pyc", ".pyo", ".o", ".so", ".zip"}


def included(path: Path) -> bool:
    if not path.is_file() or path.is_symlink():
        return False
    if any(part in EXCLUDE_DIRS for part in path.parts):
        return False
    if path.name in EXCLUDE_NAMES or path.suffix in EXCLUDE_SUFFIXES:
        return False
    return not path.name.startswith("core.")


def main():
    entries = []
    for path in sorted(ROOT.rglob("*")):
        if not included(path):
            continue
        rel = path.relative_to(ROOT).as_posix()
        entries.append(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {rel}")
    (ROOT / "FILE_MANIFEST.txt").write_text("\n".join(entries) + "\n")
    print(f"FILE_MANIFEST.txt: {len(entries)} files")


if __name__ == "__main__":
    main()
