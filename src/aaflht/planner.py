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
    MilestonePlan,
    MilestoneRecord,
    MilestoneRefinement,
    MilestoneSpec,
    RequirementStatus,
    SubtaskSpec,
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
6. All `target_path` values MUST be safe relative workspace filenames (e.g. "sales.csv", "monthly_revenue.json", "records.json", "category_summary.json"). NEVER use "../", leading slashes, or drive letters like "C:\\".
7. DOMAIN-SPECIFIC OUTPUT SCHEMAS (align acceptance_criteria keys strictly with `task_acceptance_contract.kind` in VERIFIED INPUT METADATA):
   - For `revenue_v1` (CSV -> JSON via `aggregate_csv_by_month`): output JSON contains `["source_csv", "row_count", "total_revenue", "monthly_breakdown"]`.
   - For `structured_json_v1` (JSON -> JSON via `transform_json_records`): output JSON contains `["source_json", "record_count", "total_value", "summary_by_category"]` (NEVER ask for `"total_revenue"` or `"categories"`!).
   - For `structured_doc_v1` (multi-doc extraction): output JSON contains `["extracted_fields", "citations"]`.
   - For `controlled_code_v1` (controlled code repair): output JSON contains `["target_module", "status"]`.
8. Input-inspection subtasks MUST be read-only (inspect/read the source file ONLY; never instruct modifying or overwriting source inputs).
9. Output ONLY valid JSON matching the requested schema.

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


def _validate_dag(nodes: set[str], edges: dict[str, list[str]], label: str) -> None:
    """Validate dependency references and check acyclicity via DFS."""
    for node, deps in edges.items():
        for dep in deps:
            if dep == node:
                raise PlanValidationError(f"{label} '{node}' cannot depend on itself.")
            if dep not in nodes:
                raise PlanValidationError(
                    f"{label} '{node}' declares unknown dependency '{dep}'."
                )

    visiting: set[str] = set()
    visited: set[str] = set()

    def _dfs(node: str) -> None:
        if node in visiting:
            raise PlanValidationError(
                f"Circular dependency detected involving {label.lower()} '{node}'."
            )
        if node in visited:
            return
        visiting.add(node)
        for dep in edges.get(node, ()):
            _dfs(dep)
        visiting.remove(node)
        visited.add(node)

    for nid in nodes:
        _dfs(nid)


def _milestone_ancestors(milestone_id: str, edges: dict[str, list[str]]) -> set[str]:
    ancestors: set[str] = set()
    stack = list(edges.get(milestone_id, ()))
    while stack:
        cur = stack.pop()
        if cur not in ancestors:
            ancestors.add(cur)
            stack.extend(edges.get(cur, ()))
    return ancestors


def _detect_conflicting_criteria(subtasks: list[SubtaskSpec]) -> None:
    """Reject plans with contradictory deterministic acceptance criteria on the same target."""
    field_expectations: dict[tuple[str, str], tuple[str, str]] = {}
    unchanged_hashes: dict[str, tuple[str, str]] = {}

    for st in subtasks:
        for rule in st.acceptance_criteria:
            norm_path = PurePath(rule.target_path.strip().replace("\\", "/")).as_posix()
            if rule.check_type == VerificationCheckType.JSON_FIELD_EQUALS and isinstance(rule.expected_value, dict):
                key = (norm_path, str(rule.expected_value.get("field", "")))
                val_json = json.dumps(rule.expected_value.get("value"), sort_keys=True)
                prev = field_expectations.get(key)
                if prev is not None and prev[0] != val_json:
                    raise PlanValidationError(
                        f"Conflicting acceptance criteria on '{norm_path}' field '{key[1]}': "
                        f"subtask '{prev[1]}' expects {prev[0]} while '{st.subtask_id}' expects {val_json}."
                    )
                field_expectations[key] = (val_json, st.subtask_id)
            elif rule.check_type == VerificationCheckType.FILE_UNCHANGED and isinstance(rule.expected_value, str):
                h = rule.expected_value.strip().lower()
                prev = unchanged_hashes.get(norm_path)
                if prev is not None and prev[0] != h:
                    raise PlanValidationError(
                        f"Conflicting file_unchanged hashes on '{norm_path}' between "
                        f"'{prev[1]}' and '{st.subtask_id}'."
                    )
                unchanged_hashes[norm_path] = (h, st.subtask_id)


