"""
Phase II-E (Adversarial Audit Hardened): Secure Execution Sandbox Abstraction.

Fail-Closed OS Container Isolation Policy:
  - Untrusted model-generated code (`execution_trust="untrusted_generated"`, the default)
    ALWAYS requires real OS container isolation (`Docker`). If Docker daemon is unavailable,
    `ExecutionSandbox` FAILS CLOSED with `SandboxSecurityError` — it NEVER executes
    untrusted model-generated code directly on the host.
  - Static AST checks, scrubbed environments, and Python `-I -B` isolated mode are
    pre-container defense-in-depth hygiene ONLY; they are NOT OS sandboxing.
  - Local subprocess execution (`trusted_local_fixture_subprocess`) is permitted ONLY when
    the caller explicitly declares BOTH `require_container=False` AND
    `execution_trust="trusted_fixture"` for vetted local test/demonstration fixtures.
"""

from __future__ import annotations

import ast
import os
import shutil
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


FORBIDDEN_IMPORTS: frozenset[str] = frozenset(
    {
        "os",
        "sys",
        "subprocess",
        "shutil",
        "socket",
        "ssl",
        "http",
        "urllib",
        "ftplib",
        "ctypes",
        "importlib",
        "pathlib",
        "io",
        "builtins",
        "multiprocessing",
        "threading",
        "signal",
        "tempfile",
        "glob",
        "pickle",
        "marshal",
        "pty",
        "fcntl",
        "winreg",
        "msvcrt",
        "gc",
        "inspect",
        "traceback",
        "code",
        "codeop",
        "pdb",
        "runpy",
        "site",
        "sysconfig",
        "zipimport",
        "pkgutil",
        "linecache",
        "codecs",
        "asyncio",
        "concurrent",
        "socketserver",
        "xmlrpc",
        "tarfile",
        "zipfile",
        "sqlite3",
        "shlex",
        "platform",
        "webbrowser",
        "antigravity",
        "logging",
        "resource",
    }
)

FORBIDDEN_CALLS: frozenset[str] = frozenset(
    {
        "eval",
        "exec",
        "compile",
        "__import__",
        "open",
        "input",
        "breakpoint",
        "getattr",
        "setattr",
        "delattr",
        "globals",
        "locals",
        "vars",
        "dir",
        "type",
        "memoryview",
    }
)

SAFE_SUBPROCESS_ENV_KEYS: frozenset[str] = frozenset(
    {"PATH", "SYSTEMROOT", "WINDIR", "COMSPEC", "TEMP", "TMP", "PYTHONIOENCODING"}
)

ExecutionTrust = Literal["untrusted_generated", "trusted_fixture"]


class SandboxSecurityError(RuntimeError):
    """Raised when code or execution parameters violate sandbox security policy."""


class SandboxExecutionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    succeeded: bool
    exit_code: int
    isolation_level: Literal["os_container", "trusted_local_fixture_subprocess"]
    execution_trust: ExecutionTrust = "untrusted_generated"
    stdout: str = ""
    stderr: str = ""
    timed_out: bool = False
    truncated_output: bool = False
    duration_seconds: float = Field(default=0.0, ge=0.0)


