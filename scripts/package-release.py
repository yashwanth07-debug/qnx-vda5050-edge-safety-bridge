#!/usr/bin/env python3
"""Package the repository into a distributable zip and rebuild FILE_MANIFEST.txt.

Only regular files are packaged. Caches, VCS data, virtual environments, build
outputs and binaries are excluded. Evidence .txt logs are path-sanitised so that
machine-local directories are not published.
"""
from pathlib import Path
import argparse, hashlib, re, shutil, tempfile, zipfile

ROOT = Path(__file__).resolve().parents[1]
NAME = "qnx-vda5050-edge-safety-bridge"
ARCHIVE = NAME + "-release.zip"
EXCLUDE_DIRS = {"__pycache__", ".git", "node_modules", ".venv", "venv", "release", "build", "dist"}
EXCLUDE_SUFFIXES = {".pyc", ".o", ".so", ".zip", ".deb", ".tar", ".gz"}
EXCLUDE_NAMES = {"bridge-linux", "bridge-qnx", "core", ".env", "FILE_MANIFEST.txt"}


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def included(path: Path) -> bool:
    return (
        path.is_file()
        and not path.is_symlink()
        and not any(part in EXCLUDE_DIRS for part in path.parts)
        and path.suffix not in EXCLUDE_SUFFIXES
        and path.name not in EXCLUDE_NAMES
        and not path.name.startswith("core.")
    )


def sanitize(text: str) -> str:
    """Replace machine-local path prefixes; keep the actual test messages."""
    text = re.sub(r"/workspace/scratch/[^/\s]+/[^/\s]+/[^/\s]+/project", "<project>", text)
    text = re.sub(r"/workspace/scratch/[^/\s]+/[^/\s]+/[^/\s]+/[^/\s]+", "<work>", text)
    text = re.sub(r"/tmp/qnx-(?:release-check|final-check)[^/\s]*/qnx-vda5050-edge-safety-bridge", "<extracted-project>", text)
    return text


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output-dir", type=Path, default=ROOT / "release")
    args = parser.parse_args()
    out = args.output_dir.resolve()
    out.mkdir(parents=True, exist_ok=True)
    dest = out / ARCHIVE

    with tempfile.TemporaryDirectory(prefix="qnx-package-") as td:
        base = Path(td) / NAME
        base.mkdir()
        for src in sorted(ROOT.rglob("*")):
            if src.relative_to(ROOT).parts and src.relative_to(ROOT).parts[0] == "release":
                continue
            if not included(src):
                continue
            rel = src.relative_to(ROOT)
            dst = base / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            if src.suffix == ".txt" and "evidence" in rel.parts:
                dst.write_text(sanitize(src.read_text(encoding="utf-8")))
            else:
                shutil.copy2(src, dst)
        files = sorted(p for p in base.rglob("*") if p.is_file())
        (base / "FILE_MANIFEST.txt").write_text(
            "".join(f"{digest(p)}  {p.relative_to(base).as_posix()}\n" for p in files)
        )
        with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED, compresslevel=8) as z:
            for p in sorted(base.rglob("*")):
                if p.is_file():
                    z.write(p, Path(NAME) / p.relative_to(base))
        with zipfile.ZipFile(dest) as z:
            assert z.testzip() is None
            count = len(z.namelist())

    (out / "SHA256SUMS.txt").write_text(f"{digest(dest)}  {dest.name}\n")
    print(f"{count} files, {dest.stat().st_size} bytes, SHA-256 {digest(dest)}")


if __name__ == "__main__":
    main()
