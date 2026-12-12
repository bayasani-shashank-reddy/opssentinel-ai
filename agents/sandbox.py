"""AST-validated, subprocess-isolated diagnostic verification sandbox."""

from __future__ import annotations

import ast
import json
import subprocess
import sys
from typing import Any

from backend.app.config import SANDBOX_TIMEOUT_SECONDS

ALLOWED_IMPORTS = {"json", "math", "statistics"}
FORBIDDEN_CALLS = {"eval", "exec", "compile", "open", "__import__", "input", "breakpoint"}
FORBIDDEN_ATTRS = {"__subclasses__", "__bases__", "__globals__", "__builtins__", "__import__"}


class SandboxSecurityError(ValueError):
    """Raised when a diagnostic script fails static AST safety validation."""


def validate_diagnostic_script(script: str) -> None:
    """Validate diagnostic code against a strict read-only AST allowlist."""
    try:
        tree = ast.parse(script)
    except SyntaxError as exc:
        raise SandboxSecurityError(f"Invalid Python syntax in sandbox script: {exc}") from exc

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name not in ALLOWED_IMPORTS:
                    raise SandboxSecurityError(f"Disallowed import in sandbox: {alias.name}")
        elif isinstance(node, ast.ImportFrom):
            if node.module not in ALLOWED_IMPORTS:
                raise SandboxSecurityError(f"Disallowed from-import in sandbox: {node.module}")
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                raise SandboxSecurityError(f"Disallowed builtin call in sandbox: {node.func.id}")
        elif isinstance(node, ast.Attribute):
            if node.attr in FORBIDDEN_ATTRS:
                raise SandboxSecurityError(f"Disallowed attribute access in sandbox: {node.attr}")


def run_diagnostic_sandbox(script: str, metrics_payload: dict[str, Any]) -> dict[str, Any]:
    """Execute a validated verification script inside an isolated Python subprocess."""
    validate_diagnostic_script(script)
    bootstrap = (
        "import json as _sb_json, sys as _sb_sys\n"
        "metrics = _sb_json.loads(_sb_sys.stdin.read())\n"
    )
    full_program = bootstrap + script

    try:
        proc = subprocess.run(
            [sys.executable, "-I", "-c", full_program],
            input=json.dumps(metrics_payload),
            text=True,
            capture_output=True,
            timeout=SANDBOX_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired:
        return {
            "exit_code": -1,
            "passed": False,
            "output": {"error": f"Sandbox execution timed out after {SANDBOX_TIMEOUT_SECONDS}s"},
            "stderr": "TimeoutExpired",
        }

    if proc.returncode != 0:
        return {
            "exit_code": proc.returncode,
            "passed": False,
            "output": {"error": "Sandbox script exited non-zero", "stdout": proc.stdout.strip()},
            "stderr": proc.stderr.strip(),
        }

    try:
        parsed = json.loads(proc.stdout.strip())
    except json.JSONDecodeError:
        return {
            "exit_code": proc.returncode,
            "passed": False,
            "output": {"error": "Sandbox produced non-JSON output", "raw_stdout": proc.stdout.strip()},
            "stderr": proc.stderr.strip(),
        }

    return {
        "exit_code": proc.returncode,
        "passed": bool(parsed.get("passed", False)),
        "output": parsed,
        "stderr": proc.stderr.strip(),
    }


def build_verification_script(scenario_key: str) -> str:
    """Return a deterministic read-only verification script matched to the scenario."""
    if scenario_key == "db_connection_failure":
        checks = [
            ("db_connections_pct", "<", 75.0),
            ("latency_ms", "<", 450.0),
            ("error_rate_pct", "<", 2.0),
            ("availability_pct", ">=", 99.0),
        ]
    elif scenario_key in ("memory_exhaustion", "high_cpu_usage"):
        checks = [
            ("cpu_pct", "<", 75.0),
            ("memory_pct", "<", 80.0),
            ("availability_pct", ">=", 99.0),
        ]
    else:
        checks = [
            ("latency_ms", "<", 450.0),
            ("error_rate_pct", "<", 2.0),
            ("availability_pct", ">=", 99.0),
        ]

    checks_literal = json.dumps(checks)
    return (
        "import json\n"
        f"rules = {checks_literal}\n"
        "evaluations = []\n"
        "all_ok = True\n"
        "for key, op, target in rules:\n"
        "    val = float(metrics.get(key, 0.0))\n"
        "    ok = (val < target) if op == '<' else (val >= target)\n"
        "    if not ok:\n"
        "        all_ok = False\n"
        "    evaluations.append({'metric': key, 'value': val, 'rule': f'{op} {target}', 'ok': ok})\n"
        "print(json.dumps({'passed': all_ok, 'checks': evaluations}))\n"
    )
