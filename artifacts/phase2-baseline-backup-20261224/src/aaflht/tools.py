"""
Constrained Workspace Tools for AAFLHT (Phase 3).

Why this module exists:
-----------------------
To satisfy Section 6 (Safety and Engineering Constraints) and Phase 3 requirements:
  1. Strict Workspace Sandboxing: Every file operation resolves paths through
     `resolve_workspace_path()`, which uses `Path.resolve().is_relative_to(...)`
     to block path traversal (`../`), absolute paths, drive letters, and symlink
     escapes outside `workspace_dir`.
  2. Validated Tool Arguments: Every tool validates its arguments using Pydantic v2
     schemas before touching the filesystem.
  3. Reusable CSV & JSON Operations: Provides deterministic tools for workspace
     listing, CSV schema/sample inspection (`inspect_csv_file`), monthly revenue
     aggregation (`aggregate_csv_by_month`), JSON creation (`write_json_file`),
     text reading/writing, and SHA-256 hashing.
  4. No Arbitrary Execution: Neither shell commands nor LLM-generated Python code
     (`exec` / `eval`) can be executed.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
from decimal import Decimal, InvalidOperation
from datetime import date
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, ConfigDict, Field, ValidationError


class WorkspaceToolError(Exception):
    """Base exception for workspace tool execution errors."""


class WorkspaceSecurityError(WorkspaceToolError):
    """Raised when a tool call attempts to access a path outside `workspace_dir`."""


class UnknownToolError(WorkspaceToolError):
    """Raised when the Executor requests a tool name that is not in the allowlist."""


class ToolArgumentValidationError(WorkspaceToolError):
    """Raised when tool arguments fail Pydantic schema validation."""


MAX_READ_BYTES = 1_048_576  # 1 MB safety limit for reading text files


# ---------------------------------------------------------------------------
# Validated Tool Argument Schemas (Pydantic v2)
# ---------------------------------------------------------------------------


class EmptyToolArgs(BaseModel):
    """Arguments for parameterless tools such as `list_workspace_files`."""

    model_config = ConfigDict(extra="forbid")


class FilePathArgs(BaseModel):
    """Validated arguments for single-file read or hash operations."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(..., min_length=1, description="Workspace-relative file path")


class WriteTextArgs(BaseModel):
    """Validated arguments for writing UTF-8 text to a workspace file."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(..., min_length=1, description="Workspace-relative file path")
    content: str = Field(..., description="UTF-8 text content to write")


class WriteJsonArgs(BaseModel):
    """Validated arguments for writing a structured JSON object to a workspace file."""

    model_config = ConfigDict(extra="forbid")

    path: str = Field(..., min_length=1, description="Workspace-relative JSON file path")
    data: dict[str, Any] = Field(..., description="JSON object (dictionary) to serialize")


class InspectCsvArgs(BaseModel):
    """Validated arguments for inspecting a CSV file's headers, row count, and sample rows."""

    model_config = ConfigDict(extra="forbid")

    csv_path: str = Field(..., min_length=1, description="Workspace-relative CSV file path")
    sample_size: int = Field(default=5, ge=1, le=50, description="Number of sample rows to return")


class AggregateCsvMonthlyArgs(BaseModel):
    """Validated arguments for aggregating monthly and total numeric values from a CSV."""

    model_config = ConfigDict(extra="forbid")

    csv_path: str = Field(..., min_length=1, description="Workspace-relative input CSV file path")
    date_column: str = Field(default="date", min_length=1, description="Name of the date column")
    amount_column: str = Field(
        default="revenue", min_length=1, description="Name of the numeric amount/revenue column"
    )
    output_json_path: str | None = Field(
        default=None,
        description="Optional workspace-relative path to write the aggregated JSON report",
    )


class TransformJsonRecordsArgs(BaseModel):
    """Validated arguments for grouping & summing a JSON array of records using Decimal."""

    model_config = ConfigDict(extra="forbid")

    source_json_path: str = Field(..., min_length=1, description="Workspace-relative input JSON file path")
    group_by_field: str = Field(default="category", min_length=1, description="Category/grouping field name")
    value_field: str = Field(default="amount", min_length=1, description="Numeric field to sum")
    output_json_path: str | None = Field(
        default=None,
        description="Optional workspace-relative path to write the transformed JSON summary",
    )


# ---------------------------------------------------------------------------
# Runtime Path Boundary Enforcement & Helpers
# ---------------------------------------------------------------------------


