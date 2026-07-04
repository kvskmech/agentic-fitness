from __future__ import annotations

import ast
import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

import yaml


def _run(cmd: list[str], cwd: str = ".") -> str:
    try:
        return subprocess.check_output(
            cmd,
            cwd=cwd,
            stderr=subprocess.STDOUT,
            text=True,
        )
    except subprocess.CalledProcessError as exc:
        return exc.output


def load_policy(policy_path: str = "fitness_policy.yaml") -> dict[str, Any]:
    """Load architecture fitness policy from YAML."""
    with open(policy_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_git_diff(
    repo_path: str = ".",
    base_ref: str = "origin/main",
    head_ref: str = "HEAD",
) -> dict[str, Any]:
    """Return changed files and unified diff for the requested ref range."""
    changed = _run(
        ["git", "diff", "--name-only", f"{base_ref}...{head_ref}"],
        cwd=repo_path,
    ).splitlines()

    diff = _run(
        ["git", "diff", "--unified=3", f"{base_ref}...{head_ref}"],
        cwd=repo_path,
    )

    return {
        "base_ref": base_ref,
        "head_ref": head_ref,
        "changed_files": changed,
        "diff": diff[:60000],
    }


def scan_boundary_imports(
    repo_path: str = ".",
    policy_path: str = "fitness_policy.yaml",
) -> dict[str, Any]:
    """
    Deterministic boundary scan for Python imports.

    Example violation:
    src/checkout/... imports payments.persistence.*
    """
    policy = load_policy(policy_path)
    source_root = Path(repo_path) / policy["repo"].get("source_root", "src")

    findings: list[dict[str, Any]] = []

    for service_name, service_policy in policy.get("services", {}).items():
        service_dir = source_root / service_name
        if not service_dir.exists():
            continue

        forbidden = service_policy.get("forbidden_import_prefixes", [])

        for py_file in service_dir.rglob("*.py"):
            try:
                tree = ast.parse(py_file.read_text(encoding="utf-8"))
            except SyntaxError as exc:
                findings.append({
                    "check": "boundary_imports",
                    "severity": "error",
                    "file": str(py_file),
                    "message": f"Could not parse Python file: {exc}",
                })
                continue

            imports = []
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    imports.extend(alias.name for alias in node.names)
                elif isinstance(node, ast.ImportFrom) and node.module:
                    imports.append(node.module)

            for imported in imports:
                for prefix in forbidden:
                    if imported.startswith(prefix):
                        findings.append({
                            "check": "boundary_imports",
                            "severity": "error",
                            "service": service_name,
                            "file": str(py_file),
                            "import": imported,
                            "message": (
                                f"{service_name} imports forbidden boundary "
                                f"dependency {imported}"
                            ),
                        })

    return {
        "status": "fail" if findings else "pass",
        "findings": findings,
    }


def scan_contract_changes(
    repo_path: str = ".",
    policy_path: str = "fitness_policy.yaml",
) -> dict[str, Any]:
    """
    Detect changed API/event contract files.

    This is not a full semantic diff. It produces evidence for the ADK judge,
    which then evaluates semantic drift against the rubric.
    """
    policy = load_policy(policy_path)
    base_ref = policy["repo"].get("base_ref", "origin/main")
    head_ref = policy["repo"].get("head_ref", "HEAD")

    changed = set(
        _run(
            ["git", "diff", "--name-only", f"{base_ref}...{head_ref}"],
            cwd=repo_path,
        ).splitlines()
    )

    contract_findings = []
    for service_name, service_policy in policy.get("services", {}).items():
        for contract_file in service_policy.get("contract_files", []):
            if contract_file in changed:
                diff = _run(
                    ["git", "diff", "--unified=5", f"{base_ref}...{head_ref}", "--", contract_file],
                    cwd=repo_path,
                )
                contract_findings.append({
                    "service": service_name,
                    "contract_file": contract_file,
                    "diff_excerpt": diff[:20000],
                })

    return {
        "status": "changed" if contract_findings else "unchanged",
        "findings": contract_findings,
    }


def scan_sync_service_calls(
    repo_path: str = ".",
    policy_path: str = "fitness_policy.yaml",
) -> dict[str, Any]:
    """
    Naive synchronous-coupling scan.

    Looks for requests/httpx calls inside services and compares them with
    allowed_sync_dependencies in the policy.
    """
    policy = load_policy(policy_path)
    source_root = Path(repo_path) / policy["repo"].get("source_root", "src")

    patterns = [
        r"requests\.(get|post|put|patch|delete)\(",
        r"httpx\.(get|post|put|patch|delete)\(",
        r"grpc\.",
    ]

    findings = []

    for service_name, service_policy in policy.get("services", {}).items():
        service_dir = source_root / service_name
        if not service_dir.exists():
            continue

        allowed = set(service_policy.get("allowed_sync_dependencies", []))

        for py_file in service_dir.rglob("*.py"):
            text = py_file.read_text(encoding="utf-8", errors="ignore")
            if any(re.search(pattern, text) for pattern in patterns):
                findings.append({
                    "check": "sync_service_calls",
                    "severity": "warning",
                    "service": service_name,
                    "file": str(py_file),
                    "allowed_sync_dependencies": sorted(allowed),
                    "message": (
                        "Synchronous call detected. Agent should judge whether "
                        "this coupling is intentional, temporary, or architectural drift."
                    ),
                })

    return {
        "status": "review" if findings else "pass",
        "findings": findings,
    }


def collect_fitness_evidence(
    repo_path: str = ".",
    policy_path: str = "fitness_policy.yaml",
) -> dict[str, Any]:
    """
    Aggregate evidence for the agentic fitness-function judge.
    """
    policy = load_policy(policy_path)
    base_ref = policy["repo"].get("base_ref", "origin/main")
    head_ref = policy["repo"].get("head_ref", "HEAD")

    return {
        "policy": policy,
        "git": get_git_diff(repo_path, base_ref, head_ref),
        "deterministic_checks": {
            "boundary_imports": scan_boundary_imports(repo_path, policy_path),
            "contract_changes": scan_contract_changes(repo_path, policy_path),
            "sync_service_calls": scan_sync_service_calls(repo_path, policy_path),
        },
    }


def write_fitness_report(
    report_json: str,
    output_path: str = "agentic-fitness-report.json",
) -> dict[str, Any]:
    """
    Persist the agent's structured verdict as an audit artifact.
    """
    try:
        parsed = json.loads(report_json)
    except json.JSONDecodeError as exc:
        return {
            "status": "error",
            "message": f"Report is not valid JSON: {exc}",
        }

    Path(output_path).write_text(
        json.dumps(parsed, indent=2),
        encoding="utf-8",
    )

    return {
        "status": "success",
        "output_path": output_path,
    }