def probe_docker_availability(timeout_seconds: float = 3.0) -> tuple[bool, str]:
    """Check whether Docker CLI exists AND the Docker daemon is genuinely reachable."""
    docker_bin = shutil.which("docker")
    if not docker_bin:
        return False, "Docker CLI not installed."
    try:
        proc = subprocess.run(
            [docker_bin, "info", "--format", "{{.ServerVersion}}"],
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            check=False,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return True, f"Docker daemon reachable (server {proc.stdout.strip()})."
        err = (proc.stderr or proc.stdout or "daemon unreachable").strip().splitlines()[0]
        return False, f"Docker CLI found but daemon unavailable: {err}"
    except Exception as exc:
        return False, f"Docker probe failed: {exc}"


def validate_safe_python_module(source_code: str, *, filename: str = "<module>") -> None:
    """
    Pre-container static AST hygiene check for bounded pure-Python modules.
    IMPORTANT: This is defense-in-depth ONLY and is NEVER a substitute for OS container isolation.
    """
    try:
        tree = ast.parse(source_code, filename=filename)
    except SyntaxError as exc:
        raise SandboxSecurityError(f"Syntax error in '{filename}': {exc}") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                root_pkg = alias.name.split(".")[0]
                if root_pkg in FORBIDDEN_IMPORTS:
                    raise SandboxSecurityError(
                        f"Forbidden import '{alias.name}' blocked by sandbox AST policy."
                    )
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root_pkg = node.module.split(".")[0]
                if root_pkg in FORBIDDEN_IMPORTS:
                    raise SandboxSecurityError(
                        f"Forbidden import from '{node.module}' blocked by sandbox AST policy."
                    )
        elif isinstance(node, ast.Call):
            func = node.func
            if isinstance(func, ast.Name) and func.id in FORBIDDEN_CALLS:
                raise SandboxSecurityError(
                    f"Forbidden call '{func.id}()' blocked by sandbox AST policy."
                )
            if isinstance(func, ast.Attribute) and func.attr in FORBIDDEN_CALLS:
                raise SandboxSecurityError(
                    f"Forbidden attribute call '.{func.attr}()' blocked by sandbox AST policy."
                )
        elif isinstance(node, ast.Attribute) and node.attr.startswith("__") and node.attr.endswith("__"):
            raise SandboxSecurityError(
                f"Forbidden dunder attribute '{node.attr}' blocked by sandbox AST policy."
            )
        elif isinstance(node, ast.Name) and node.id.startswith("__") and node.id.endswith("__"):
            raise SandboxSecurityError(
                f"Forbidden dunder name '{node.id}' blocked by sandbox AST policy."
            )


def build_scrubbed_env(*, pythonpath: str) -> dict[str, str]:
    """Construct a minimal subprocess environment excluding secrets/API keys/tokens."""
    clean: dict[str, str] = {}
    for key in SAFE_SUBPROCESS_ENV_KEYS:
        val = os.environ.get(key)
        if val is not None:
            clean[key] = val
    clean["PYTHONPATH"] = pythonpath
    clean["PYTHONDONTWRITEBYTECODE"] = "1"
    clean["PYTHONNOUSERSITE"] = "1"
    return clean


def build_hardened_docker_command(
    *,
    container_name: str,
    workspace_dir: Path,
    trusted_test_file: Path,
    docker_image: str = "python:3.12-slim",
    memory_limit: str = "256m",
    cpus: str = "1",
    pids_limit: int = 64,
) -> list[str]:
    """Build a hardened, non-root, network-disabled, read-only Docker invocation."""
    return [
        "docker",
        "run",
        "--name",
        container_name,
        "--rm",
        "--network",
        "none",
        "--read-only",
        "--cap-drop=ALL",
        "--security-opt=no-new-privileges:true",
        "--user",
        "65534:65534",
        "--memory",
        memory_limit,
        "--memory-swap",
        memory_limit,
        "--cpus",
        cpus,
        "--pids-limit",
        str(pids_limit),
        "--tmpfs",
        "/tmp:rw,noexec,nosuid,size=16m",
        "-e",
        "PYTHONDONTWRITEBYTECODE=1",
        "-e",
        "PYTHONNOUSERSITE=1",
        "-v",
        f"{workspace_dir.resolve()}:/work:ro",
        "-v",
        f"{trusted_test_file.resolve()}:/trusted_tests/test_target.py:ro",
        docker_image,
        "python",
        "-I",
        "-B",
        "-c",
        "import sys, runpy; sys.path.insert(0, '/work'); runpy.run_path('/trusted_tests/test_target.py', run_name='__main__')",
    ]


class ExecutionSandbox:
    """
    Fail-closed execution harness for running external trusted test suites against
    a bounded Python module inside an isolated run workspace.

    Defaults to `require_container=True` so untrusted model-generated code NEVER executes
    on the host when Docker is unavailable.
    """

    def __init__(
        self,
        *,
        timeout_seconds: float = 5.0,
        max_output_bytes: int = 16_384,
        require_container: bool = True,
        docker_image: str = "python:3.12-slim",
    ) -> None:
        self.timeout_seconds = timeout_seconds
        self.max_output_bytes = max_output_bytes
        self.require_container = require_container
        self.docker_image = docker_image

    def run_trusted_python_tests(
        self,
        *,
        workspace_dir: Path,
        module_rel_path: str,
        trusted_test_file: Path,
        execution_trust: ExecutionTrust = "untrusted_generated",
    ) -> SandboxExecutionResult:
        ws = workspace_dir.resolve()
        mod_path = (ws / module_rel_path).resolve()
        if not mod_path.is_relative_to(ws) or not mod_path.is_file():
            raise SandboxSecurityError(f"Target module '{module_rel_path}' is missing or escapes workspace.")
        if not trusted_test_file.is_file():
            raise SandboxSecurityError(f"Trusted test file '{trusted_test_file}' does not exist.")
        if trusted_test_file.resolve().is_relative_to(ws):
            raise SandboxSecurityError(
                "Trusted test file must reside outside the agent-writable workspace."
            )

        # Always enforce pre-container AST hygiene check
        validate_safe_python_module(mod_path.read_text(encoding="utf-8"), filename=module_rel_path)

        docker_ok, docker_msg = probe_docker_availability()
        must_use_container = self.require_container or (execution_trust == "untrusted_generated")
        if must_use_container and not docker_ok:
            raise SandboxSecurityError(
                "OS container isolation required for untrusted code execution "
                f"(execution_trust='{execution_trust}', require_container={self.require_container}), "
                f"but Docker container runtime is unavailable: {docker_msg}. "
                "Failing closed; host execution of untrusted generated code is disabled."
            )

        started = time.monotonic()
        if docker_ok:
            return self._run_in_docker(ws, trusted_test_file.resolve(), execution_trust, started)

        # Only reachable for explicitly declared trusted_fixture with require_container=False
        return self._run_in_trusted_fixture_subprocess(
            ws, trusted_test_file.resolve(), execution_trust, started
        )

    def _run_in_docker(
        self, ws: Path, test_file: Path, execution_trust: ExecutionTrust, started: float
    ) -> SandboxExecutionResult:
        container_name = f"aaflht_sb_{uuid.uuid4().hex[:12]}"
        cmd = build_hardened_docker_command(
            container_name=container_name,
            workspace_dir=ws,
            trusted_test_file=test_file,
            docker_image=self.docker_image,
        )
        return self._exec_bounded(
            cmd,
            env=None,
            cwd=None,
            isolation="os_container",
            execution_trust=execution_trust,
            started=started,
            docker_container_name=container_name,
        )

    def _run_in_trusted_fixture_subprocess(
        self, ws: Path, test_file: Path, execution_trust: ExecutionTrust, started: float
    ) -> SandboxExecutionResult:
        if execution_trust != "trusted_fixture":
            raise SandboxSecurityError(
                "Refusing host subprocess execution for non-fixture code."
            )
        env = build_scrubbed_env(pythonpath=str(ws))
        cmd = [
            sys.executable,
            "-I",
            "-B",
            "-c",
            "import sys, runpy; sys.path.insert(0, sys.argv[1]); runpy.run_path(sys.argv[2], run_name='__main__')",
            str(ws),
            str(test_file),
        ]
        return self._exec_bounded(
            cmd,
            env=env,
            cwd=str(ws),
            isolation="trusted_local_fixture_subprocess",
            execution_trust=execution_trust,
            started=started,
        )

    def _exec_bounded(
        self,
        cmd: list[str],
        *,
        env: dict[str, str] | None,
        cwd: str | None,
        isolation: Literal["os_container", "trusted_local_fixture_subprocess"],
        execution_trust: ExecutionTrust,
        started: float,
        docker_container_name: str | None = None,
    ) -> SandboxExecutionResult:
        proc = subprocess.Popen(
            cmd,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            env=env,
            cwd=cwd,
        )
        timed_out = False
        try:
            out_b, err_b = proc.communicate(timeout=self.timeout_seconds)
        except subprocess.TimeoutExpired:
            timed_out = True
            proc.kill()
            if docker_container_name:
                # Explicitly force-remove container on timeout so orphan containers never linger
                subprocess.run(
                    ["docker", "rm", "-f", docker_container_name],
                    capture_output=True,
                    timeout=5.0,
                    check=False,
                )
            out_b, err_b = proc.communicate()

        dur = round(time.monotonic() - started, 4)
        truncated = len(out_b) > self.max_output_bytes or len(err_b) > self.max_output_bytes
        stdout = out_b[: self.max_output_bytes].decode("utf-8", errors="replace")
        stderr = err_b[: self.max_output_bytes].decode("utf-8", errors="replace")
        exit_code = -1 if timed_out else int(proc.returncode or 0)
        return SandboxExecutionResult(
            succeeded=(not timed_out and exit_code == 0),
            exit_code=exit_code,
            isolation_level=isolation,
            execution_trust=execution_trust,
            stdout=stdout,
            stderr=stderr,
            timed_out=timed_out,
            truncated_output=truncated,
            duration_seconds=dur,
        )
