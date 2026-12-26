"""Offline integrity check of the local Phase III snapshot, supporting archived external backups."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

DEFAULT_BACKUP_ROOT = Path("../AAFLHT_CLEANUP_BACKUP_20261227")

RELOCATED_DOCS: dict[str, str] = {
    "SYSTEM_ARCHITECTURE.md": "docs/architecture/SYSTEM_ARCHITECTURE.md",
    "SOFTWARE_MAINTENANCE_WORKFLOW.md": "docs/architecture/SOFTWARE_MAINTENANCE_WORKFLOW.md",
    "LONG_HORIZON_MEMORY_AND_RECOVERY.md": "docs/architecture/LONG_HORIZON_MEMORY_AND_RECOVERY.md",
    "SECURITY_AND_SANDBOX_DESIGN.md": "docs/architecture/SECURITY_AND_SANDBOX_DESIGN.md",
    "IMPLEMENTATION_REFERENCE_MAP.md": "docs/architecture/IMPLEMENTATION_REFERENCE_MAP.md",
    "FRONTEND_COMPONENT_GUIDE.md": "docs/architecture/FRONTEND_COMPONENT_GUIDE.md",
    "BENCHMARK_METHODOLOGY.md": "docs/research/BENCHMARK_METHODOLOGY.md",
    "FINAL_RESEARCH_RESULTS.md": "docs/research/FINAL_RESEARCH_RESULTS.md",
    "RESEARCH_MANUSCRIPT_PHASE_III.md": "docs/research/RESEARCH_MANUSCRIPT_PHASE_III.md",
    "LIMITATIONS_AND_FUTURE_WORK.md": "docs/research/LIMITATIONS_AND_FUTURE_WORK.md",
    "FINAL_REQUIREMENT_TRACEABILITY.md": "docs/evaluation/FINAL_REQUIREMENT_TRACEABILITY.md",
    "FINAL_PHASE_III_ENGINEERING_AUDIT.md": "docs/evaluation/FINAL_PHASE_III_ENGINEERING_AUDIT.md",
    "VIVA_PREPARATION_GUIDE.md": "docs/evaluation/VIVA_PREPARATION_GUIDE.md",
}

# Post-freeze housekeeping files updated intentionally after the Phase III commit
POST_FREEZE_ALLOWED_UPDATES = {
    ".gitignore",
    "README.md",
    "FINAL_DEMONSTRATION_GUIDE.md",
    "scripts/check_phase3_archive.py",
}

# Reproducible build caches ignored by Git
REPRODUCIBLE_CACHES = {
    "frontend/tsconfig.tsbuildinfo",
}


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def resolve_candidate(name: str, expected: str, backup_root: Path) -> tuple[str | None, Path | None]:
    """Return (location_kind, matched_path) if expected SHA-256 matches in active, relocated, or archived store."""
    direct = Path(name)
    if direct.is_file() and sha(direct) == expected:
        return ("active", direct)

    relocated = RELOCATED_DOCS.get(name)
    if relocated:
        rel_path = Path(relocated)
        if rel_path.is_file() and sha(rel_path) == expected:
            return ("relocated", rel_path)

    archived = backup_root / "archived_items" / name
    if archived.is_file() and sha(archived) == expected:
        return ("archived", archived)

    pre_orig = backup_root / "pre_cleanup_originals" / name
    if pre_orig.is_file() and sha(pre_orig) == expected:
        return ("pre_cleanup_original", pre_orig)

    return (None, None)


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify Phase III historical manifest integrity.")
    parser.add_argument(
        "--backup-dir",
        type=Path,
        default=DEFAULT_BACKUP_ROOT,
        help="Path to external cleanup backup root containing archived_items/.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail even if post-freeze housekeeping files (README, .gitignore, guide, this script) changed.",
    )
    args = parser.parse_args()
    backup_root: Path = args.backup_dir

    base = Path("artifacts/phase3")
    result = json.loads((base / "final-manifest.json").read_bytes())

    counts = {"active": 0, "relocated": 0, "archived": 0, "pre_cleanup_original": 0}
    updated_housekeeping: list[str] = []
    failures: list[str] = []

    for name, expected in result["sha256"].items():
        path = Path(name)
        if path.is_absolute() or ".." in path.parts:
            raise ValueError("Manifest paths must be relative")
        kind, _ = resolve_candidate(name, expected, backup_root)
        if kind is not None:
            counts[kind] += 1
        elif not args.strict and name in POST_FREEZE_ALLOWED_UPDATES and path.is_file():
            updated_housekeeping.append(name)
        elif not args.strict and name in REPRODUCIBLE_CACHES:
            updated_housekeeping.append(f"{name} (reproducible cache)")
        else:
            failures.append(name)

    if failures:
        raise SystemExit("Missing or changed files:\n" + "\n".join(failures))

    zip_candidates = [
        base / "before.zip",
        backup_root / "archived_items" / "artifacts" / "phase3" / "before.zip",
    ]
    zip_path = next((p for p in zip_candidates if p.is_file()), None)
    if zip_path is None:
        raise SystemExit(
            f"Missing baseline archive before.zip in active repo or backup ({backup_root})"
        )
    with ZipFile(zip_path) as archive:
        if archive.testzip() is not None:
            raise SystemExit(f"Unreadable baseline archive: {zip_path}")

    matched_total = sum(counts.values())
    print(f"Verified manifest entries: {matched_total}/{len(result['sha256'])}")
    print(
        f"  active={counts['active']}  relocated={counts['relocated']}  "
        f"archived={counts['archived']}  pre_cleanup_original={counts['pre_cleanup_original']}"
    )
    if updated_housekeeping:
        print(f"  post_freeze_updated_docs_or_config={len(updated_housekeeping)} ({', '.join(updated_housekeeping)})")
    print(f"Baseline archive verified: {zip_path}")
    print("Baseline historical records preserved:", result["historical_matched"])
    print("This compares local bytes with a local inventory. It does not authenticate the author.")


if __name__ == "__main__":
    main()
