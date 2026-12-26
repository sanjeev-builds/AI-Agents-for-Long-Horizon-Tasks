# Repository execution and trust boundaries

## 8. Isolation design

```mermaid
flowchart TB
 subgraph Host
   S[Approved source] --> W[Filtered read-only generation]
   O[Private expected values] --> J[Trusted JSON comparison]
   L[Ollama] --> E[Validated edits]
   E --> W
 end
 W -->|read-only mount| P[Public pytest container]
 W -->|read-only mount| H[Separate private runner]
 I[Private inputs only] --> H
 H -->|bounded output| J
 P -->|untrusted diagnostics| E
```

Only structured operations are supported. ExecutionSandbox.repository_check launches by local image ID with --pull=never, Python isolated mode and a fixed entry point. Each invocation gets UID/GID 65534, no network, all capabilities dropped, no new privileges, a read-only root and source, a 16 MiB temporary filesystem, one CPU, 256 MiB memory and swap ceiling, and 48 processes. No dependency installation or Docker socket is available inside the container. Docker inherits host CLI configuration. It does not forward the host environment to the candidate. Separate pipe readers bound retained output per stream. Deadline and cancellation request forced cleanup of the named container.

The [Docker resource reference](https://docs.docker.com/engine/containers/resource_constraints/) explains resource controls. The [Docker security overview](https://docs.docker.com/engine/security/) describes the daemon and kernel trust boundary. The host operator, daemon, local image, evaluator, working directory and local model endpoint are trusted. No claim of universal isolation follows.

## Actual checks

See artifacts/phase3/probes1.log and scripts/verify_repository_sandbox.py. A real container checked UID, effective capabilities, the memory and process controls, loopback-only interfaces, a failed connection to a documentation address, no test or socket mounts beyond the authorized tree, a missing dummy environment variable and rejected writes. Excess output was truncated. Separate sleep probes were interrupted by deadline and cancellation. The observed remaining matching container count was zero. Both interrupted results are represented as timed_out by the low-level runner. Cancellation has a separate API status.

Tests cover traversal, drive and stream paths, hard links, simulated Windows reparse flags, oversized inputs, credential filtering, test edits and Docker absence. This did not exhaust host resources or establish protection against every filesystem race. No real junction attack was executed.

## Limits

- The importer restricts source to Python and selected configuration files. It caps traversal at 2,000 entries, depth 10, 250 files, 65,536 bytes per file and 2,000,000 bytes total. Exclusions and credential patterns cannot identify every embedded secret. Review an export before staging. Logs, SQLite and patches can contain source. Keep them private.
- The AST is used for analysis only. Avoid malicious or oversized syntax trees. Treat all terminal text as data. An adversarial candidate could interfere with public pytest in its interpreter. A separate oracle with expected outputs on the host reduces this risk but finite inputs remain gameable. The private process can see its input arguments. It does not receive expected values or test source.
- No plugin autoload or conftest is allowed. Only pure Python repositories compatible with this restricted runner are supported. The generic Domain 4 runner has different semantics and its default python:3.12-slim tag is absent locally. Explicit trusted fixtures may run on the host. Model-generated code never gets this exception.
- The offline image was assembled from four cached runtime layers and local pytest libraries. See artifacts/phase3/cache_runtime.py and runtime.log. The layer IDs were checked locally. This is not a signed supply-chain attestation. No third-party application layers were included. The packaging helper is specific to this laptop.
- The web app has no multi-user authorization. Do not expose it on a shared interface. Conditions such as Docker failure during forced cleanup, user edits concurrent with checks, compromised host processes and forged local evidence require further hardening.
