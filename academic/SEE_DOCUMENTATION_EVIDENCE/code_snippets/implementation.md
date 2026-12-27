# Source excerpts at fc34abd

Line ranges are inclusive. Longer functions are excerpted. Copy the range and function name with each listing. These are reading excerpts.

## Fixed repository terms

src/aaflht/schemas.py L620–640

```python
class RepositorySpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    kind: Literal["repository_maintenance_v1"] = "repository_maintenance_v1"
    issue: str = Field(min_length=5, max_length=1200)
    allowed: tuple[str, ...] = Field(min_length=1, max_length=32)
    target: str
    acceptance: Literal["reproduce+target+regression+private"] = "reproduce+target+regression+private"
    image: str = Field(pattern=r"^sha256:[a-f0-9]{64}$")
    suite: str = Field(pattern=r"^[a-f0-9]{64}$")
    max_seconds: int = Field(default=300, ge=30, le=900)
    max_tools: int = Field(default=40, ge=6, le=80)
    output_json: Literal["candidate.json"] = "candidate.json"


class RepositoryContract(RepositorySpec):
    workspace_root: str
    source_sha256: str = Field(pattern=r"^[a-f0-9]{64}$")
    source_path: Literal["baseline.json"] = "baseline.json"

    def fingerprint(self):
        return hashlib.sha256(self.model_dump_json().encode()).hexdigest()
```

## Progressive stages

src/aaflht/maintenance.py L55–75

```python
    def create_milestone_plan(self, user_goal, **kwargs):
        steps = []
        for key, title in STAGES.items():
            steps.append(MilestoneSpec(milestone_id="m_"+key, title=title, description=title,
                                       depends_on=[steps[-1].milestone_id] if steps else []))
        return MilestonePlan(goal_summary=user_goal, milestones=steps)

    def refine_milestone(self, milestone, state_snapshot, **kwargs):
        key = milestone.milestone_id[2:]
        before = list(STAGES).index(key)
        contract = state_snapshot.acceptance_contract
        target = "candidate.json" if key == "repair" else "baseline.json"
        description = STAGES[key] + " for " + contract.target
        if key == "repair":
            description += ". Authorized files " + ", ".join(contract.allowed)
        return [SubtaskSpec(subtask_id=key, milestone_id=milestone.milestone_id,
                            title=STAGES[key], description=description,
                            depends_on=[list(STAGES)[before-1]] if before else [],
                            acceptance_criteria=[VerificationRule(check_type="json_valid", target_path=target,
                                                                  description=description)])]

```

## Issue ranking

src/aaflht/repository.py L164–174

```python

    def rank(self, issue):
        terms = set(re.findall(r"[a-z]{3,}", issue.lower())) - {"the", "and", "for", "from", "should", "with", "when"}
        def score(k):
            info = self.graph[k]
            return sum(5*(w in k.lower()) + 3*any(w in n.lower() for n in info["definitions"])
                       + (w in self.files[k].lower()) for w in terms)
        ranked = sorted(self.graph, key=lambda k: (-score(k), k))
        root = next((k for k in ranked if editable(k)), None)
        tests = [k for k in ranked if is_test(k)]
        tests.sort(key=lambda k: root not in self.graph[k]["dependencies"])
```

## Bind the baseline

src/aaflht/maintenance.py L117–122

```python
    def bind_contract(self, spec):
        c = RepositoryContract(**spec.model_dump(), workspace_root=str(self.repo.root.resolve()),
                               source_sha256=digest((self.repo.root/"baseline.json").read_bytes()))
        self.restore_contract(c)
        return c

```

## Behavior and identity checks

src/aaflht/maintenance.py L173–189

```python

    def evaluate(self):
        c = self._bound_contract
        if not self.reproduced:
            return ["permanent missing reproduction"]
        tree, files, diff = self.repo.validate(c)
        identity = digest((self.repo.root/"candidate.json").read_bytes())
        checks = ["reproduced"]
        for phase in ("target", "regression", "private"):
            result = self.check(phase, tree, files)
            if result != "pass":
                return checks + [phase + " " + result]
            checks.append(phase)
        if (self.repo.validate(c) != (tree, files, diff) or
                digest((self.repo.root/"candidate.json").read_bytes()) != identity or
                digest(encode(self.oracle.model_dump())) != c.suite):
            return checks + ["digest mismatch"]
```

## Runner controls

src/aaflht/sandbox.py L389–395

```python
        flags = ["docker", "run", "--pull=never", "--rm", "--name", name,
                 "--user", "65534:65534", "--network", "none", "--read-only",
                 "--cap-drop=ALL", "--security-opt=no-new-privileges:true",
                 "--memory=256m", "--memory-swap=256m", "--cpus=1", "--pids-limit=48",
                 "--tmpfs", "/tmp:rw,noexec,nosuid,nodev,size=16m", "--log-driver=none",
                 "--mount", f"type=bind,source={tree.resolve()},target=/work,readonly",
                 "--workdir", "/work", "--entrypoint", "python", self.docker_image, "-I", "-B", "-c"]
```

## Patch delivery

src/aaflht/orchestrator.py L136–146

```python
        goal = self.verifier.verify_goal_contract(state.acceptance_contract)
        deadline = RUN_DEADLINE.get()
        if deadline is not None and time.monotonic() >= deadline:
            raise RuntimeBudgetExceeded("Runtime limit exceeded during goal verification")
        state = self.state_store.record_goal_verification(goal, caller_role=self.ROLE)
        if goal.verification.passed and state.acceptance_contract.kind == "repository_maintenance_v1":
            from pathlib import Path
            from aaflht.repository import Repository, atomic
            root = Path(state.acceptance_contract.workspace_root)
            _, _, patch = Repository(root).validate(state.acceptance_contract)
            atomic(root.parent / "verified.patch", patch)
```

