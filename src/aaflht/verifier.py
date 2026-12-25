"""
Independent Read-Only Verifier for AAFLHT (Phase 3).

Why this module exists:
-----------------------
In LongHorizon-Harness (2026), the Auditor/Verifier is strictly separated from
the Executor. An Executor LLM may hallucinate that it created a file, write
malformed JSON, or write incorrect numerical totals while setting
`claimed_success=True`.

`IndependentVerifier` enforces our core architectural rule:
  - It NEVER trusts `ExecutionReport.claimed_success`.
  - It NEVER modifies any file in `workspace_dir` (strictly read-only).
  - It enforces `resolve_workspace_path()` on every target path so a rule cannot
    read outside the sandboxed workspace.
  - It executes deterministic Python checks (`file_exists`, `file_contains`,
    `json_valid`, `json_has_keys`, `json_field_equals`, `command_output_contains`,
    `file_unchanged`) and produces a structured `VerificationEvidence` object.
  - It deterministically cross-checks calculated numerical values (`total_revenue`
    and `monthly_breakdown`) in JSON artifacts against raw source CSV files in the
    workspace so inaccurate calculations are caught even if JSON syntax and keys
    appear valid.
"""

from __future__ import annotations

import csv
import json
import math
import hashlib
from decimal import Decimal
from datetime import date
from pathlib import Path
from typing import Any

from aaflht.domains import (
    bind_controlled_code_contract,
    bind_structured_doc_contract,
    verify_controlled_code_contract,
    verify_structured_doc_contract,
)
from aaflht.schemas import (
    ControlledCodeTaskContract,
    ControlledCodeTaskSpec,
    SubtaskSpec,
    VerificationCheckResult,
    VerificationCheckType,
    VerificationEvidence,
    VerificationRule,
    RevenueTaskSpec,
    RevenueTaskContract,
    StructuredDocTaskContract,
    StructuredDocTaskSpec,
    StructuredJsonTaskSpec,
    StructuredJsonTaskContract,
    TaskContractUnion,
    TaskSpecUnion,
    GoalVerification,
)
from aaflht.tools import (
    WorkspaceSecurityError,
    WorkspaceToolError,
    compute_sha256,
    resolve_workspace_path,
)

NUMERIC_TOLERANCE = 0.01
DECIMAL_TOLERANCE = Decimal("0.01")


def _to_decimal(value: Any) -> Decimal | None:
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        return None
    try:
        dec = value if isinstance(value, Decimal) else Decimal(str(value))
    except (ArithmeticError, ValueError, TypeError):
        return None
    return dec if dec.is_finite() else None


def _values_equal(observed: Any, expected: Any) -> bool:
    """
    Compare `observed` and `expected` values deterministically, using an exact
    `Decimal` absolute tolerance (`DECIMAL_TOLERANCE = Decimal("0.01")`) without
    relative floating-point tolerance when comparing numeric values or dicts
    of numeric values.
    """
    if isinstance(observed, bool) or isinstance(expected, bool):
        return observed is expected

    obs_dec = _to_decimal(observed)
    exp_dec = _to_decimal(expected)
    if obs_dec is not None and exp_dec is not None:
        return abs(obs_dec - exp_dec) <= DECIMAL_TOLERANCE

    if isinstance(observed, dict) and isinstance(expected, dict):
        if set(observed.keys()) != set(expected.keys()):
            return False
        return all(_values_equal(observed[k], expected[k]) for k in expected)

    if isinstance(observed, list) and isinstance(expected, list):
        if len(observed) != len(expected):
            return False
        return all(_values_equal(o, e) for o, e in zip(observed, expected))

    return bool(observed == expected)


def _resolve_nested_field(data: dict[str, Any], field_path: str) -> tuple[bool, Any]:
    """
    Resolve a top-level key or dot-separated path (e.g., `"monthly_breakdown.2026-01"`)
    inside a parsed JSON dictionary.
    """
    if field_path in data:
        return True, data[field_path]

    current: Any = data
    for part in field_path.split("."):
        if isinstance(current, dict) and part in current:
            current = current[part]
        else:
            return False, None
    return True, current