def resolve_workspace_path(workspace_dir: Path, relative_path: str) -> Path:
    """
    Resolve `relative_path` inside `workspace_dir` and enforce that the resolved
    physical path resides strictly inside `workspace_dir`.

    Why this is required in addition to Planner path validation:
    ------------------------------------------------------------
    Planner path validation is purely lexical (`PurePath`). At runtime, the
    Executor supplies dynamic tool arguments and the OS resolves symlinks/junctions.
    This function uses `Path.resolve()` and `is_relative_to()` to guarantee that
    no read or write operation can ever escape `workspace_dir`.
    """
    if not isinstance(relative_path, str) or not relative_path.strip():
        raise WorkspaceSecurityError("File path must be a non-empty workspace-relative string.")

    cleaned = relative_path.strip()
    if "\x00" in cleaned:
        raise WorkspaceSecurityError("File path contains forbidden null byte.")

    if cleaned.startswith(("/", "\\", "~")) or ":" in cleaned:
        raise WorkspaceSecurityError(
            f"Absolute paths, home shortcuts, or drive letters are forbidden: '{relative_path}'."
        )

    base_resolved = workspace_dir.resolve()
    candidate = (base_resolved / cleaned).resolve()

    if not candidate.is_relative_to(base_resolved):
        raise WorkspaceSecurityError(
            f"Path traversal blocked: '{relative_path}' resolves outside workspace."
        )

    if candidate == base_resolved:
        raise WorkspaceSecurityError(
            f"Target path '{relative_path}' resolves to workspace root directory, not a file."
        )

    return candidate


def compute_sha256(file_path: Path) -> str:
    """Compute the SHA-256 hex digest of a file in read-only binary mode."""
    hasher = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def _decimal_to_json_number(value: Decimal) -> int | float | str:
    """
    Serialize an exact finite `Decimal` cleanly for JSON output:
    - If `float(value)` round-trips losslessly via `Decimal(str(as_float)) == value`,
      return the JSON float so standard numeric JSON consumers work seamlessly.
    - Otherwise return the exact normalized decimal string to prevent silent drift.
    """
    normalized = value.normalize()
    as_float = float(normalized)
    if math.isfinite(as_float) and Decimal(str(as_float)) == normalized:
        return as_float
    return format(normalized, "f")


def compute_csv_monthly_aggregation(
    csv_file_path: Path,
    date_column: str = "date",
    amount_column: str = "revenue",
) -> dict[str, Any]:
    """
    Pure, read-only deterministic calculation of total and monthly (`YYYY-MM`) sums
    from a CSV file using exact `decimal.Decimal` arithmetic (no premature per-row
    floating-point rounding).

    Used by `WorkspaceToolRegistry.aggregate_csv_by_month` during execution.
    Note: `IndependentVerifier` uses its own independent `Decimal`-based reference
    implementation (`_reference_revenue`) and never calls this producer helper.
    """
    if not csv_file_path.exists() or not csv_file_path.is_file():
        raise WorkspaceToolError(f"CSV file not found: '{csv_file_path.name}'")

    monthly_totals: dict[str, Decimal] = {}
    total_amount = Decimal("0")
    row_count = 0

    with csv_file_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames is None:
            raise WorkspaceToolError(f"CSV file '{csv_file_path.name}' is empty or missing headers.")
        if len(reader.fieldnames) != len(set(reader.fieldnames)):
            raise WorkspaceToolError("Duplicate CSV headers are ambiguous.")

        clean_headers = [h.strip() for h in reader.fieldnames if h]
        if date_column not in clean_headers or amount_column not in clean_headers:
            raise WorkspaceToolError(
                f"CSV '{csv_file_path.name}' missing required columns '{date_column}' or "
                f"'{amount_column}'. Found columns: {clean_headers}"
            )

        for row_idx, row in enumerate(reader, start=2):
            raw_date = (row.get(date_column) or "").strip()
            raw_amount = (row.get(amount_column) or "").strip()
            if not raw_date and not raw_amount:
                continue
            if len(raw_date) < 7 or raw_date[4] != "-":
                raise WorkspaceToolError(
                    f"Invalid date format '{raw_date}' at line {row_idx}; expected 'YYYY-MM' or 'YYYY-MM-DD'."
                )
            month_key = raw_date[:7]
            try:
                date.fromisoformat(raw_date + "-01" if len(raw_date) == 7 else raw_date)
            except ValueError as exc:
                raise WorkspaceToolError(f"Invalid date '{raw_date}' at line {row_idx}.") from exc
            try:
                amount = Decimal(raw_amount)
            except (InvalidOperation, ValueError) as exc:
                raise WorkspaceToolError(
                    f"Invalid numeric value '{raw_amount}' in column '{amount_column}' at line {row_idx}."
                ) from exc
            if not amount.is_finite():
                raise WorkspaceToolError(f"Nonfinite amount at line {row_idx}.")

            monthly_totals[month_key] = monthly_totals.get(month_key, Decimal("0")) + amount
            total_amount += amount
            row_count += 1

    return {
        "row_count": row_count,
        "total_revenue": _decimal_to_json_number(total_amount),
        "monthly_breakdown": {
            k: _decimal_to_json_number(v) for k, v in sorted(monthly_totals.items())
        },
    }