## Publish from baseline

src/aaflht/repository.py L243–260

```python
    def apply(self, proposal, allowed, pinned):
        _, base = self.load(True)
        if manifest(base) != pinned:
            raise ValueError("Baseline digest mismatch")
        candidate = dict(base)
        for edit in proposal.edits:
            k = edit.path
            if k not in base or k not in allowed or not editable(k):
                raise ValueError("Write denied outside authorized scope")
            if candidate[k].count(edit.old) != 1 or edit.old == edit.new:
                raise ValueError("Edit needs a unique, changed source match")
            candidate[k] = candidate[k].replace(edit.old, edit.new)
            ast.parse(candidate[k])
        diff = preview(base, candidate)
        record = dict(**self.publish(candidate), patch=digest(diff), baseline=digest(encode(pinned)),
                      changed=[k for k in candidate if candidate[k] != base[k]])
        atomic(self.root / "candidate.json", encode(record))
        return diff
```

## Limit public context

src/aaflht/memory.py L469–487

```python
    def repository_context(self, index, issue, allowed, target, feedback, history, verified):
        """Only bounded public data is included. Keep private evaluation outside this API."""
        ranked, _ = index.rank(issue)
        context = dict(issue=issue, feedback=feedback[-1000:], previous=history[-900:],
                       verified=str(verified)[:450], excerpts=[])
        for path in [target, *(k for k in ranked if k in allowed)]:
            lines = index.files[path].splitlines()
            anchor = next((n for n, line in enumerate(lines) if any(
                w in line.lower() for w in issue.lower().split() if len(w) >= 5)), 0)
            start = max(1, anchor - 12)
            entry = dict(path=path, start=start, sha256=hashlib.sha256(index.files[path].encode()).hexdigest(),
                         editable=path in allowed, text=index.read(path, start, start+65))
            context["excerpts"].append(entry)
            if len(json.dumps(context)) > self.max_chars:
                context["excerpts"].pop()
        result = json.dumps(context)
        if len(result) > self.max_chars or not any(e["editable"] for e in context["excerpts"]):
            raise ValueError("Insufficient context budget")
        return result
```

## Read a recovery snapshot

src/aaflht/checkpoint.py L452–466

```python
    def load_latest_checkpoint(self, run_id: str) -> CheckpointRecord | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM checkpoints WHERE run_id = ? ORDER BY seq DESC LIMIT 1",
                (run_id,),
            ).fetchone()
        if row is None:
            return None
        cp = self._row_to_checkpoint(row)
        actual_sha = hashlib.sha256(cp.state_json.encode("utf-8")).hexdigest()
        if actual_sha != cp.state_sha256:
            raise CheckpointIntegrityError(
                f"Checkpoint '{cp.checkpoint_id}' SHA-256 mismatch: expected {cp.state_sha256}, observed {actual_sha}."
            )
        return cp
```

## Control completion

src/aaflht/state_store.py L723–744

```python
    def record_goal_verification(self, goal: GoalVerification, *, caller_role: str = "orchestrator") -> TaskState:
        """Only this gate completes a contracted task; plan updates cannot do so."""
        self._assert_orchestrator_authority(caller_role)
        state = self._require_loaded_state()
        contract = state.acceptance_contract
        if contract is None or goal.contract_sha256 != contract.fingerprint():
            raise UnverifiedCompletionError("Goal evidence does not match the original contract")
        state.goal_verification = goal
        _recompute_milestone_statuses(state)
        if goal.verification.passed:
            if not _all_required_work_completed(state):
                raise UnverifiedCompletionError("Required subtasks or milestones remain unverified")
            root = Path(contract.workspace_root)
            if (contract.source_sha256 is None or goal.source_sha256 != contract.source_sha256
                    or not _contract_sources_intact_on_disk(contract)
                    or not goal.output_sha256
                    or compute_sha256(resolve_workspace_path(root, contract.output_json)) != goal.output_sha256):
                raise UnverifiedCompletionError("Contract files changed before completion commit")
            if isinstance(contract, RepositoryContract):
                from aaflht.repository import Repository
                Repository(root).validate(contract)
                required = {"explore", "reproduce", "investigate", "repair"}
```

## Check the retry budget

src/aaflht/policy.py L399–421

```python
    def evaluate_adaptive(
        self,
        state: TaskState,
        requirement: RequirementRecord,
        last_report: ExecutionReport | None = None,
        *,
        error_text: str | None = None,
        has_fallback_model: bool = False,
        has_checkpoint: bool = False,
        past_recovery_hints: list[str] | None = None,
    ) -> PolicyDecision:
        """
        Phase II-D evidence-aware adaptive recovery decision model.
        Deterministic safety rules remain authoritative: permanent failures never waste
        retries, invalid tool arguments repair locally before replanning, transient faults
        use bounded backoff/model switch, and ambiguous/unknown outcomes escalate to user.
        """
        can_replan = state.replan_count < self.budget.max_replans
        effective_max_attempts = (
            min(requirement.max_attempts, self.budget.max_retries_per_subtask + 1)
            if requirement.max_attempts is not None
            else self.budget.max_retries_per_subtask + 1
        )
```
