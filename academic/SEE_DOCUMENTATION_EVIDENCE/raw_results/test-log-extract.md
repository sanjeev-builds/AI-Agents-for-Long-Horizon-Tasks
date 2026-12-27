# Selection summaries

Verbatim selected lines from the archived logs, transcoded from PowerShell UTF-16. See the adjacent original files for the full output. These are text records.

## final-check-offline.log
~~~text
collecting ... collected 195 items / 3 deselected / 192 selected
================ 192 passed, 3 deselected in 64.18s (0:01:04) =================
~~~

## final-check-live.log
~~~text
collecting ... collected 195 items / 192 deselected / 3 selected
tests/test_execution_and_verification.py::test_live_ollama_executor_and_verifier_on_sales_csv PASSED [ 33%]
tests/test_orchestrator.py::test_live_ollama_end_to_end_orchestrator_sales_workflow PASSED [ 66%]
tests/test_planner.py::test_live_ollama_planner_generation PASSED        [100%]
===================== 3 passed, 192 deselected in 49.50s ======================
~~~

## freeze-ui.log
~~~text
 Test Files  6 passed (6)
      Tests  25 passed (25)
   Duration  2.14s (transform 252ms, setup 0ms, collect 485ms, tests 164ms, environment 1ms, prepare 1.65s)
~~~

## freeze-build.log
~~~text
✓ built in 7.96s
~~~
