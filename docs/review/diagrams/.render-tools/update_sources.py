from pathlib import Path

root = Path(__file__).resolve().parents[1]
sources = {
'01_system_architecture': '''flowchart TB
    CALL["Caller<br/>task_id + user_goal<br/>RevenueTaskSpec in constructor"]
    ORCH["Orchestrator<br/>orchestrator.py"]
    PLAN["Planner<br/>create_plan / replan<br/>validate_plan"]
    EXEC["Executor<br/>Fresh subtask context"]
    VER["IndependentVerifier<br/>Bind contract; inspect files<br/>Decimal oracle + final gate"]
    POLICY["BudgetController<br/>ReplanningPolicy"]
    STORE["TaskStateStore<br/>Orchestrator writes state"]
    LOG["EventLogger<br/>log_event"]
    LLM["OllamaClient<br/>Local /api/chat<br/>Default: qwen2.5:7b"]
    TOOLS["WorkspaceToolRegistry<br/>7 allowlisted tools<br/>Workspace path checks"]
    WS[("Workspace files<br/>sales.csv<br/>monthly_revenue.json")]
    STATE[("task_state.json<br/>Contract + evidence<br/>Artifact SHA-256 rechecks")]
    EVENTS[("events.jsonl<br/>Append JSONL")]
    CALL -->|request / result| ORCH
    ORCH <-->|plan| PLAN
    ORCH <-->|subtask / report| EXEC
    ORCH <-->|contract / evidence| VER
    ORCH <-->|limits / recovery| POLICY
    ORCH -->|record updates| STORE
    ORCH -->|events| LOG
    PLAN <-->|structured JSON| LLM
    EXEC <-->|structured JSON| LLM
    EXEC --> TOOLS
    TOOLS <-->|read / write| WS
    WS -->|read only| VER
    STORE <-->|load / atomic save| STATE
    LOG --> EVENTS
''',
'02_execution_flowchart': '''flowchart TB
    subgraph SETUP["1 / Bind and plan"]
        A["run_task<br/>task_id + user_goal"] --> B["Bind revenue_v1 contract<br/>initialize_task"]
        B --> C{"Acceptance and<br/>pinned source?"}
        C -->|yes| D["create_plan + validate_plan<br/>apply_plan"]
    end
    subgraph LOOP["2 / Execute and verify"]
        E{"Budget within limits?"} -->|yes| F["Select next PENDING<br/>execute_subtask"]
        F --> G["Record execution report<br/>UNTRUSTED or BLOCKED"]
        G --> H["If not BLOCKED:<br/>verify_subtask + record evidence"]
        H --> I{"All requirements<br/>COMPLETED?"}
    end
    subgraph RECOVERY["3 / Recover or finish"]
        J["evaluate_post_subtask<br/>PROCEED / RETRY / REPLAN / ABORT"]
        K["_finalize_goal<br/>Verify original contract<br/>Record goal; recheck file hashes"]
        L(["COMPLETED<br/>Only on passing final gate"])
        M(["BLOCKED<br/>Failure reason recorded"])
        N(["BUDGET_EXCEEDED"])
    end
    D --> E
    C -->|no: mark_failed| M
    E -->|no| N
    G -->|tool/runtime limit| N
    I -->|yes| K
    I -->|no| J
    J -->|PROCEED| E
    J -->|RETRY: queue_for_retry| E
    J -->|REPLAN: replan + apply_plan| E
    J -->|ABORT| M
    K -->|pass| L
    K -->|fail| M
    %% run_task also classifies post-initialization exceptions as BLOCKED;
    %% RuntimeBudgetExceeded maps to BUDGET_EXCEEDED. See README for edge paths.
''',
'03_uml_class_diagram': '''classDiagram
    direction LR
    class Orchestrator {
        +run_task(task_id, user_goal) TaskState
        -_finalize_goal() TaskState
    }
    class Planner {
        +create_plan() TaskPlan
        +replan() TaskPlan
    }
    class Executor {
        +execute_subtask() ExecutionReport
    }
    class IndependentVerifier {
        +bind_contract() RevenueTaskContract
        +verify_subtask() VerificationEvidence
        +verify_goal_contract() GoalVerification
    }
    class TaskStateStore {
        +initialize_task() TaskState
        +apply_plan() TaskState
        +record_goal_verification() TaskState
        +load() TaskState
    }
    class ReplanningPolicy {
        +evaluate_post_subtask() PolicyDecision
    }
    class BudgetController {
        +check_budget() BudgetCheckResult
    }
    class EventLogger {
        +log_event() LogEntry
    }
    class WorkspaceToolRegistry {
        +execute_tool() dict
        +available_tool_names() list
    }
    class OllamaClient {
        +generate_structured() BaseModel
    }
    class TaskState {
        +TaskOverallStatus overall_status
        +RevenueTaskContract acceptance_contract
        +GoalVerification goal_verification
        +dict artifacts
    }
    Orchestrator --> Planner
    Orchestrator --> Executor
    Orchestrator --> IndependentVerifier
    Orchestrator --> TaskStateStore
    Orchestrator --> ReplanningPolicy
    Orchestrator --> BudgetController
    Orchestrator --> EventLogger
    Planner --> OllamaClient : LLMClientProtocol
    Executor --> OllamaClient : LLMClientProtocol
    Executor --> WorkspaceToolRegistry
    TaskStateStore --> TaskState : persists
    %% Selected real methods and fields; optional arguments are omitted for slide readability.
''',
'04_uml_sequence_diagram': '''sequenceDiagram
    participant P as Planner
    participant O as Orchestrator
    participant E as Executor
    participant T as Tools
    participant V as Verifier
    participant S as StateStore
    Note over P,S: Scripted demo_run.py retry with budget available<br/>Setup: bind contract -> initialize_task -> create/validate plan -> apply_plan
    loop Attempt 1 fails then attempt 2 succeeds
        O->>E: execute_subtask(subtask, facts, limits)
        E->>T: Attempt 1: write_json_file<br/>Attempt 2: aggregate_csv_by_month
        E-->>O: ExecutionReport - claimed_success=True
        O->>S: record_execution_report(report): UNTRUSTED
        O->>V: verify_subtask(subtask)
        V-->>O: Evidence: false then true (99999.0 vs 18250.75)
        O->>S: record_verification_outcome(evidence)
        Note over O,S: If unfinished: policy -> RETRY -> queue_for_retry<br/>Repeated failure / blocker: REPLAN or ABORT (outside this trace)
    end
    O->>V: verify_goal_contract(original contract)
    V-->>O: GoalVerification with file hashes
    O->>S: record_goal_verification(goal): COMPLETED
    %% All Store mutations are called by Orchestrator. No direct verifier writes.
''',
'05_dfd_level_0': '''flowchart LR
    USER["User / application caller"]
    SYS(("0 / AAFLHT<br/>Revenue-contract workflow"))
    LLM["Local Ollama server<br/>Default model: qwen2.5:7b"]
    WS[("D1 / Workspace files<br/>sales.csv + monthly_revenue.json")]
    STATE[("D2 / task_state.json<br/>Contract, requirements, evidence,<br/>facts and artifact hashes")]
    LOG[("D3 / events.jsonl<br/>Structured lifecycle records")]
    USER -->|task_id, goal, configured spec| SYS
    SYS -->|TaskState and terminal status| USER
    SYS -->|prompts + JSON schemas| LLM
    LLM -->|TaskPlan / ExecutorStepDecision| SYS
    WS -->|CSV and artifact bytes| SYS
    SYS -->|output writes; verified separately| WS
    SYS <-->|load / atomic state save| STATE
    SYS -->|append LogEntry| LOG
    %% Context overview with internal stores exposed; not a strict single-process context DFD.
''',
'06_dfd_level_1': '''flowchart TB
    USER["User / caller"]
    P1["1.0 / Orchestrator<br/>Contract lifecycle + dispatch"]
    P2["2.0 / Planner<br/>Plan validation"]
    P3["3.0 / Executor + tools<br/>Bounded fresh-context work"]
    P4["4.0 / Verifier<br/>Read-only checks + final gate"]
    P5["5.0 / StateStore<br/>State invariants + digests"]
    P6["6.0 / Budget + policy<br/>Limits + recovery decisions"]
    LLM["Ollama<br/>Structured JSON"]
    D1[("D1 / Workspace<br/>CSV + JSON files")]
    D2[("D2 / task_state.json")]
    D3[("D3 / events.jsonl")]
    USER <-->|request / TaskState| P1
    P1 <-->|goal, snapshot / plan| P2
    P1 <-->|subtask, facts / report| P3
    P1 <-->|spec, checks / evidence| P4
    P1 <-->|updates / snapshot| P5
    P1 <-->|state, time / decision| P6
    P2 <-->|TaskPlan| LLM
    P3 <-->|ExecutorStepDecision| LLM
    P3 <-->|file reads / writes| D1
    D1 -->|source + output bytes| P4
    D1 -->|artifact hash rechecks| P5
    P5 <-->|load / atomic save| D2
    P1 -->|EventLogger.log_event| D3
    %% Grouped logical processes, not separate OS processes or services.
''',
'07_rio_internship_module': '''flowchart LR
    subgraph CURRENT["Phase I / Implemented Python modules"]
        PLAN["Planner<br/>Lexical plan validation"]
        ORCH["Orchestrator + policy<br/>Single coordinating loop"]
        EXEC["Executor + tools<br/>Fresh context; 7-tool allowlist"]
        subgraph RIO["RIO focus / Verification and contract-bound state"]
            CONTRACT["RevenueTaskSpec / Contract<br/>Workspace + pinned input hash"]
            VER["IndependentVerifier<br/>Decimal revenue oracle<br/>Original-contract final gate"]
            STORE["TaskStateStore<br/>Contract, evidence + hashes"]
        end
        LOG["EventLogger<br/>Append JSONL"]
    end
    subgraph FUTURE["Phase II / Proposals, not implemented"]
        ROAD["More contract domains<br/>Crash resume + journal/outbox<br/>Comparative evaluation"]
    end
    PLAN <-->|plan / replan| ORCH
    ORCH <-->|subtask / untrusted report| EXEC
    CONTRACT -->|bind + verify| VER
    ORCH <-->|request / evidence| VER
    ORCH -->|record evidence + goal| STORE
    ORCH -->|events| LOG
    RIO -.->|roadmap extension| ROAD
    classDef focus fill:#dbeafe,stroke:#1d4ed8,stroke-width:2px,color:#172554
    classDef future fill:#fff4d6,stroke:#b45309,stroke-width:2px,stroke-dasharray:5 5,color:#78350f
    class CONTRACT,VER,STORE focus
    class ROAD future
    %% RIO is a presentation focus, not a package boundary or proof of authorship.
'''
}
titles = ['System architecture','Execution and recovery','Core UML classes','Retry sequence','Data flow / context overview','Data flow / level 1','RIO focus and roadmap']
for (stem, body), title in zip(sources.items(), titles):
    (root / (stem+'.mmd')).write_text(f'%% AAFLHT / {title}\n%% Validated against local implementation; see README.md for scope and evidence.\n'+body, encoding='utf-8')
print('Updated seven diagram sources')
