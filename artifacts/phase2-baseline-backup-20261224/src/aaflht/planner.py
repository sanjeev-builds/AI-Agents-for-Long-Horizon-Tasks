"""
Dynamic LLM Planner / Task Manager for AAFLHT.

Why this module exists:
-----------------------
Following PLAN-AND-ACT (ICML 2025) and LongHorizon-Harness (2026), planning
is strictly separated from execution and verification:
  1. The Planner translates a high-level natural-language user goal into an
     ordered sequence of `SubtaskSpec`s (`TaskPlan`), each equipped with
     deterministic, machine-checkable `VerificationRule` acceptance criteria.
  2. Safety by design: The Planner has NO access to file-modification tools,
     shell execution, or the mutable `TaskStateStore`. It only communicates with
     the `LLMClientProtocol` and returns a validated `TaskPlan` data object.
  3. Defense-in-depth validation: Beyond Pydantic schema validation (which
     automatically rejects unsupported verification check types), `validate_plan()`
     enforces semantic and workspace-safety rules:
       - Unique subtask IDs.
       - Syntactic workspace-relative path validation (`is_safe_workspace_relative_path`).
         Note: Because the Planner is stateless and does not touch the disk, this
         lexical check is the first line of defense; runtime tools (Executor and
         Verifier) MUST independently enforce workspace boundaries via
         `Path.resolve().is_relative_to(workspace_dir.resolve())` to prevent
         symlink/junction escapes or unsafe runtime tool arguments.
       - Well-formed `expected_value` parameters for each `VerificationCheckType`.
       - Meaningful acceptance criteria: rejects plans whose acceptance criteria
         only check `file_exists` without verifying file content or JSON structure.
"""

from __future__ import annotations

import json
from pathlib import PurePath

from aaflht.llm_client import LLMClientProtocol
from aaflht.schemas import (
    RequirementStatus,
    TaskPlan,
    TaskState,
    VerificationCheckType,
    VerificationRule,
)


class PlanValidationError(Exception):
    """Raised when an LLM-generated `TaskPlan` violates safety or semantic rules."""


CONTENT_VERIFICATION_CHECKS: frozenset[VerificationCheckType] = frozenset(
    {
        VerificationCheckType.FILE_CONTAINS,
        VerificationCheckType.JSON_VALID,
        VerificationCheckType.JSON_HAS_KEYS,
        VerificationCheckType.JSON_FIELD_EQUALS,
        VerificationCheckType.COMMAND_OUTPUT_CONTAINS,
        VerificationCheckType.FILE_UNCHANGED,
    }
)