def compute_structured_json_summary(
    json_file_path: Path,
    group_by_field: str = "category",
    value_field: str = "amount",
) -> dict[str, Any]:
    """
    Pure, read-only deterministic aggregation of a JSON array of record dicts
    using exact `decimal.Decimal` arithmetic.
    """
    if not json_file_path.exists() or not json_file_path.is_file():
        raise WorkspaceToolError(f"JSON file not found: '{json_file_path.name}'")
    try:
        raw_data = json.loads(
            json_file_path.read_text(encoding="utf-8"),
            parse_float=Decimal,
            parse_constant=lambda c: (_ for _ in ()).throw(ValueError(f"Nonfinite constant: {c}")),
        )
    except (OSError, ValueError) as exc:
        raise WorkspaceToolError(f"Invalid JSON input '{json_file_path.name}': {exc}") from exc

    if not isinstance(raw_data, list):
        raise WorkspaceToolError(
            f"Expected JSON array of records in '{json_file_path.name}', got {type(raw_data).__name__}."
        )

    grouped: dict[str, Decimal] = {}
    total_val = Decimal("0")
    for idx, item in enumerate(raw_data):
        if not isinstance(item, dict):
            raise WorkspaceToolError(f"Record at index {idx} must be a JSON object.")
        if group_by_field not in item or value_field not in item:
            raise WorkspaceToolError(
                f"Record at index {idx} missing required field '{group_by_field}' or '{value_field}'."
            )
        cat = item[group_by_field]
        if not isinstance(cat, str) or not cat.strip():
            raise WorkspaceToolError(f"Record at index {idx} has invalid '{group_by_field}' value.")
        raw_num = item[value_field]
        if isinstance(raw_num, bool) or not isinstance(raw_num, (int, float, Decimal)):
            raise WorkspaceToolError(f"Record at index {idx} has non-numeric '{value_field}'.")
        dec = raw_num if isinstance(raw_num, Decimal) else Decimal(str(raw_num))
        if not dec.is_finite():
            raise WorkspaceToolError(f"Record at index {idx} has nonfinite '{value_field}'.")
        cat_clean = cat.strip()
        grouped[cat_clean] = grouped.get(cat_clean, Decimal("0")) + dec
        total_val += dec

    return {
        "record_count": len(raw_data),
        "total_value": _decimal_to_json_number(total_val),
        "summary_by_category": {
            k: _decimal_to_json_number(v) for k, v in sorted(grouped.items())
        },
    }


# ---------------------------------------------------------------------------
# Constrained Tool Registry
# ---------------------------------------------------------------------------


INTERNAL_PROTECTED_FILENAMES: frozenset[str] = frozenset(
    {"task_state.json", "events.jsonl"}
)