def validate_milestone_plan(
    plan: MilestonePlan,
    *,
    required_deliverables: list[str] | None = None,
) -> MilestonePlan:
    """Validate a high-level progressive `MilestonePlan`."""
    seen_m: set[str] = set()
    m_edges: dict[str, list[str]] = {}
    required_count = 0
    required_targets: set[str] = set()

    for m in plan.milestones:
        if m.milestone_id in seen_m:
            raise PlanValidationError(f"Duplicate milestone_id '{m.milestone_id}' detected.")
        seen_m.add(m.milestone_id)
        m_edges[m.milestone_id] = list(m.depends_on)
        if m.required:
            required_count += 1
        for dpath in m.expected_deliverables:
            if not is_safe_workspace_relative_path(dpath):
                raise PlanValidationError(
                    f"Milestone '{m.milestone_id}' has unsafe expected_deliverable '{dpath}'."
                )
            if m.required:
                required_targets.add(PurePath(dpath.strip().replace("\\", "/")).as_posix())

    if required_count == 0:
        raise PlanValidationError("MilestonePlan must contain at least one required milestone.")

    _validate_dag(seen_m, m_edges, "Milestone")

    # A required milestone cannot depend on an optional milestone
    m_by_id = {m.milestone_id: m for m in plan.milestones}
    for m in plan.milestones:
        if m.required:
            for dep in m.depends_on:
                if not m_by_id[dep].required:
                    raise PlanValidationError(
                        f"Required milestone '{m.milestone_id}' cannot depend on optional milestone '{dep}'."
                    )

    if required_deliverables:
        for req_deliv in required_deliverables:
            norm = PurePath(req_deliv.strip().replace("\\", "/")).as_posix()
            if norm not in required_targets:
                raise PlanValidationError(
                    f"MilestonePlan omits required deliverable '{norm}' from required milestones."
                )

    return plan


