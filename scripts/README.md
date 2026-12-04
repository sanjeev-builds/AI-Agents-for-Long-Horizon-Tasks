# Independent validation utilities

Both scripts accept one or more explicit demo-run directories and print JSON to stdout. They read artifacts without rewriting evidence. Run from the repository root after installation, or set PYTHONPATH as below. Do not use Python -O (assertions are required and optimized execution is refused).

```powershell
$env:PYTHONPATH='src;.'
python scripts/validate_outputs.py workspace/demo_runs/<printed-run-directory>
python scripts/validate_demos.py workspace/demo_runs/<printed-run-directory>
```

Each run must contain both scenarios. Checks recompute Decimal totals and months, contract/source/output hashes, and state/event consistency. validate_demos additionally reloads through TaskStateStore and checks successful aggregation tool evidence and retry policy. Nonzero exit means validation failed. These checks do not authenticate records against hostile local rewriting.
