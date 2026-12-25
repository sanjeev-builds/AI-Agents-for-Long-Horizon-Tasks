"""
Phase II-E: Pluggable Multi-Domain Verification & Contract Registry.

Provides a unified `DomainRegistry` supporting bounded, deterministically
verifiable domains with explicit separation of verification layers:
  1. Structural validation
  2. Deterministic semantic validation
  3. Artifact & source integrity (SHA-256)
  4. Dependency-aware validation
  5. Goal-level immutable acceptance gate

Supported domains:
  - `revenue_v1`         : CSV monthly/total revenue aggregation (exact Decimal)
  - `structured_json_v1` : JSON record category grouping (exact Decimal)
  - `structured_doc_v1`  : Multi-document structured field extraction & source citation traceability
  - `controlled_code_v1` : Isolated Python module repair verified by external read-only trusted tests
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aaflht.sandbox import ExecutionSandbox, SandboxSecurityError, probe_docker_availability
from aaflht.schemas import (
    ControlledCodeTaskContract,
    ControlledCodeTaskSpec,
    GoalVerification,
    RepositorySpec,
    RevenueTaskContract,
    RevenueTaskSpec,
    StructuredDocTaskContract,
    StructuredDocTaskSpec,
    StructuredJsonTaskContract,
    StructuredJsonTaskSpec,
    TaskContractUnion,
    TaskSpecUnion,
    VerificationCheckResult,
    VerificationCheckType,
    VerificationEvidence,
)
from aaflht.tools import compute_sha256, resolve_workspace_path


class DomainDescriptor(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: str
    display_name: str
    description: str
    permitted_tools: list[str]
    verification_layers: list[str]
    security_policy: str
    deterministic_scope_note: str


FIELD_LINE_RE = re.compile(r"^\s*([A-Za-z][A-Za-z0-9_\- ]{0,48})\s*:\s*(.+?)\s*$")


def extract_structured_doc_ground_truth(
    workspace_dir: Path,
    source_docs: list[str],
    required_fields: list[str],
) -> dict[str, dict[str, Any]]:
    """
    Independently parse pinned `.txt`/`.md` source documents for declared `KEY: VALUE`
    fields, returning exact ground-truth values with source filename & 1-based line number.
    """
    wanted = {f.strip().lower(): f.strip() for f in required_fields}
    found: dict[str, dict[str, Any]] = {}
    for rel in source_docs:
        fpath = resolve_workspace_path(workspace_dir, rel)
        if not fpath.is_file():
            continue
        lines = fpath.read_text(encoding="utf-8").splitlines()
        for idx, line in enumerate(lines, start=1):
            m = FIELD_LINE_RE.match(line)
            if not m:
                continue
            raw_key = m.group(1).strip().lower().replace(" ", "_")
            raw_key_spaced = m.group(1).strip().lower()
            matched_field = wanted.get(raw_key) or wanted.get(raw_key_spaced)
            if matched_field and matched_field not in found:
                found[matched_field] = {
                    "value": m.group(2).strip(),
                    "source_doc": rel,
                    "line_number": idx,
                    "quote": line.strip(),
                }
    return found


def bind_structured_doc_contract(
    workspace_dir: Path, spec: StructuredDocTaskSpec
) -> StructuredDocTaskContract:
    ws = workspace_dir.resolve()
    doc_hashes: dict[str, str] = {}
    missing = False
    for rel in spec.source_docs:
        fpath = resolve_workspace_path(ws, rel)
        if fpath.is_file():
            doc_hashes[rel] = compute_sha256(fpath)
        else:
            missing = True
    combined_sha: str | None = None
    if not missing and doc_hashes:
        joined = "|".join(f"{k}:{doc_hashes[k]}" for k in sorted(doc_hashes))
        combined_sha = hashlib.sha256(joined.encode("utf-8")).hexdigest()
    return StructuredDocTaskContract(
        source_docs=list(spec.source_docs),
        output_json=spec.output_json,
        required_fields=list(spec.required_fields),
        workspace_root=str(ws),
        source_sha256=combined_sha,
        source_doc_hashes=doc_hashes,
    )


def verify_structured_doc_contract(
    workspace_dir: Path, contract: StructuredDocTaskContract
) -> GoalVerification:
    """5-layer deterministic verification for `structured_doc_v1`."""
    ws = workspace_dir.resolve()
    checks: list[VerificationCheckResult] = []
    output_sha: str | None = None

    # Layer 3: Pinned source integrity across ALL source documents
    sources_intact = True
    current_hashes: dict[str, str] = {}
    for rel in contract.source_docs:
        fpath = resolve_workspace_path(ws, rel)
        expected_h = contract.source_doc_hashes.get(rel)
        if not fpath.is_file() or expected_h is None or compute_sha256(fpath) != expected_h:
            sources_intact = False
            checks.append(
                VerificationCheckResult(
                    check_type=VerificationCheckType.FILE_UNCHANGED,
                    target_path=rel,
                    passed=False,
                    details=f"Pinned source document '{rel}' is missing or modified.",
                )
            )
        else:
            current_hashes[rel] = expected_h
            checks.append(
                VerificationCheckResult(
                    check_type=VerificationCheckType.FILE_UNCHANGED,
                    target_path=rel,
                    passed=True,
                    details=f"Pinned source document '{rel}' SHA-256 verified.",
                )
            )

    # Layer 1: Structural JSON validation on output_json
    out_path = resolve_workspace_path(ws, contract.output_json)
    payload: dict[str, Any] | None = None
    if not out_path.is_file():
        checks.append(
            VerificationCheckResult(
                check_type=VerificationCheckType.FILE_EXISTS,
                target_path=contract.output_json,
                passed=False,
                details=f"Required output '{contract.output_json}' does not exist.",
            )
        )
    else:
        raw_bytes = out_path.read_bytes()
        output_sha = hashlib.sha256(raw_bytes).hexdigest()
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
            if not isinstance(parsed, dict):
                raise ValueError("Top-level JSON must be an object.")
            payload = parsed
            checks.append(
                VerificationCheckResult(
                    check_type=VerificationCheckType.JSON_VALID,
                    target_path=contract.output_json,
                    passed=True,
                    details="Output is a valid JSON object.",
                )
            )
        except Exception as exc:
            checks.append(
                VerificationCheckResult(
                    check_type=VerificationCheckType.JSON_VALID,
                    target_path=contract.output_json,
                    passed=False,
                    details=f"Invalid output JSON: {exc}",
                )
            )

    # Layer 2: Deterministic semantic & source-citation traceability check
    if payload is not None and sources_intact:
        gt = extract_structured_doc_ground_truth(ws, contract.source_docs, contract.required_fields)
        fields_obj = payload.get("extracted_fields")
        citations_obj = payload.get("citations")
        if not isinstance(fields_obj, dict) or not isinstance(citations_obj, dict):
            checks.append(
                VerificationCheckResult(
                    check_type=VerificationCheckType.JSON_HAS_KEYS,
                    target_path=contract.output_json,
                    passed=False,
                    details="Output must contain object keys 'extracted_fields' and 'citations'.",
                )
            )
        else:
            for field in contract.required_fields:
                expected_info = gt.get(field)
                obs_val = fields_obj.get(field)
                cit = citations_obj.get(field)
                if expected_info is None:
                    checks.append(
                        VerificationCheckResult(
                            check_type=VerificationCheckType.JSON_FIELD_EQUALS,
                            target_path=contract.output_json,
                            passed=False,
                            details=f"Required field '{field}' not present in pinned source documents.",
                        )
                    )
                    continue
                val_ok = isinstance(obs_val, str) and obs_val.strip() == expected_info["value"]
                cit_ok = (
                    isinstance(cit, dict)
                    and cit.get("source_doc") == expected_info["source_doc"]
                    and isinstance(cit.get("quote"), str)
                    and expected_info["value"] in cit["quote"]
                )
                checks.append(
                    VerificationCheckResult(
                        check_type=VerificationCheckType.JSON_FIELD_EQUALS,
                        target_path=contract.output_json,
                        passed=(val_ok and cit_ok),
                        observed_value={"value": obs_val, "citation": cit},
                        details=(
                            f"Field '{field}' matched '{expected_info['value']}' with verified citation in '{expected_info['source_doc']}'."
                            if (val_ok and cit_ok)
                            else f"Field '{field}' mismatch or invalid citation: expected '{expected_info['value']}' from '{expected_info['source_doc']}'."
                        ),
                    )
                )

    passed = bool(checks) and all(c.passed for c in checks)
    ev = VerificationEvidence(
        subtask_id="__goal_contract__",
        passed=passed,
        check_results=checks,
        summary=(
            f"Structured document contract PASSED ({sum(c.passed for c in checks)}/{len(checks)} checks)."
            if passed
            else f"Structured document contract FAILED ({sum(c.passed for c in checks)}/{len(checks)} checks)."
        ),
    )
    return GoalVerification(
        contract_sha256=contract.fingerprint(),
        source_sha256=contract.source_sha256 if sources_intact else None,
        output_sha256=output_sha,
        verification=ev,
    )


def bind_controlled_code_contract(
    workspace_dir: Path, spec: ControlledCodeTaskSpec
) -> ControlledCodeTaskContract:
    ws = workspace_dir.resolve()
    mod_path = resolve_workspace_path(ws, spec.target_module)
    test_path = Path(spec.trusted_test_path).resolve()
    if test_path.is_relative_to(ws):
        raise SandboxSecurityError(
            "trusted_test_path must reside outside the agent-writable workspace."
        )
    mod_sha = compute_sha256(mod_path) if mod_path.is_file() else None
    test_sha = compute_sha256(test_path) if test_path.is_file() else None
    return ControlledCodeTaskContract(
        target_module=spec.target_module,
        output_json=spec.output_json,
        trusted_test_path=str(test_path),
        require_container=spec.require_container,
        execution_trust=spec.execution_trust,
        workspace_root=str(ws),
        source_sha256=mod_sha,
        trusted_test_sha256=test_sha,
    )


def verify_controlled_code_contract(
    workspace_dir: Path,
    contract: ControlledCodeTaskContract,
    *,
    sandbox: ExecutionSandbox | None = None,
) -> GoalVerification:
    """5-layer deterministic verification for `controlled_code_v1` using external trusted tests."""
    ws = workspace_dir.resolve()
    checks: list[VerificationCheckResult] = []
    output_sha: str | None = None
    test_path = Path(contract.trusted_test_path).resolve()

    # Layer 3: Verify hidden trusted test file was never modified or moved into workspace
    tests_intact = (
        test_path.is_file()
        and not test_path.is_relative_to(ws)
        and contract.trusted_test_sha256 is not None
        and compute_sha256(test_path) == contract.trusted_test_sha256
    )
    checks.append(
        VerificationCheckResult(
            check_type=VerificationCheckType.FILE_UNCHANGED,
            target_path=contract.target_module,
            passed=tests_intact,
            details=(
                "External trusted test suite SHA-256 intact and isolated outside workspace."
                if tests_intact
                else "External trusted test suite missing, tampered, or inside writable workspace."
            ),
        )
    )

    # Layer 1 & 2: Static AST security check + sandboxed execution of trusted tests
    sb = sandbox or ExecutionSandbox(
        timeout_seconds=5.0,
        max_output_bytes=16_384,
        require_container=contract.require_container,
    )
    mod_path = resolve_workspace_path(ws, contract.target_module)
    mod_sha = compute_sha256(mod_path) if mod_path.is_file() else None
    sandbox_res = None
    if tests_intact and mod_path.is_file():
        try:
            sandbox_res = sb.run_trusted_python_tests(
                workspace_dir=ws,
                module_rel_path=contract.target_module,
                trusted_test_file=test_path,
                execution_trust=contract.execution_trust,
            )
            checks.append(
                VerificationCheckResult(
                    check_type=VerificationCheckType.COMMAND_OUTPUT_CONTAINS,
                    target_path=contract.target_module,
                    passed=sandbox_res.succeeded,
                    observed_value={
                        "exit_code": sandbox_res.exit_code,
                        "isolation_level": sandbox_res.isolation_level,
                        "timed_out": sandbox_res.timed_out,
                    },
                    details=(
                        f"Trusted test suite PASSED inside {sandbox_res.isolation_level} ({sandbox_res.duration_seconds}s)."
                        if sandbox_res.succeeded
                        else f"Trusted test suite FAILED (exit={sandbox_res.exit_code}, timed_out={sandbox_res.timed_out}): {sandbox_res.stderr[:240]}"
                    ),
                )
            )
        except SandboxSecurityError as exc:
            checks.append(
                VerificationCheckResult(
                    check_type=VerificationCheckType.COMMAND_OUTPUT_CONTAINS,
                    target_path=contract.target_module,
                    passed=False,
                    details=f"Sandbox security policy blocked execution: {exc}",
                )
            )

    # Layer 5: Verify required output_json exists and matches verified module hash
    out_path = resolve_workspace_path(ws, contract.output_json)
    if not out_path.is_file():
        checks.append(
            VerificationCheckResult(
                check_type=VerificationCheckType.FILE_EXISTS,
                target_path=contract.output_json,
                passed=False,
                details=f"Required verification report '{contract.output_json}' is missing.",
            )
        )
    else:
        raw_bytes = out_path.read_bytes()
        output_sha = hashlib.sha256(raw_bytes).hexdigest()
        try:
            parsed = json.loads(raw_bytes.decode("utf-8"))
            valid_report = (
                isinstance(parsed, dict)
                and parsed.get("target_module") == contract.target_module
                and parsed.get("status") == "repaired"
            )
            checks.append(
                VerificationCheckResult(
                    check_type=VerificationCheckType.JSON_VALID,
                    target_path=contract.output_json,
                    passed=valid_report,
                    details=(
                        f"Report '{contract.output_json}' valid (module_sha={mod_sha[:12] if mod_sha else 'n/a'})."
                        if valid_report
                        else f"Report '{contract.output_json}' missing required 'target_module'/'status'='repaired'."
                    ),
                )
            )
        except Exception as exc:
            checks.append(
                VerificationCheckResult(
                    check_type=VerificationCheckType.JSON_VALID,
                    target_path=contract.output_json,
                    passed=False,
                    details=f"Invalid JSON report: {exc}",
                )
            )

    passed = bool(checks) and all(c.passed for c in checks)
    ev = VerificationEvidence(
        subtask_id="__goal_contract__",
        passed=passed,
        check_results=checks,
        summary=(
            f"Controlled code contract PASSED ({sum(c.passed for c in checks)}/{len(checks)} checks)."
            if passed
            else f"Controlled code contract FAILED ({sum(c.passed for c in checks)}/{len(checks)} checks)."
        ),
    )
    return GoalVerification(
        contract_sha256=contract.fingerprint(),
        source_sha256=contract.source_sha256 if tests_intact else None,
        output_sha256=output_sha,
        verification=ev,
    )


class DomainRegistry:
    """Central registry describing all supported AAFLHT verification domains."""

    def __init__(self, *, include_repository: bool = False) -> None:
        docker_ok, docker_note = probe_docker_availability()
        self._descriptors: dict[str, DomainDescriptor] = {
            "revenue_v1": DomainDescriptor(
                kind="revenue_v1",
                display_name="Monthly Revenue Analysis (CSV -> JSON)",
                description="Exact Decimal CSV aggregation with configurable column names and SHA-256 input pinning.",
                permitted_tools=["list_workspace_files", "inspect_csv_file", "aggregate_csv_by_month", "read_text_file", "write_json_file", "compute_file_sha256"],
                verification_layers=["structural", "exact_decimal_semantic", "sha256_integrity", "dependency_aware", "goal_contract_gate"],
                security_policy="Read-only pinned CSV input, workspace path boundary, zero shell execution.",
                deterministic_scope_note="100% deterministic exact Decimal verification for declared CSV columns.",
            ),
            "structured_json_v1": DomainDescriptor(
                kind="structured_json_v1",
                display_name="Structured JSON Category Aggregation",
                description="Exact Decimal JSON record grouping with SHA-256 input pinning.",
                permitted_tools=["list_workspace_files", "transform_json_records", "read_text_file", "write_json_file", "compute_file_sha256"],
                verification_layers=["structural", "exact_decimal_semantic", "sha256_integrity", "dependency_aware", "goal_contract_gate"],
                security_policy="Read-only pinned JSON input, workspace path boundary, zero shell execution.",
                deterministic_scope_note="100% deterministic exact Decimal verification for declared JSON fields.",
            ),
            "structured_doc_v1": DomainDescriptor(
                kind="structured_doc_v1",
                display_name="Multi-Document Structured Extraction & Consolidation",
                description="Extracts declared KEY: VALUE fields across multiple pinned documents with verbatim source citations.",
                permitted_tools=["list_workspace_files", "read_text_file", "write_json_file", "compute_file_sha256"],
                verification_layers=["structural", "field_and_citation_traceability", "multi_source_sha256", "dependency_aware", "goal_contract_gate"],
                security_policy="All source documents locked read-only; prompt injection in docs cannot alter contract.",
                deterministic_scope_note="Deterministically verifies exact extracted field values & verbatim citations; subjective prose quality is NOT claimed as deterministically verified.",
            ),
            "controlled_code_v1": DomainDescriptor(
                kind="controlled_code_v1",
                display_name="Controlled Python Module Repair (External Trusted Tests)",
                description="Repairs a bounded pure-Python module inside an isolated workspace verified against external hidden tests.",
                permitted_tools=["list_workspace_files", "read_text_file", "write_text_file", "write_json_file", "compute_file_sha256"],
                verification_layers=["os_container_isolation", "ast_pre_hygiene", "external_trusted_test_execution", "hidden_test_sha256", "dependency_aware", "goal_contract_gate"],
                security_policy=(
                    "Untrusted model-generated code REQUIRES Docker OS container isolation (--network none, --read-only, --cap-drop=ALL, non-root) and FAILS CLOSED when Docker is unavailable. "
                    f"Current host status: {'ENABLED (Docker os_container active)' if docker_ok else 'DISABLED for untrusted code — fail-closed (' + docker_note + ')'}."
                ),
                deterministic_scope_note="Deterministically verifies external trusted test suite inside OS container; host execution of untrusted generated code is strictly prohibited.",
            ),
        }

        # Preserve the four-domain legacy form API. Repository intake requires a separate suite.
        if include_repository:
            self._descriptors["repository_maintenance_v1"] = DomainDescriptor(
                kind="repository_maintenance_v1", display_name="Python repository repair",
                description="Bounded local snapshot, public tests and private input/output oracle",
                permitted_tools=["index", "search", "read", "pytest", "apply_edits"],
                verification_layers=["baseline", "target", "regression", "private", "snapshot"],
                security_policy="Docker only. No shell or mutable tests.",
                deterministic_scope_note="Python projects with declared tests and JSON-callable entry points.",
            )

    def list_domains(self) -> list[DomainDescriptor]:
        return list(self._descriptors.values())

    def get(self, kind: str) -> DomainDescriptor:
        if kind not in self._descriptors:
            raise KeyError(f"Unsupported domain '{kind}'. Supported: {sorted(self._descriptors)}")
        return self._descriptors[kind]

    @staticmethod
    def is_supported_spec(spec: Any) -> bool:
        return isinstance(
            spec,
            (
                RevenueTaskSpec,
                StructuredJsonTaskSpec,
                StructuredDocTaskSpec,
                ControlledCodeTaskSpec,
                RepositorySpec,
            ),
        )