class WorkspaceToolRegistry:
    """
    Registry of explicitly permitted, workspace-sandboxed tools available to the Executor.
    """

    def __init__(
        self,
        workspace_dir: str | Path,
        protected_read_only_paths: set[str] | list[str] | None = None,
    ) -> None:
        self.workspace_dir = Path(workspace_dir).resolve()
        self.workspace_dir.mkdir(parents=True, exist_ok=True)
        self._protected_paths: set[Path] = set()
        for rel in protected_read_only_paths or ():
            self.protect_read_only_path(rel)
        self._tools: dict[str, tuple[type[BaseModel], Callable[[Any], dict[str, Any]]]] = {
            "list_workspace_files": (EmptyToolArgs, self._list_workspace_files),
            "inspect_csv_file": (InspectCsvArgs, self._inspect_csv_file),
            "aggregate_csv_by_month": (AggregateCsvMonthlyArgs, self._aggregate_csv_by_month),
            "transform_json_records": (TransformJsonRecordsArgs, self._transform_json_records),
            "read_text_file": (FilePathArgs, self._read_text_file),
            "write_text_file": (WriteTextArgs, self._write_text_file),
            "write_json_file": (WriteJsonArgs, self._write_json_file),
            "compute_file_sha256": (FilePathArgs, self._compute_file_sha256),
        }

    def protect_read_only_path(self, relative_path: str) -> None:
        """Mark a workspace-relative path as immutable to all agent write tools (B11)."""
        resolved = resolve_workspace_path(self.workspace_dir, relative_path)
        self._protected_paths.add(resolved)

    def _assert_writable_target(self, target: Path, raw_path: str) -> None:
        if target in self._protected_paths:
            raise WorkspaceSecurityError(
                f"Write denied: '{raw_path}' is a protected read-only contract input."
            )
        if target.name in INTERNAL_PROTECTED_FILENAMES:
            raise WorkspaceSecurityError(
                f"Write denied: '{raw_path}' is a protected internal system file."
            )

    def _assert_readable_target(self, target: Path, raw_path: str) -> None:
        if target.name in INTERNAL_PROTECTED_FILENAMES:
            raise WorkspaceSecurityError(
                f"Read denied: '{raw_path}' is a protected internal system file."
            )

    def available_tool_names(self) -> list[str]:
        """Return sorted list of permitted tool names."""
        return sorted(self._tools.keys())

    def get_tool_descriptions_for_prompt(self) -> str:
        """Return clear documentation of all permitted tools and their JSON arguments."""
        docs = [
            '1. list_workspace_files({}): Lists all relative file paths in the workspace.',
            (
                '2. inspect_csv_file({"csv_path": "<rel_path>", "sample_size": 5}): '
                "Reads a CSV file and returns its column names, total row_count, and sample rows."
            ),
            (
                '3. aggregate_csv_by_month({"csv_path": "<rel_path>", "date_column": "date", '
                '"amount_column": "revenue", "output_json_path": "<optional_rel_path>"}): '
                "Deterministically calculates total_revenue and monthly_breakdown (by YYYY-MM) "
                "from a CSV file, and if output_json_path is provided, writes the JSON report file."
            ),
            '4. read_text_file({"path": "<rel_path>"}): Reads UTF-8 text from a workspace file.',
            (
                '5. write_text_file({"path": "<rel_path>", "content": "<text>"}): '
                "Writes UTF-8 text to a workspace file."
            ),
            (
                '6. write_json_file({"path": "<rel_path>", "data": {<json_object>}}): '
                "Validates and writes a JSON object (dictionary) to a workspace file."
            ),
            (
                '7. compute_file_sha256({"path": "<rel_path>"}): '
                "Computes the SHA-256 hex digest of a workspace file."
            ),
            (
                '8. transform_json_records({"source_json_path": "<rel_path>", "group_by_field": "category", '
                '"value_field": "amount", "output_json_path": "<optional_rel_path>"}): '
                "Deterministically groups and sums numeric values from a JSON array of records using Decimal "
                "and optionally writes the transformed JSON summary report."
            ),
        ]
        return "\n".join(docs)

    def execute_tool(self, tool_name: str, arguments: dict[str, Any] | None = None) -> dict[str, Any]:
        """
        Validate `tool_name` against the allowlist, validate `arguments` using the
        tool's Pydantic model, and execute the tool inside `workspace_dir`.
        """
        if tool_name not in self._tools:
            raise UnknownToolError(
                f"Tool '{tool_name}' is not permitted. Allowed tools: {self.available_tool_names()}"
            )

        schema_cls, handler = self._tools[tool_name]
        raw_args = arguments or {}
        if not isinstance(raw_args, dict):
            raise ToolArgumentValidationError(
                f"Arguments for tool '{tool_name}' must be a JSON object (dict), got {type(raw_args).__name__}."
            )

        try:
            validated_args = schema_cls.model_validate(raw_args)
        except ValidationError as exc:
            raise ToolArgumentValidationError(
                f"Invalid arguments for tool '{tool_name}': {exc}"
            ) from exc

        return handler(validated_args)

    def _list_workspace_files(self, _args: EmptyToolArgs) -> dict[str, Any]:
        files: list[str] = []
        for item in sorted(self.workspace_dir.rglob("*")):
            if item.is_file() and item.name != ".gitkeep":
                rel = item.relative_to(self.workspace_dir).as_posix()
                files.append(rel)
        return {"files": files, "count": len(files)}

    def _inspect_csv_file(self, args: InspectCsvArgs) -> dict[str, Any]:
        target = resolve_workspace_path(self.workspace_dir, args.csv_path)
        if not target.exists() or not target.is_file():
            raise WorkspaceToolError(f"CSV file not found in workspace: '{args.csv_path}'")

        rows: list[dict[str, Any]] = []
        total_rows = 0
        with target.open("r", encoding="utf-8", newline="") as f:
            reader = csv.DictReader(f)
            if reader.fieldnames is None:
                raise WorkspaceToolError(f"CSV file '{args.csv_path}' is empty or has no header row.")
            columns = [h.strip() for h in reader.fieldnames if h]
            for row in reader:
                total_rows += 1
                if len(rows) < args.sample_size:
                    rows.append(dict(row))

        return {
            "csv_path": args.csv_path,
            "columns": columns,
            "row_count": total_rows,
            "sample_rows": rows,
        }

    def _aggregate_csv_by_month(self, args: AggregateCsvMonthlyArgs) -> dict[str, Any]:
        source = resolve_workspace_path(self.workspace_dir, args.csv_path)
        agg = compute_csv_monthly_aggregation(
            csv_file_path=source,
            date_column=args.date_column,
            amount_column=args.amount_column,
        )
        report_data: dict[str, Any] = {
            "source_csv": args.csv_path,
            "row_count": agg["row_count"],
            "total_revenue": agg["total_revenue"],
            "monthly_breakdown": agg["monthly_breakdown"],
        }

        if args.output_json_path:
            out_target = resolve_workspace_path(self.workspace_dir, args.output_json_path)
            if out_target == source:
                raise WorkspaceSecurityError("Output path cannot overwrite source CSV input.")
            self._assert_writable_target(out_target, args.output_json_path)
            out_target.parent.mkdir(parents=True, exist_ok=True)
            out_target.write_text(json.dumps(report_data, indent=2), encoding="utf-8")
            report_data["output_json_path"] = args.output_json_path

        return report_data

    def _transform_json_records(self, args: TransformJsonRecordsArgs) -> dict[str, Any]:
        source = resolve_workspace_path(self.workspace_dir, args.source_json_path)
        self._assert_readable_target(source, args.source_json_path)
        summary = compute_structured_json_summary(
            json_file_path=source,
            group_by_field=args.group_by_field,
            value_field=args.value_field,
        )
        report_data: dict[str, Any] = {
            "source_json": args.source_json_path,
            "record_count": summary["record_count"],
            "total_value": summary["total_value"],
            "summary_by_category": summary["summary_by_category"],
        }
        if args.output_json_path:
            out_target = resolve_workspace_path(self.workspace_dir, args.output_json_path)
            if out_target == source:
                raise WorkspaceSecurityError("Output path cannot overwrite source JSON input.")
            self._assert_writable_target(out_target, args.output_json_path)
            out_target.parent.mkdir(parents=True, exist_ok=True)
            out_target.write_text(json.dumps(report_data, indent=2), encoding="utf-8")
            report_data["output_json_path"] = args.output_json_path
        return report_data

    def _read_text_file(self, args: FilePathArgs) -> dict[str, Any]:
        target = resolve_workspace_path(self.workspace_dir, args.path)
        self._assert_readable_target(target, args.path)
        if not target.exists() or not target.is_file():
            raise WorkspaceToolError(f"File not found in workspace: '{args.path}'")
        size = target.stat().st_size
        if size > MAX_READ_BYTES:
            raise WorkspaceToolError(
                f"File '{args.path}' ({size} bytes) exceeds maximum read limit ({MAX_READ_BYTES} bytes)."
            )
        content = target.read_text(encoding="utf-8")
        return {"path": args.path, "size_bytes": size, "content": content}

    def _write_text_file(self, args: WriteTextArgs) -> dict[str, Any]:
        target = resolve_workspace_path(self.workspace_dir, args.path)
        self._assert_writable_target(target, args.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(args.content, encoding="utf-8")
        return {"path": args.path, "bytes_written": target.stat().st_size}

    def _write_json_file(self, args: WriteJsonArgs) -> dict[str, Any]:
        target = resolve_workspace_path(self.workspace_dir, args.path)
        self._assert_writable_target(target, args.path)
        target.parent.mkdir(parents=True, exist_ok=True)
        formatted = json.dumps(args.data, indent=2)
        target.write_text(formatted, encoding="utf-8")
        return {
            "path": args.path,
            "bytes_written": target.stat().st_size,
            "top_level_keys": list(args.data.keys()),
        }

    def _compute_file_sha256(self, args: FilePathArgs) -> dict[str, Any]:
        target = resolve_workspace_path(self.workspace_dir, args.path)
        if not target.exists() or not target.is_file():
            raise WorkspaceToolError(f"File not found in workspace: '{args.path}'")
        return {"path": args.path, "sha256": compute_sha256(target)}