class IndependentVerifier:
    """
    Deterministic, read-only auditor that inspects workspace artifacts and produces
    `VerificationEvidence`.
    """

    def __init__(self, workspace_dir: str | Path) -> None:
        self.workspace_dir = Path(workspace_dir).resolve()
        # Capture caller-supplied inputs before execution. Reports cannot choose inputs.
        self._sources: dict[Path, str] = {}
        self._json_sources: dict[Path, str] = {}
        self._bound_contract: RevenueTaskContract | StructuredJsonTaskContract | None = None
        for path in self.workspace_dir.rglob("*.csv"):
            resolved = resolve_workspace_path(self.workspace_dir, path.relative_to(self.workspace_dir).as_posix())
            if resolved.is_file():
                self._sources[resolved] = compute_sha256(resolved)
        for path in self.workspace_dir.rglob("*.json"):
            resolved = resolve_workspace_path(self.workspace_dir, path.relative_to(self.workspace_dir).as_posix())
            if resolved.is_file():
                self._json_sources[resolved] = compute_sha256(resolved)

    def input_metadata(self) -> dict[str, Any]:
        headers = {}
        for source, digest in self._sources.items():
            if compute_sha256(source) != digest:
                raise WorkspaceToolError("Input changed before planning")
            with source.open(encoding="utf-8", newline="") as stream:
                headers[source.relative_to(self.workspace_dir).as_posix()] = next(csv.reader(stream), [])
        meta: dict[str, Any] = {"csv_headers": headers}
        if isinstance(self._bound_contract, StructuredJsonTaskContract):
            src = resolve_workspace_path(self.workspace_dir, self._bound_contract.source_json)
            if src in self._json_sources and compute_sha256(src) == self._json_sources[src]:
                try:
                    raw = json.loads(src.read_text(encoding="utf-8"))
                    if isinstance(raw, list) and raw and isinstance(raw[0], dict):
                        meta["json_record_keys"] = {
                            self._bound_contract.source_json: sorted(raw[0].keys())
                        }
                except (OSError, ValueError):
                    pass
        return meta

    def bind_contract(
        self, spec: TaskSpecUnion
    ) -> TaskContractUnion:
        """Bind trusted configuration before any planner/executor activity."""
        if isinstance(spec, StructuredDocTaskSpec):
            doc_contract = bind_structured_doc_contract(self.workspace_dir, spec)
            self._bound_contract = doc_contract
            return doc_contract
        if isinstance(spec, ControlledCodeTaskSpec):
            code_contract = bind_controlled_code_contract(self.workspace_dir, spec)
            self._bound_contract = code_contract
            return code_contract
        if isinstance(spec, StructuredJsonTaskSpec):
            source = resolve_workspace_path(self.workspace_dir, spec.source_json)
            output = resolve_workspace_path(self.workspace_dir, spec.output_json)
            if source == output:
                raise ValueError("Contract source and output resolve to the same file")
            contract: RevenueTaskContract | StructuredJsonTaskContract = StructuredJsonTaskContract(
                source_json=source.relative_to(self.workspace_dir).as_posix(),
                output_json=output.relative_to(self.workspace_dir).as_posix(),
                group_by_field=spec.group_by_field,
                value_field=spec.value_field,
                workspace_root=str(self.workspace_dir),
                source_sha256=self._json_sources.get(source),
            )
            self._bound_contract = contract
            return contract

        source = resolve_workspace_path(self.workspace_dir, spec.source_csv)
        output = resolve_workspace_path(self.workspace_dir, spec.output_json)
        if source == output:
            raise ValueError("Contract source and output resolve to the same file")
        contract = RevenueTaskContract(
            source_csv=source.relative_to(self.workspace_dir).as_posix(),
            output_json=output.relative_to(self.workspace_dir).as_posix(),
            date_column=spec.date_column,
            amount_column=spec.amount_column,
            workspace_root=str(self.workspace_dir),
            source_sha256=self._sources.get(source),
        )
        self._bound_contract = contract
        return contract

    def restore_contract(self, contract: TaskContractUnion) -> None:
        """Restore a persisted immutable contract onto a freshly created verifier during crash resume."""
        if Path(contract.workspace_root).resolve() != self.workspace_dir:
            raise WorkspaceToolError(
                f"Persisted contract workspace_root '{contract.workspace_root}' does not match '{self.workspace_dir}'."
            )
        self._bound_contract = contract
        if isinstance(contract, (StructuredDocTaskContract, ControlledCodeTaskContract)):
            return
        source = resolve_workspace_path(self.workspace_dir, contract.source_path)
        if contract.source_sha256 is not None:
            if isinstance(contract, StructuredJsonTaskContract):
                self._json_sources[source] = contract.source_sha256
            else:
                self._sources[source] = contract.source_sha256

    def _reference_structured_json(
        self, source: Path, *, group_by_field: str = "category", value_field: str = "amount"
    ) -> dict[str, Any]:
        if not source.is_file() or compute_sha256(source) != self._json_sources.get(source):
            raise WorkspaceToolError("Source JSON changed since verifier initialization.")
        try:
            def reject_constant(value: str):
                raise ValueError(f"Nonfinite JSON constant: {value}")

            records = json.loads(
                source.read_bytes(), parse_float=Decimal, parse_constant=reject_constant
            )
            if not isinstance(records, list):
                raise ValueError("Expected source JSON to be an array of objects")
            grouped: dict[str, Decimal] = {}
            total = Decimal("0")
            for idx, item in enumerate(records):
                if not isinstance(item, dict):
                    raise ValueError(f"Record {idx} is not an object")
                cat = item.get(group_by_field)
                if not isinstance(cat, str) or not cat.strip():
                    raise ValueError(f"Record {idx} missing valid '{group_by_field}'")
                amt = _to_decimal(item.get(value_field))
                if amt is None:
                    raise ValueError(f"Record {idx} missing finite numeric '{value_field}'")
                key = cat.strip()
                grouped[key] = grouped.get(key, Decimal("0")) + amt
                total += amt
            return {
                "record_count": len(records),
                "total_value": self._display_decimal(total),
                "summary_by_category": {
                    k: self._display_decimal(v) for k, v in sorted(grouped.items())
                },
            }
        except (ValueError, ArithmeticError, KeyError, TypeError) as exc:
            raise WorkspaceToolError(f"Invalid source JSON: {exc}") from exc

    def verify_goal_contract(
        self, contract: TaskContractUnion
    ) -> GoalVerification:
        """Read-only final verification of fixed contract obligations across all supported domains.

        Hashes identify the bytes actually parsed, independent of model criteria.
        The state store rechecks them at completion commit and on subsequent loads.
        """
        if isinstance(contract, StructuredDocTaskContract):
            return verify_structured_doc_contract(self.workspace_dir, contract)
        if isinstance(contract, ControlledCodeTaskContract):
            return verify_controlled_code_contract(self.workspace_dir, contract)
        if isinstance(contract, StructuredJsonTaskContract):
            return self._verify_structured_json_contract(contract)

        source_digest = output_digest = None
        try:
            if Path(contract.workspace_root).resolve() != self.workspace_dir:
                raise ValueError("Contract workspace differs from verifier workspace")
            source = resolve_workspace_path(self.workspace_dir, contract.source_csv)
            output = resolve_workspace_path(self.workspace_dir, contract.output_json)
            source_digest = compute_sha256(source)
            if (contract.source_sha256 is None or source_digest != contract.source_sha256
                    or self._sources.get(source) != contract.source_sha256):
                raise ValueError("Required source is missing, unbound or changed")
            payload = output.read_bytes()
            output_digest = hashlib.sha256(payload).hexdigest()

            def unique_object(pairs):
                obj = {}
                for key, value in pairs:
                    if key in obj:
                        raise ValueError("Duplicate JSON keys are ambiguous")
                    obj[key] = value
                return obj

            def reject_constant(value):
                raise ValueError(f"Nonfinite JSON constant: {value}")

            report = json.loads(payload, parse_float=Decimal,
                                object_pairs_hook=unique_object, parse_constant=reject_constant)
            if (not isinstance(report, dict)
                    or not {"source_csv", "total_revenue", "monthly_breakdown"}.issubset(report)):
                raise ValueError("Report requires source_csv, total_revenue and monthly_breakdown")
            claimed = report["source_csv"]
            if not isinstance(claimed, str) or resolve_workspace_path(self.workspace_dir, claimed) != source:
                raise ValueError("Report source identity differs from original contract")
            expected = self._reference_revenue(
                source,
                date_column=contract.date_column,
                amount_column=contract.amount_column,
            )
            if (_to_decimal(report["total_revenue"]) is None
                    or _to_decimal(report["total_revenue"]) != _to_decimal(expected["total_revenue"])):
                raise ValueError("Report total differs from independent source calculation")
            monthly = report["monthly_breakdown"]
            expected_monthly = expected["monthly_breakdown"]
            if (not isinstance(monthly, dict) or set(monthly) != set(expected_monthly)
                    or any(_to_decimal(monthly[k]) is None
                           or _to_decimal(monthly[k]) != _to_decimal(expected_monthly[k])
                           for k in expected_monthly)):
                raise ValueError("Report months/amounts differ from independent source calculation")
            if compute_sha256(source) != source_digest or compute_sha256(output) != output_digest:
                raise ValueError("Contract files changed during verification")
            passed, detail = True, "Original revenue contract passed: source, structure, exact totals and artifact digest"
        except (OSError, ValueError, TypeError, ArithmeticError, WorkspaceToolError) as exc:
            passed, detail = False, f"Original revenue contract failed: {exc}"
        return GoalVerification(
            contract_sha256=contract.fingerprint(), source_sha256=source_digest,
            output_sha256=output_digest,
            verification=VerificationEvidence(subtask_id="__goal_contract__", passed=passed,
                check_results=[VerificationCheckResult(check_type=VerificationCheckType.JSON_HAS_KEYS,
                    target_path=contract.output_json, passed=passed, details=detail)], summary=detail),
        )

    def _verify_structured_json_contract(
        self, contract: StructuredJsonTaskContract
    ) -> GoalVerification:
        source_digest = output_digest = None
        try:
            if Path(contract.workspace_root).resolve() != self.workspace_dir:
                raise ValueError("Contract workspace differs from verifier workspace")
            source = resolve_workspace_path(self.workspace_dir, contract.source_json)
            output = resolve_workspace_path(self.workspace_dir, contract.output_json)
            source_digest = compute_sha256(source)
            if (contract.source_sha256 is None or source_digest != contract.source_sha256
                    or self._json_sources.get(source) != contract.source_sha256):
                raise ValueError("Required source JSON is missing, unbound or changed")
            payload = output.read_bytes()
            output_digest = hashlib.sha256(payload).hexdigest()

            def unique_object(pairs):
                obj = {}
                for key, value in pairs:
                    if key in obj:
                        raise ValueError("Duplicate JSON keys are ambiguous")
                    obj[key] = value
                return obj

            def reject_constant(value):
                raise ValueError(f"Nonfinite JSON constant: {value}")

            report = json.loads(payload, parse_float=Decimal,
                                object_pairs_hook=unique_object, parse_constant=reject_constant)
            required = {"source_json", "record_count", "total_value", "summary_by_category"}
            if not isinstance(report, dict) or not required.issubset(report):
                raise ValueError("Report requires source_json, record_count, total_value and summary_by_category")
            claimed = report["source_json"]
            if not isinstance(claimed, str) or resolve_workspace_path(self.workspace_dir, claimed) != source:
                raise ValueError("Report source_json differs from original contract")
            expected = self._reference_structured_json(
                source,
                group_by_field=contract.group_by_field,
                value_field=contract.value_field,
            )
            if isinstance(report["record_count"], bool) or report["record_count"] != expected["record_count"]:
                raise ValueError("Report record_count differs from independent source calculation")
            if (_to_decimal(report["total_value"]) is None
                    or _to_decimal(report["total_value"]) != _to_decimal(expected["total_value"])):
                raise ValueError("Report total_value differs from independent source calculation")
            summary = report["summary_by_category"]
            expected_summary = expected["summary_by_category"]
            if (not isinstance(summary, dict) or set(summary) != set(expected_summary)
                    or any(_to_decimal(summary[k]) is None
                           or _to_decimal(summary[k]) != _to_decimal(expected_summary[k])
                           for k in expected_summary)):
                raise ValueError("Report summary_by_category differs from independent source calculation")
            if compute_sha256(source) != source_digest or compute_sha256(output) != output_digest:
                raise ValueError("Contract files changed during verification")
            passed, detail = True, "Original structured_json_v1 contract passed: source, structure, exact totals and artifact digest"
        except (OSError, ValueError, TypeError, ArithmeticError, WorkspaceToolError) as exc:
            passed, detail = False, f"Original structured_json_v1 contract failed: {exc}"
        return GoalVerification(
            contract_sha256=contract.fingerprint(), source_sha256=source_digest,
            output_sha256=output_digest,
            verification=VerificationEvidence(subtask_id="__goal_contract__", passed=passed,
                check_results=[VerificationCheckResult(check_type=VerificationCheckType.JSON_HAS_KEYS,
                    target_path=contract.output_json, passed=passed, details=detail)], summary=detail),
        )

    def verify_subtask(
        self,
        subtask: SubtaskSpec,
        *,
        source_csv_for_numerical_check: str | None = None,
    ) -> VerificationEvidence:
        """
        Evaluate all `acceptance_criteria` on `subtask` against the actual workspace
        files in read-only mode.

        If a JSON artifact contains calculated revenue fields (`total_revenue` or
        `monthly_breakdown`) and a source CSV is present in the workspace, also
        cross-checks the numerical values against the source CSV ground truth.
        """
        results: list[VerificationCheckResult] = []
        for rule in subtask.acceptance_criteria:
            res = self.run_single_check(
                rule,
                source_csv_override=source_csv_for_numerical_check,
            )
            results.append(res)

        # R2-01, R2-02 & B12: A weaker model-selected rule or non-.json extension
        # cannot suppress semantic revenue checks on revenue reports, while unrelated
        # intermediate artifacts under a bound contract are not falsely forced to
        # carry revenue keys unless they are the contracted output or declare revenue keys.
        subtask_text = f"{subtask.title} {subtask.description}".lower()
        bound_revenue_output: Path | None = None
        bound_revenue_source: str | None = source_csv_for_numerical_check
        if isinstance(self._bound_contract, RevenueTaskContract):
            bound_revenue_output = resolve_workspace_path(
                self.workspace_dir, self._bound_contract.output_json
            )
            if bound_revenue_source is None:
                bound_revenue_source = self._bound_contract.source_csv
        is_revenue_context = (
            not isinstance(self._bound_contract, StructuredJsonTaskContract)
            and (bool(self._sources) or ("revenue" in subtask_text))
        )

        for rule in subtask.acceptance_criteria:
            if rule.check_type == VerificationCheckType.COMMAND_OUTPUT_CONTAINS:
                continue
            target_path = rule.target_path
            try:
                target = resolve_workspace_path(self.workspace_dir, target_path)
            except WorkspaceSecurityError as exc:
                results.append(
                    VerificationCheckResult(
                        check_type=VerificationCheckType.JSON_VALID,
                        target_path=target_path,
                        passed=False,
                        details=str(exc),
                    )
                )
                continue

            bound_json_source = (
                resolve_workspace_path(self.workspace_dir, self._bound_contract.source_json)
                if isinstance(self._bound_contract, StructuredJsonTaskContract)
                else None
            )
            if target in self._sources or (bound_json_source is not None and target == bound_json_source):
                continue

            already_checked_revenue_keys = any(
                r.check_type == VerificationCheckType.JSON_HAS_KEYS
                and r.target_path == target_path
                and isinstance(r.expected_value, list)
                and {"total_revenue", "monthly_breakdown"}.issubset(r.expected_value)
                for r in subtask.acceptance_criteria
            ) or any(
                r.check_type == VerificationCheckType.JSON_HAS_KEYS
                and r.target_path == target_path
                for r in results[len(subtask.acceptance_criteria) :]
            )
            if already_checked_revenue_keys:
                continue

            has_revenue_keys_in_file = False
            if target.is_file():
                try:
                    parsed_candidate = json.loads(target.read_text(encoding="utf-8"))
                    if isinstance(parsed_candidate, dict) and any(
                        k in parsed_candidate for k in ("total_revenue", "monthly_breakdown")
                    ):
                        has_revenue_keys_in_file = True
                except (OSError, ValueError):
                    pass

            if bound_revenue_output is not None:
                # Contract-scoped (B12): enforce implicit revenue check on the bound
                # output target, any file claiming revenue keys, or any subtask explicitly
                # targeting revenue calculation — while allowing unrelated intermediate
                # artifacts (e.g. schema/metadata JSON) under the same workspace.
                requires_revenue_check = (
                    target == bound_revenue_output
                    or has_revenue_keys_in_file
                    or ("revenue" in target.name.lower())
                    or ("revenue" in subtask_text)
                )
            else:
                requires_revenue_check = has_revenue_keys_in_file or (
                    is_revenue_context
                    and (
                        rule.check_type
                        in (
                            VerificationCheckType.JSON_VALID,
                            VerificationCheckType.JSON_HAS_KEYS,
                            VerificationCheckType.JSON_FIELD_EQUALS,
                        )
                        or target.suffix.lower() == ".json"
                        or "revenue" in subtask_text
                    )
                )

            if requires_revenue_check:
                semantic = VerificationRule(
                    check_type=VerificationCheckType.JSON_HAS_KEYS,
                    target_path=target_path,
                    expected_value=["total_revenue", "monthly_breakdown"],
                )
                results.append(
                    self._check_json_has_keys(
                        semantic,
                        target,
                        source_csv_override=bound_revenue_source,
                    )
                )

        all_passed = all(r.passed for r in results)
        passed_count = sum(1 for r in results if r.passed)
        total_count = len(results)

        if all_passed:
            summary = (
                f"Subtask '{subtask.subtask_id}' PASSED independent verification "
                f"({passed_count}/{total_count} deterministic checks succeeded)."
            )
        else:
            failed_details = "; ".join(r.details for r in results if not r.passed)
            summary = (
                f"Subtask '{subtask.subtask_id}' FAILED independent verification "
                f"({passed_count}/{total_count} checks passed). Failures: {failed_details}"
            )

        return VerificationEvidence(
            subtask_id=subtask.subtask_id,
            passed=all_passed,
            check_results=results,
            summary=summary,
        )

    def run_single_check(
        self,
        rule: VerificationRule,
        *,
        source_csv_override: str | None = None,
    ) -> VerificationCheckResult:
        """Execute a single `VerificationRule` in read-only mode."""
        ctype = rule.check_type

        if ctype == VerificationCheckType.COMMAND_OUTPUT_CONTAINS:
            return self._check_command_output_contains(rule)

        # For all file-based checks, enforce resolved workspace path sandboxing first
        try:
            target = resolve_workspace_path(self.workspace_dir, rule.target_path)
        except WorkspaceSecurityError as exc:
            return VerificationCheckResult(
                check_type=ctype,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"Security violation in target_path '{rule.target_path}': {exc}",
            )

        if ctype == VerificationCheckType.FILE_EXISTS:
            return self._check_file_exists(rule, target)
        if ctype == VerificationCheckType.FILE_CONTAINS:
            return self._check_file_contains(rule, target)
        if ctype == VerificationCheckType.JSON_VALID:
            return self._check_json_valid(rule, target)
        if ctype == VerificationCheckType.JSON_HAS_KEYS:
            effective_override = source_csv_override
            if effective_override is None and isinstance(self._bound_contract, RevenueTaskContract):
                effective_override = self._bound_contract.source_csv
            return self._check_json_has_keys(
                rule, target, source_csv_override=effective_override
            )
        if ctype == VerificationCheckType.JSON_FIELD_EQUALS:
            return self._check_json_field_equals(rule, target)
        if ctype == VerificationCheckType.FILE_UNCHANGED:
            return self._check_file_unchanged(rule, target)

        return VerificationCheckResult(
            check_type=ctype,
            target_path=rule.target_path,
            passed=False,
            observed_value=None,
            details=f"Unsupported verification check type: {ctype}",
        )

    def _check_file_exists(
        self, rule: VerificationRule, target: Path
    ) -> VerificationCheckResult:
        if target.exists() and target.is_file():
            size = target.stat().st_size
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=True,
                observed_value={"exists": True, "size_bytes": size},
                details=f"File '{rule.target_path}' exists in workspace ({size} bytes).",
            )
        return VerificationCheckResult(
            check_type=rule.check_type,
            target_path=rule.target_path,
            passed=False,
            observed_value={"exists": False},
            details=f"File '{rule.target_path}' does not exist in workspace.",
        )

    def _check_file_contains(
        self, rule: VerificationRule, target: Path
    ) -> VerificationCheckResult:
        if not target.exists() or not target.is_file():
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"Cannot check file_contains: '{rule.target_path}' does not exist.",
            )
        expected_substr = str(rule.expected_value or "")
        content = target.read_text(encoding="utf-8")
        found = expected_substr in content
        return VerificationCheckResult(
            check_type=rule.check_type,
            target_path=rule.target_path,
            passed=found,
            observed_value={"contains_expected": found, "file_length": len(content)},
            details=(
                f"File '{rule.target_path}' contains expected substring '{expected_substr}'."
                if found
                else f"File '{rule.target_path}' does NOT contain expected substring '{expected_substr}'."
            ),
        )

    def _check_json_valid(
        self, rule: VerificationRule, target: Path
    ) -> VerificationCheckResult:
        if not target.exists() or not target.is_file():
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"Cannot check json_valid: '{rule.target_path}' does not exist.",
            )
        raw = target.read_text(encoding="utf-8")
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError as exc:
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=raw[:200],
                details=f"File '{rule.target_path}' is not valid JSON: {exc}",
            )
        return VerificationCheckResult(
            check_type=rule.check_type,
            target_path=rule.target_path,
            passed=True,
            observed_value={"json_type": type(parsed).__name__},
            details=f"File '{rule.target_path}' is valid JSON ({type(parsed).__name__}).",
        )

    def _find_source_csv_for_report(
        self,
        parsed_json: dict[str, Any],
        source_csv_override: str | None = None,
    ) -> Path | None:
        """
        Locate the source CSV in `workspace_dir` to cross-check calculated numerical
        fields (`total_revenue`, `monthly_breakdown`).
        Validates claimed `source_csv` provenance against pinned sources (R2-04).
        """
        claimed_path: Path | None = None
        if "source_csv" in parsed_json and parsed_json["source_csv"] is not None:
            raw_claimed = parsed_json["source_csv"]
            if not isinstance(raw_claimed, str) or not raw_claimed.strip():
                return None
            try:
                claimed_path = resolve_workspace_path(self.workspace_dir, raw_claimed)
            except WorkspaceSecurityError:
                return None
            if claimed_path not in self._sources:
                return None

        if source_csv_override:
            try:
                candidate = resolve_workspace_path(self.workspace_dir, source_csv_override)
            except WorkspaceSecurityError:
                return None
            if candidate not in self._sources:
                return None
            if claimed_path is not None and claimed_path != candidate:
                return None
            return candidate

        if claimed_path is not None:
            return claimed_path if len(self._sources) == 1 else None

        return next(iter(self._sources)) if len(self._sources) == 1 else None

    @staticmethod
    def _display_decimal(value: Decimal) -> float | Decimal:
        as_float = float(value)
        if value.is_finite() and Decimal(str(as_float)) == value:
            return as_float
        return value

    def _reference_revenue(
        self,
        source: Path,
        *,
        date_column: str = "date",
        amount_column: str = "revenue",
    ) -> dict[str, Any]:
        if not source.is_file() or compute_sha256(source) != self._sources[source]:
            raise WorkspaceToolError("Source CSV changed since verifier initialization.")
        monthly: dict[str, Decimal] = {}
        try:
            with source.open(encoding="utf-8", newline="") as stream:
                reader = csv.DictReader(stream)
                if not reader.fieldnames or not {date_column, amount_column}.issubset(reader.fieldnames):
                    raise ValueError(f"Expected {date_column} and {amount_column} columns")
                if len(reader.fieldnames) != len(set(reader.fieldnames)):
                    raise ValueError("Duplicate CSV headers are ambiguous")
                for row in reader:
                    raw = row[date_column].strip()
                    date.fromisoformat(raw + "-01" if len(raw) == 7 else raw)
                    amount = Decimal(row[amount_column])
                    if not amount.is_finite():
                        raise ValueError("Revenue must be finite")
                    monthly[raw[:7]] = monthly.get(raw[:7], Decimal(0)) + amount
            total_dec = sum(monthly.values(), Decimal(0))
            return {
                "total_revenue": self._display_decimal(total_dec),
                "monthly_breakdown": {
                    key: self._display_decimal(value) for key, value in monthly.items()
                },
            }
        except (ValueError, ArithmeticError, KeyError, TypeError) as exc:
            raise WorkspaceToolError(f"Invalid source CSV: {exc}") from exc

    def _check_json_has_keys(
        self,
        rule: VerificationRule,
        target: Path,
        *,
        source_csv_override: str | None = None,
    ) -> VerificationCheckResult:
        if not target.exists() or not target.is_file():
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"Cannot check json_has_keys: '{rule.target_path}' does not exist.",
            )

        try:
            parsed = json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"File '{rule.target_path}' is not valid JSON: {exc}",
            )

        if not isinstance(parsed, dict):
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=type(parsed).__name__,
                details=f"Expected JSON object (dict) in '{rule.target_path}', got {type(parsed).__name__}.",
            )

        required_keys = (
            [str(k) for k in rule.expected_value]
            if isinstance(rule.expected_value, list)
            else []
        )
        present_keys = list(parsed.keys())
        missing_keys = [k for k in required_keys if k not in parsed]

        if missing_keys:
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=present_keys,
                details=(
                    f"JSON file '{rule.target_path}' is missing required keys {missing_keys}. "
                    f"Observed keys: {present_keys}"
                ),
            )

        # Deterministic numerical ground-truth cross-check against source CSV when
        # revenue aggregation keys ('total_revenue' or 'monthly_breakdown') are checked!
        if any(k in ("total_revenue", "monthly_breakdown") for k in required_keys):
            source_csv = self._find_source_csv_for_report(
                parsed, source_csv_override=source_csv_override
            )
            if source_csv is None:
                return VerificationCheckResult(check_type=rule.check_type, target_path=rule.target_path,
                    passed=False, details="Numerical verification requires an unambiguous trusted source CSV.")
            if source_csv is not None:
                date_col = (
                    self._bound_contract.date_column
                    if isinstance(self._bound_contract, RevenueTaskContract)
                    else "date"
                )
                amount_col = (
                    self._bound_contract.amount_column
                    if isinstance(self._bound_contract, RevenueTaskContract)
                    else "revenue"
                )
                try:
                    ground_truth = self._reference_revenue(
                        source_csv, date_column=date_col, amount_column=amount_col
                    )
                except (WorkspaceToolError, OSError) as exc:
                    return VerificationCheckResult(
                        check_type=rule.check_type,
                        target_path=rule.target_path,
                        passed=False,
                        observed_value=parsed,
                        details=f"Failed to read source CSV '{source_csv.name}' for numerical verification: {exc}",
                    )

                if "total_revenue" in required_keys:
                    obs_total = parsed.get("total_revenue")
                    exp_total = ground_truth["total_revenue"]
                    if _to_decimal(obs_total) is None or _to_decimal(obs_total) != _to_decimal(exp_total):
                        return VerificationCheckResult(
                            check_type=rule.check_type,
                            target_path=rule.target_path,
                            passed=False,
                            observed_value={"total_revenue": obs_total},
                            details=(
                                f"Numerical verification FAILED on '{rule.target_path}': "
                                f"observed total_revenue={obs_total!r} does not match "
                                f"source CSV '{source_csv.name}' ground-truth total_revenue={exp_total!r}."
                            ),
                        )

                if "monthly_breakdown" in required_keys:
                    obs_monthly = parsed.get("monthly_breakdown")
                    exp_monthly = ground_truth["monthly_breakdown"]
                    if (
                        not isinstance(obs_monthly, dict)
                        or set(obs_monthly) != set(exp_monthly)
                        or any(_to_decimal(obs_monthly[k]) is None
                               or _to_decimal(obs_monthly[k]) != _to_decimal(exp_monthly[k])
                               for k in exp_monthly)
                    ):
                        return VerificationCheckResult(
                            check_type=rule.check_type,
                            target_path=rule.target_path,
                            passed=False,
                            observed_value={"monthly_breakdown": obs_monthly},
                            details=(
                                f"Numerical verification FAILED on '{rule.target_path}': "
                                f"observed monthly_breakdown={obs_monthly!r} does not match "
                                f"source CSV '{source_csv.name}' ground-truth monthly_breakdown={exp_monthly!r}."
                            ),
                        )

                return VerificationCheckResult(
                    check_type=rule.check_type,
                    target_path=rule.target_path,
                    passed=True,
                    observed_value={
                        "present_keys": present_keys,
                        "verified_against_csv": source_csv.name,
                        "total_revenue": parsed.get("total_revenue"),
                        "monthly_breakdown": parsed.get("monthly_breakdown"),
                    },
                    details=(
                        f"All required keys {required_keys} present in '{rule.target_path}' "
                        f"and numerical values deterministically verified against '{source_csv.name}'."
                    ),
                )

        # Deterministic numerical cross-check for structured_json_v1 summary keys
        if isinstance(self._bound_contract, StructuredJsonTaskContract) and any(
            k in ("total_value", "summary_by_category", "record_count") for k in required_keys
        ):
            src_json = resolve_workspace_path(self.workspace_dir, self._bound_contract.source_json)
            try:
                expected_json = self._reference_structured_json(
                    src_json,
                    group_by_field=self._bound_contract.group_by_field,
                    value_field=self._bound_contract.value_field,
                )
            except (WorkspaceToolError, OSError) as exc:
                return VerificationCheckResult(
                    check_type=rule.check_type,
                    target_path=rule.target_path,
                    passed=False,
                    observed_value=parsed,
                    details=f"Failed to read source JSON '{src_json.name}' for numerical verification: {exc}",
                )
            if "total_value" in required_keys:
                obs_val = parsed.get("total_value")
                exp_val = expected_json["total_value"]
                if _to_decimal(obs_val) is None or _to_decimal(obs_val) != _to_decimal(exp_val):
                    return VerificationCheckResult(
                        check_type=rule.check_type,
                        target_path=rule.target_path,
                        passed=False,
                        observed_value={"total_value": obs_val},
                        details=(
                            f"Numerical verification FAILED on '{rule.target_path}': "
                            f"observed total_value={obs_val!r} != ground-truth {exp_val!r}."
                        ),
                    )
            if "summary_by_category" in required_keys:
                obs_sum = parsed.get("summary_by_category")
                exp_sum = expected_json["summary_by_category"]
                if (
                    not isinstance(obs_sum, dict)
                    or set(obs_sum) != set(exp_sum)
                    or any(
                        _to_decimal(obs_sum[k]) is None or _to_decimal(obs_sum[k]) != _to_decimal(exp_sum[k])
                        for k in exp_sum
                    )
                ):
                    return VerificationCheckResult(
                        check_type=rule.check_type,
                        target_path=rule.target_path,
                        passed=False,
                        observed_value={"summary_by_category": obs_sum},
                        details=(
                            f"Numerical verification FAILED on '{rule.target_path}': "
                            f"observed summary_by_category={obs_sum!r} != ground-truth {exp_sum!r}."
                        ),
                    )
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=True,
                observed_value={
                    "present_keys": present_keys,
                    "verified_against_json": src_json.name,
                    "total_value": parsed.get("total_value"),
                },
                details=(
                    f"All required keys {required_keys} present in '{rule.target_path}' "
                    f"and numerical values deterministically verified against '{src_json.name}'."
                ),
            )

        return VerificationCheckResult(
            check_type=rule.check_type,
            target_path=rule.target_path,
            passed=True,
            observed_value=present_keys,
            details=f"JSON file '{rule.target_path}' contains all required keys: {required_keys}.",
        )

    def _check_json_field_equals(
        self, rule: VerificationRule, target: Path
    ) -> VerificationCheckResult:
        if not target.exists() or not target.is_file():
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"Cannot check json_field_equals: '{rule.target_path}' does not exist.",
            )

        try:
            parsed = json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"File '{rule.target_path}' is not valid JSON: {exc}",
            )

        if not isinstance(parsed, dict) or not isinstance(rule.expected_value, dict):
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=type(parsed).__name__,
                details="json_field_equals requires a JSON object file and a dict expected_value.",
            )

        field_name = str(rule.expected_value.get("field", ""))
        expected_val = rule.expected_value.get("value")
        found, observed_val = _resolve_nested_field(parsed, field_name)

        if not found:
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"Field '{field_name}' not found in '{rule.target_path}'.",
            )

        matched = _values_equal(observed_val, expected_val)
        return VerificationCheckResult(
            check_type=rule.check_type,
            target_path=rule.target_path,
            passed=matched,
            observed_value=observed_val,
            details=(
                f"Field '{field_name}' in '{rule.target_path}' equals expected value {expected_val!r}."
                if matched
                else (
                    f"Field '{field_name}' in '{rule.target_path}' has value {observed_val!r}, "
                    f"expected {expected_val!r}."
                )
            ),
        )

    def _check_file_unchanged(
        self, rule: VerificationRule, target: Path
    ) -> VerificationCheckResult:
        if not target.exists() or not target.is_file():
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"Cannot check file_unchanged: '{rule.target_path}' does not exist.",
            )
        expected_hash = str(rule.expected_value or "").strip().lower()
        actual_hash = compute_sha256(target).lower()
        matched = actual_hash == expected_hash
        return VerificationCheckResult(
            check_type=rule.check_type,
            target_path=rule.target_path,
            passed=matched,
            observed_value=actual_hash,
            details=(
                f"File '{rule.target_path}' SHA-256 hash matches expected ({actual_hash[:12]}...)."
                if matched
                else (
                    f"File '{rule.target_path}' was modified! Observed SHA-256 '{actual_hash}', "
                    f"expected '{expected_hash}'."
                )
            ),
        )

    def _check_command_output_contains(
        self, rule: VerificationRule
    ) -> VerificationCheckResult:
        """
        Execute a safe, read-only diagnostic query without spawning an OS shell.

        Supported `target_path` diagnostic commands:
        - "list_files": comma-separated list of workspace files
        - "line_count:<rel_path>": number of lines in `<rel_path>`
        - "csv_headers:<rel_path>": comma-separated header names in `<rel_path>`
        - "json_keys:<rel_path>": comma-separated top-level keys in `<rel_path>`
        """
        cmd_spec = rule.target_path.strip()
        expected_substr = str(rule.expected_value or "")

        try:
            if cmd_spec == "list_files":
                files = sorted(
                    p.relative_to(self.workspace_dir).as_posix()
                    for p in self.workspace_dir.rglob("*")
                    if p.is_file() and p.name != ".gitkeep"
                )
                output = ", ".join(files)
            elif cmd_spec.startswith("line_count:"):
                rel = cmd_spec.split(":", 1)[1]
                target = resolve_workspace_path(self.workspace_dir, rel)
                lines = target.read_text(encoding="utf-8").splitlines()
                output = f"line_count={len(lines)}"
            elif cmd_spec.startswith("csv_headers:"):
                rel = cmd_spec.split(":", 1)[1]
                target = resolve_workspace_path(self.workspace_dir, rel)
                with target.open("r", encoding="utf-8", newline="") as f:
                    reader = csv.reader(f)
                    headers = next(reader, [])
                output = ", ".join(h.strip() for h in headers)
            elif cmd_spec.startswith("json_keys:"):
                rel = cmd_spec.split(":", 1)[1]
                target = resolve_workspace_path(self.workspace_dir, rel)
                parsed = json.loads(target.read_text(encoding="utf-8"))
                output = ", ".join(sorted(parsed.keys())) if isinstance(parsed, dict) else ""
            else:
                return VerificationCheckResult(
                    check_type=rule.check_type,
                    target_path=rule.target_path,
                    passed=False,
                    observed_value=None,
                    details=(
                        f"Disallowed diagnostic command '{cmd_spec}'. Arbitrary shell "
                        "execution is forbidden by safety policy."
                    ),
                )
        except Exception as exc:
            return VerificationCheckResult(
                check_type=rule.check_type,
                target_path=rule.target_path,
                passed=False,
                observed_value=None,
                details=f"Diagnostic command '{cmd_spec}' failed: {exc}",
            )

        matched = expected_substr in output
        return VerificationCheckResult(
            check_type=rule.check_type,
            target_path=rule.target_path,
            passed=matched,
            observed_value=output,
            details=(
                f"Diagnostic '{cmd_spec}' output '{output}' contains '{expected_substr}'."
                if matched
                else f"Diagnostic '{cmd_spec}' output '{output}' does NOT contain '{expected_substr}'."
            ),
        )