PLANNER_SYSTEM_PROMPT = """You are the Task Planner in a modular Long-Horizon AI Agent system (PLAN -> EXECUTE -> VERIFY -> REMEMBER -> REPLAN).

Your sole responsibility is to decompose a user's natural-language goal into a logical sequence of executable subtasks (`TaskPlan`), where every subtask includes deterministic, read-only acceptance criteria (`acceptance_criteria`).

CRITICAL ARCHITECTURAL RULES:
1. Keep plans concise (2 to 4 subtasks) and directly aligned with the user's goal.
2. Give each subtask a unique ID: "subtask_1", "subtask_2", etc.
3. Every subtask MUST have at least one `VerificationRule` in `acceptance_criteria`.
4. MEANINGFUL VERIFICATION REQUIRED: Do NOT rely only on "file_exists". At least one subtask MUST verify the actual content or structure of the output (for example, using "json_valid" and "json_has_keys" or "file_contains").
5. You may ONLY use these exact `check_type` values and MUST provide the required `expected_value` type:
   - "file_exists": `expected_value` MUST be null.
   - "json_valid": `expected_value` MUST be null.
   - "file_contains": `expected_value` MUST be a non-empty string (e.g. "total_revenue").
   - "json_has_keys": `expected_value` MUST be a non-empty list of strings (e.g. ["total_revenue", "monthly_breakdown"]).
   - "json_field_equals": `expected_value` MUST be an object with "field" and "value" (e.g. {"field": "status", "value": "ok"}).
   - "command_output_contains": `expected_value` MUST be a non-empty string.
   - "file_unchanged": `expected_value` MUST be a non-empty SHA-256 hex string.
6. All `target_path` values MUST be safe relative workspace filenames (e.g. "sales.csv", "monthly_revenue.json"). NEVER use "../", leading slashes, or drive letters like "C:\\".
7. Output ONLY valid JSON matching the requested schema.

EXAMPLE OUTPUT FORMAT:
{
  "plan_version": 1,
  "goal_summary": "Read sales.csv, calculate monthly revenue, and write monthly_revenue.json.",
  "reasoning": "First inspect sales.csv, then compute monthly revenue and write a verified JSON report.",
  "subtasks": [
    {
      "subtask_id": "subtask_1",
      "title": "Inspect input sales CSV",
      "description": "Verify sales.csv exists in the workspace and read its records.",
      "acceptance_criteria": [
        {
          "check_type": "file_exists",
          "target_path": "sales.csv",
          "expected_value": null,
          "description": "Input sales.csv must exist in the workspace."
        }
      ]
    },
    {
      "subtask_id": "subtask_2",
      "title": "Calculate monthly revenue and write JSON report",
      "description": "Aggregate monthly revenue from sales.csv and write monthly_revenue.json containing total_revenue and monthly_breakdown.",
      "acceptance_criteria": [
        {
          "check_type": "file_exists",
          "target_path": "monthly_revenue.json",
          "expected_value": null,
          "description": "Output report file must exist."
        },
        {
          "check_type": "json_valid",
          "target_path": "monthly_revenue.json",
          "expected_value": null,
          "description": "monthly_revenue.json must be valid JSON."
        },
        {
          "check_type": "json_has_keys",
          "target_path": "monthly_revenue.json",
          "expected_value": ["total_revenue", "monthly_breakdown"],
          "description": "Report must contain total_revenue and monthly_breakdown keys."
        }
      ]
    }
  ]
}
"""


def is_safe_workspace_relative_path(path_str: str) -> bool:
    """
    Perform lexical (stateless) validation that `path_str` is a safe relative
    path inside the workspace without path traversal (`..`), root slashes,
    control characters, or Windows drive letters (`:`).

    Architectural Note (Defense-in-Depth):
    --------------------------------------
    Because the Planner is deliberately isolated from the filesystem, this check
    operates purely on path syntax (`PurePath`). It catches invalid or adversarial
    paths in LLM-generated plans early (fail-fast). However, runtime components
    (Executor tools and Independent Verifier) MUST independently resolve paths
    against the physical workspace root (`Path.resolve().is_relative_to(...)`)
    to guard against symlink escapes and runtime tool arguments.
    """
    cleaned = path_str.strip()
    if not cleaned or "\x00" in cleaned:
        return False
    if cleaned.startswith(("/", "\\", "~")) or ":" in cleaned:
        return False
    normalized = cleaned.replace("\\", "/")
    pure = PurePath(normalized)
    if pure.is_absolute():
        return False
    if any(part in ("..", "") for part in pure.parts):
        return False
    if normalized in (".", "./"):
        return False
    return True


