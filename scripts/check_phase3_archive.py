"""Offline integrity check of the local Phase III snapshot, without importing trial code."""
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    base = Path("artifacts/phase3")
    result = json.loads((base / "final-manifest.json").read_bytes())
    failures = []
    for name, expected in result["sha256"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Manifest paths must be relative")
        if not path.is_file() or sha(path) != expected:
            failures.append(name)
    if failures:
        raise SystemExit("Missing or changed files:\n" + "\n".join(failures))
    with ZipFile(base / "before.zip") as archive:
        if archive.testzip() is not None:
            raise SystemExit("Unreadable baseline archive")
    print("Matching files", len(result["sha256"]))
    print("Baseline historical records preserved", result["historical_matched"])
    print("This compares local bytes with a local inventory. It does not authenticate the author.")


if __name__ == "__main__":
    main()
