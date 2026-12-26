# University traceability at baseline

| RIO | Existing symbol | Fresh evidence in baseline-offline.log unless indicated | Gap |
|---|---|---|---|
|1 Intake|RunManager.create_and_start_run|test_api|No local repository issue|
|2 Navigation|WorkspaceToolRegistry|test_execution_and_verification|No bounded code search|
|3 Dependencies|validate_plan|test_phase2a_hierarchical_planning|Task DAG only|
|4 Reproduction|ExecutionSandbox|test_phase2e_domains_and_security|No failing baseline gate|
|5 Plan|Planner.create_milestone_plan|test_phase2a_hierarchical_planning|No software stages|
|6 Edits|Executor.execute_subtask|test_execution_and_verification|No atomic patch|
|7 Docker|build_hardened_docker_command|test_phase2_adversarial_audit|Command and fail-closed coverage only|
|8 Persistence|MemoryStore, CheckpointManager|test_phase2b_memory_and_context, test_phase2c_checkpoints_and_recovery|No live extended repair|
|9 Context|ContextBuilder.build|test_phase2b_memory_and_context|No excerpts|
|10 Feedback|FailureClassifier.classify|test_phase2d_adaptive_recovery|No pytest diagnostics|
|11 Revision|ReplanningPolicy.evaluate_adaptive|test_phase2d_adaptive_recovery|No software recovery evidence|
|12 Acceptance|IndependentVerifier.verify_goal_contract|test_goal_contract|No full regression or tree digest|
|13 Benchmark|run_all in benchmarks/phase2|test_phase2g_experience_and_benchmarks|No live multi-module tasks|