def validate_verification_rule(rule: VerificationRule, subtask_id: str) -> None:
    """
    Validate that a `VerificationRule` uses a safe workspace-relative `target_path`
    and that `expected_value` matches the requirements of `rule.check_type`.
    """
    if not is_safe_workspace_relative_path(rule.target_path):
        raise PlanValidationError(
            f"Subtask '{subtask_id}' contains unsafe or non-relative target_path "
            f"'{rule.target_path}'. Path traversal and absolute paths are forbidden."
        )

    ctype = rule.check_type
    val = rule.expected_value

    if ctype in (VerificationCheckType.FILE_CONTAINS, VerificationCheckType.COMMAND_OUTPUT_CONTAINS):
        if not isinstance(val, str) or not val.strip():
            raise PlanValidationError(
                f"Subtask '{subtask_id}' rule '{ctype.value}' requires a non-empty string "
                f"in expected_value, got: {val!r}"
            )

    elif ctype == VerificationCheckType.FILE_UNCHANGED:
        if not isinstance(val, str) or not val.strip():
            raise PlanValidationError(
                f"Subtask '{subtask_id}' rule 'file_unchanged' requires a non-empty SHA-256 "
                f"hash string in expected_value, got: {val!r}"
            )

    elif ctype == VerificationCheckType.JSON_HAS_KEYS:
        if (
            not isinstance(val, list)
            or len(val) == 0
            or not all(isinstance(k, str) and k.strip() for k in val)
        ):
            raise PlanValidationError(
                f"Subtask '{subtask_id}' rule 'json_has_keys' requires a non-empty list of "
                f"string key names in expected_value, got: {val!r}"
            )

    elif ctype == VerificationCheckType.JSON_FIELD_EQUALS:
        if (
            not isinstance(val, dict)
            or "field" not in val
            or "value" not in val
            or not isinstance(val["field"], str)
            or not val["field"].strip()
        ):
            raise PlanValidationError(
                f"Subtask '{subtask_id}' rule 'json_field_equals' requires expected_value to be "
                f"a dict with non-empty 'field' (str) and 'value' keys, got: {val!r}"
            )


def validate_plan(plan: TaskPlan, *, require_content_check: bool = True) -> TaskPlan:
    """
    Perform post-schema semantic and safety validation on a `TaskPlan`.

    Enforces:
    1. No duplicate `subtask_id`s across the plan.
    2. Every `VerificationRule` passes `validate_verification_rule` (safe relative
       path + valid `expected_value`).
    3. Meaningful acceptance criteria (`require_content_check=True`): Across the
       plan, at least one acceptance criterion must inspect file content or JSON
       structure (`CONTENT_VERIFICATION_CHECKS`), not merely `file_exists`.
    """
    seen_ids: set[str] = set()
    has_content_check = False

    for subtask in plan.subtasks:
        if subtask.subtask_id in seen_ids:
            raise PlanValidationError(
                f"Duplicate subtask_id '{subtask.subtask_id}' detected in TaskPlan."
            )
        seen_ids.add(subtask.subtask_id)

        for rule in subtask.acceptance_criteria:
            validate_verification_rule(rule, subtask.subtask_id)
            if rule.check_type in CONTENT_VERIFICATION_CHECKS:
                has_content_check = True

    if require_content_check and not has_content_check:
        raise PlanValidationError(
            "TaskPlan acceptance criteria are insufficient: all criteria only check "
            "'file_exists'. At least one criterion must verify content or structure "
            "(e.g., 'json_valid', 'json_has_keys', 'json_field_equals', or 'file_contains')."
        )

    # Phase 03: Validate optional dependency graph (`depends_on`) for unknown refs & cycles.
    dep_map: dict[str, list[str]] = {}
    for subtask in plan.subtasks:
        for dep in subtask.depends_on:
            if dep == subtask.subtask_id:
                raise PlanValidationError(
                    f"Subtask '{subtask.subtask_id}' cannot depend on itself."
                )
            if dep not in seen_ids:
                raise PlanValidationError(
                    f"Subtask '{subtask.subtask_id}' declares unknown dependency '{dep}'."
                )
        dep_map[subtask.subtask_id] = list(subtask.depends_on)

    visiting: set[str] = set()
    visited: set[str] = set()

    def _dfs(node: str) -> None:
        if node in visiting:
            raise PlanValidationError(
                f"Circular dependency detected involving subtask '{node}'."
            )
        if node in visited:
            return
        visiting.add(node)
        for dep in dep_map.get(node, ()):
            _dfs(dep)
        visiting.remove(node)
        visited.add(node)

    for sid in seen_ids:
        _dfs(sid)

    return plan