def validate_plan(
    plan: TaskPlan,
    *,
    require_content_check: bool = True,
    required_deliverables: list[str] | None = None,
) -> TaskPlan:
    """
    Perform post-schema semantic and safety validation on a flat or hierarchical `TaskPlan`.

    Enforces:
    1. Valid milestone hierarchy (unique IDs, acyclic milestone DAG, safe deliverables).
    2. Unique `subtask_id`s and valid parent `milestone_id` references.
    3. Safe relative workspace paths on criteria and `artifact_dependencies`.
    4. Acyclic subtask dependency DAG (`depends_on`), cross-milestone order consistency,
       and no required subtask depending on an optional subtask.
    5. No conflicting acceptance criteria across subtasks.
    6. At least one required subtask, meaningful content/structure checks, and no
       goal omission or optional substitution for `required_deliverables`.
    """
    milestone_by_id: dict[str, MilestoneSpec] = {}
    m_edges: dict[str, list[str]] = {}
    if plan.milestones:
        for m in plan.milestones:
            if m.milestone_id in milestone_by_id:
                raise PlanValidationError(
                    f"Duplicate milestone_id '{m.milestone_id}' detected in TaskPlan."
                )
            milestone_by_id[m.milestone_id] = m
            m_edges[m.milestone_id] = list(m.depends_on)
            for dpath in m.expected_deliverables:
                if not is_safe_workspace_relative_path(dpath):
                    raise PlanValidationError(
                        f"Milestone '{m.milestone_id}' contains unsafe deliverable path '{dpath}'."
                    )
        _validate_dag(set(milestone_by_id.keys()), m_edges, "Milestone")
        for m in plan.milestones:
            if m.required:
                for dep in m.depends_on:
                    if not milestone_by_id[dep].required:
                        raise PlanValidationError(
                            f"Required milestone '{m.milestone_id}' cannot depend on optional milestone '{dep}'."
                        )

    seen_ids: set[str] = set()
    subtask_by_id: dict[str, SubtaskSpec] = {}
    has_content_check = False
    has_required_subtask = False
    required_criteria_targets: set[str] = set()

    for subtask in plan.subtasks:
        if subtask.subtask_id in seen_ids:
            raise PlanValidationError(
                f"Duplicate subtask_id '{subtask.subtask_id}' detected in TaskPlan."
            )
        if subtask.subtask_id in milestone_by_id:
            raise PlanValidationError(
                f"Subtask ID '{subtask.subtask_id}' collides with milestone_id."
            )
        seen_ids.add(subtask.subtask_id)
        subtask_by_id[subtask.subtask_id] = subtask

        if subtask.milestone_id is not None:
            if subtask.milestone_id not in milestone_by_id:
                raise PlanValidationError(
                    f"Subtask '{subtask.subtask_id}' references unknown parent milestone_id '{subtask.milestone_id}'."
                )
            parent_m = milestone_by_id[subtask.milestone_id]
            if subtask.required and not parent_m.required:
                raise PlanValidationError(
                    f"Required subtask '{subtask.subtask_id}' cannot belong to optional milestone '{parent_m.milestone_id}'."
                )

        if subtask.required:
            has_required_subtask = True

        for art_dep in subtask.artifact_dependencies:
            if not is_safe_workspace_relative_path(art_dep):
                raise PlanValidationError(
                    f"Subtask '{subtask.subtask_id}' has unsafe artifact_dependency '{art_dep}'."
                )

        for rule in subtask.acceptance_criteria:
            validate_verification_rule(rule, subtask.subtask_id)
            if rule.check_type in CONTENT_VERIFICATION_CHECKS:
                has_content_check = True
            if subtask.required:
                required_criteria_targets.add(
                    PurePath(rule.target_path.strip().replace("\\", "/")).as_posix()
                )

    if not has_required_subtask:
        raise PlanValidationError(
            "TaskPlan must contain at least one required subtask; optional tasks cannot substitute for required goals."
        )

    if require_content_check and not has_content_check:
        raise PlanValidationError(
            "TaskPlan acceptance criteria are insufficient: all criteria only check "
            "'file_exists'. At least one criterion must verify content or structure "
            "(e.g., 'json_valid', 'json_has_keys', 'json_field_equals', or 'file_contains')."
        )

    _detect_conflicting_criteria(plan.subtasks)

    dep_map = {st.subtask_id: list(st.depends_on) for st in plan.subtasks}
    _validate_dag(seen_ids, dep_map, "Subtask")

    # Enforce required-vs-optional and cross-milestone ordering consistency
    for subtask in plan.subtasks:
        for dep in subtask.depends_on:
            dep_st = subtask_by_id[dep]
            if subtask.required and not dep_st.required:
                raise PlanValidationError(
                    f"Unsatisfiable dependency: required subtask '{subtask.subtask_id}' "
                    f"cannot depend on optional subtask '{dep}'."
                )
            if (
                subtask.milestone_id
                and dep_st.milestone_id
                and subtask.milestone_id != dep_st.milestone_id
            ):
                # dep's milestone cannot depend on subtask's milestone (inverted hierarchy)
                if subtask.milestone_id in _milestone_ancestors(dep_st.milestone_id, m_edges):
                    raise PlanValidationError(
                        f"Cross-milestone dependency cycle: subtask '{subtask.subtask_id}' "
                        f"(milestone '{subtask.milestone_id}') depends on '{dep}' "
                        f"(milestone '{dep_st.milestone_id}'), which transitively depends on '{subtask.milestone_id}'."
                    )

    if required_deliverables:
        for deliv in required_deliverables:
            norm = PurePath(deliv.strip().replace("\\", "/")).as_posix()
            if norm not in required_criteria_targets:
                raise PlanValidationError(
                    f"Goal omission detected: required deliverable '{norm}' is not covered "
                    "by any required subtask acceptance criterion."
                )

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

    def create_milestone_plan(
        self,
        user_goal: str,
        workspace_files: list[str] | None = None,
        known_facts: dict | None = None,
        required_deliverables: list[str] | None = None,
    ) -> MilestonePlan:
        """Progressive Phase II-A planning: establish validated high-level milestones first."""
        if not user_goal or not user_goal.strip():
            raise ValueError("user_goal must be a non-empty string.")
        files_context = ", ".join(workspace_files) if workspace_files else "(workspace is currently empty)"
        user_prompt = (
            f"USER GOAL:\n{user_goal.strip()}\n\n"
            f"VERIFIED INPUT METADATA:\n{json.dumps(known_facts or {})}\n\n"
            f"AVAILABLE WORKSPACE FILES:\n{files_context}\n\n"
            "Generate a high-level MilestonePlan (plan_version=1) containing ordered milestones "
            "with dependencies (`depends_on`) and `expected_deliverables`, without expanding "
            "all detailed low-level subtasks yet."
        )
        mplan = self.llm_client.generate_structured(
            system_prompt=PLANNER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=MilestonePlan,
            temperature=0.0,
        )
        mplan.plan_version = 1
        return validate_milestone_plan(mplan, required_deliverables=required_deliverables)

    def refine_milestone(
        self,
        milestone: MilestoneRecord,
        state_snapshot: TaskState,
        workspace_files: list[str] | None = None,
    ) -> list[SubtaskSpec]:
        """Progressive Phase II-A planning: expand ONE ready milestone into bounded subtasks."""
        completed_summary = [
            {"subtask_id": r.subtask_id, "milestone_id": r.milestone_id, "title": r.title}
            for r in state_snapshot.requirements.values()
            if r.status == RequirementStatus.COMPLETED
        ]
        verified_artifacts = sorted(
            path for path, art in state_snapshot.artifacts.items() if art.verified
        )
        user_prompt = (
            f"USER GOAL:\n{state_snapshot.user_goal}\n\n"
            f"MILESTONE TO REFINE:\n{milestone.model_dump_json(indent=2)}\n\n"
            f"COMPLETED SUBTASKS (already verified; do not repeat):\n{json.dumps(completed_summary)}\n\n"
            f"VERIFIED ARTIFACTS:\n{json.dumps(verified_artifacts)}\n\n"
            f"WORKSPACE FILES:\n{', '.join(workspace_files or [])}\n\n"
            f"Expand milestone '{milestone.milestone_id}' into bounded executable subtasks "
            f"(every subtask must set milestone_id='{milestone.milestone_id}')."
        )
        refinement = self.llm_client.generate_structured(
            system_prompt=PLANNER_SYSTEM_PROMPT,
            user_prompt=user_prompt,
            response_model=MilestoneRefinement,
            temperature=0.0,
        )
        if refinement.milestone_id != milestone.milestone_id:
            raise PlanValidationError(
                f"MilestoneRefinement returned milestone_id '{refinement.milestone_id}', "
                f"expected '{milestone.milestone_id}'."
            )
        subtasks: list[SubtaskSpec] = []
        existing_ids = set(state_snapshot.requirements.keys())
        new_ids: set[str] = set()
        for st in refinement.subtasks:
            st_copy = st.model_copy(update={"milestone_id": milestone.milestone_id})
            if st_copy.subtask_id in new_ids:
                raise PlanValidationError(
                    f"Duplicate subtask_id '{st_copy.subtask_id}' in milestone refinement."
                )
            if st_copy.subtask_id in existing_ids:
                raise PlanValidationError(
                    f"Subtask ID '{st_copy.subtask_id}' collides with existing subtask."
                )
            if st_copy.required and not milestone.required:
                raise PlanValidationError(
                    f"Required subtask '{st_copy.subtask_id}' cannot belong to optional milestone '{milestone.milestone_id}'."
                )
            for rule in st_copy.acceptance_criteria:
                validate_verification_rule(rule, st_copy.subtask_id)
            for art_dep in st_copy.artifact_dependencies:
                if not is_safe_workspace_relative_path(art_dep):
                    raise PlanValidationError(
                        f"Subtask '{st_copy.subtask_id}' has unsafe artifact_dependency '{art_dep}'."
                    )
            new_ids.add(st_copy.subtask_id)
            subtasks.append(st_copy)

        _detect_conflicting_criteria(subtasks)
        all_known = existing_ids | new_ids
        dep_edges = {
            st.subtask_id: [d for d in st.depends_on if d in new_ids]
            for st in subtasks
        }
        for st in subtasks:
            for d in st.depends_on:
                if d not in all_known:
                    raise PlanValidationError(
                        f"Subtask '{st.subtask_id}' references unknown dependency '{d}'."
                    )
        _validate_dag(new_ids, dep_edges, "Subtask")
        return subtasks