class Planner:
    """
    Stateless LLM-driven Task Planner.

    Note: The Planner holds a reference ONLY to `llm_client`. It cannot execute
    tools, touch the filesystem, or mutate `TaskStateStore`.
    """

    def __init__(self, llm_client: LLMClientProtocol) -> None:
        self.llm_client = llm_client

    def create_plan(
        self,
        user_goal: str,
        workspace_files: list[str] | None = None,
        known_facts: dict | None = None,
    ) -> TaskPlan:
        """
        Generate and validate an initial `TaskPlan` (version 1) for `user_goal`.
        """
        if not user_goal or not user_goal.strip():
            raise ValueError("user_goal must be a non-empty string.")

        files_context = (
            ", ".join(workspace_files) if workspace_files else "(workspace is currently empty)"
        )
        user_prompt = (
            f"USER GOAL:\n{user_goal.strip()}\n\n"
            f"VERIFIED INPUT METADATA (use these column names, never guess):\n{json.dumps(known_facts or {})}\n\n"
            f"AVAILABLE WORKSPACE FILES:\n{files_context}\n\n"
            "Generate a structured TaskPlan (plan_version=1) with subtasks and "
            "deterministic acceptance_criteria. Remember: include content/structure "
            "verification checks (such as json_valid and json_has_keys), not only file_exists."
        )

        plan = self.llm_client.generate_structured(
            system_prompt=PLANNER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=TaskPlan,
            temperature=0.0,
        )
        plan.plan_version = 1
        return validate_plan(plan)

    def replan(
        self,
        state_snapshot: TaskState,
        trigger_reason: str,
        workspace_files: list[str] | None = None,
    ) -> TaskPlan:
        """
        Generate an updated `TaskPlan` when triggered by repeated verification
        failure, an Executor blocker, or newly discovered facts.

        Accepts a read-only `TaskState` snapshot so already `COMPLETED` subtasks
        and discovered `facts` inform the revised plan.
        """
        if not trigger_reason or not trigger_reason.strip():
            raise ValueError("trigger_reason must be a non-empty string for replanning.")

        completed_subtasks = [
            {
                "subtask_id": req.subtask_id,
                "title": req.title,
                "status": req.status.value,
            }
            for req in state_snapshot.requirements.values()
            if req.status == RequirementStatus.COMPLETED
        ]
        incomplete_subtasks = [
            {
                "subtask_id": req.subtask_id,
                "title": req.title,
                "status": req.status.value,
                "attempts": req.attempts,
                "reported_blocker": bool(req.blocker_reason),
                "last_verification_summary": (
                    req.verification_evidence.summary if req.verification_evidence else None
                ),
            }
            for req in state_snapshot.requirements.values()
            if req.status != RequirementStatus.COMPLETED
        ]

        files_context = (
            ", ".join(workspace_files) if workspace_files else "(none reported)"
        )
        next_version = state_snapshot.plan_version + 1

        user_prompt = (
            f"USER GOAL:\n{state_snapshot.user_goal}\n\n"
            f"REPLANNING TRIGGER REASON:\n{trigger_reason.strip()}\n\n"
            f"ALREADY VERIFIED & COMPLETED SUBTASKS (preserve their subtask_ids if kept):\n"
            f"{json.dumps(completed_subtasks, indent=2)}\n\n"
            f"INCOMPLETE / FAILED SUBTASKS:\n"
            f"{json.dumps(incomplete_subtasks, indent=2)}\n\n"
            f"DISCOVERED FACTS:\n"
            f"{json.dumps(state_snapshot.verified_facts, indent=2)}\n\n"
            f"CURRENT WORKSPACE FILES:\n{files_context}\n\n"
            f"Generate an updated TaskPlan with plan_version={next_version} that resolves "
            "the failure or blocker using only supported verification check types."
        )

        plan = self.llm_client.generate_structured(
            system_prompt=PLANNER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=TaskPlan,
            temperature=0.0,
        )
        plan.plan_version = next_version
        return validate_plan(plan)
