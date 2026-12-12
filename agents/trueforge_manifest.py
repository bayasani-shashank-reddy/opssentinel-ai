"""TrueForge capability mapping, MCP tools, Skills, and runtime disclosure manifest."""

from __future__ import annotations

from typing import Any

from agents.skills_loader import SkillRegistry
from agents.tools import export_mcp_tools
from backend.app.config import GEMINI_API_KEY, GEMINI_MODEL


def build_trueforge_manifest() -> dict[str, Any]:
    """Return accurate capability & integration metadata for TrueForge / dashboard inspection."""
    registry = SkillRegistry()
    return {
        "project": "OpsSentinel AI",
        "team": "Aavishpa",
        "track": "Web2 — Agentic AI & Automation (Sub-Track 04: Incident Response Agent)",
        "model_routing": {
            "primary_provider": "Google Gemini API (google-genai)",
            "model": GEMINI_MODEL,
            "configured": bool(GEMINI_API_KEY),
            "fallback": "deterministic-evidence-synthesizer (zero-cost offline fallback)",
            "rationale": "Low latency, structured JSON output, free-tier Round 1 compliance, and deterministic reliability.",
        },
        "capabilities_used": [
            {
                "id": "01",
                "name": "Tool Approval (Compulsory)",
                "where_used": "HumanApprovalGate before remediation_mcp.execute_action",
                "why_needed": "Prevents unverified pool restarts, pod recycles, or canary rollbacks on false positives.",
            },
            {
                "id": "02",
                "name": "Sub-Agents",
                "where_used": "Orchestrator -> Monitoring, Logs, Metrics, RCA, Remediation, Verification",
                "why_needed": "Separates noisy log compaction, metric math, RCA reasoning, and independent post-fix checks.",
            },
            {
                "id": "03",
                "name": "Memory",
                "where_used": "SQLite incident_memory queried by MonitoringAgent & RCAAgent",
                "why_needed": "Surfaces prior fixes and blocks repeating remediations that previously failed verification.",
            },
            {
                "id": "04",
                "name": "Context Engineering",
                "where_used": "ContextCompactor (logs) + Deferred SkillRegistry (SKILL.md)",
                "why_needed": "Prevents 140+ noisy log lines and unused runbooks from overflowing prompt context.",
            },
            {
                "id": "05",
                "name": "MCP Tools & Skills",
                "where_used": "7 typed MCP tools across 6 servers + 3 modular SKILL.md packs",
                "why_needed": "Standardizes telemetry/action contracts and grounds remediation in vetted SRE runbooks.",
            },
            {
                "id": "06",
                "name": "Sandboxed Code Execution",
                "where_used": "DiagnosticSandbox during VerificationAgent",
                "why_needed": "Runs AST-allowlisted verification code in an isolated Python subprocess before marking resolved.",
            },
        ],
        "mcp_tools": export_mcp_tools(),
        "skills": registry.list_index(),
        "interface": "FastAPI HTTP API + React SRE Operations Dashboard (TrueForge-aligned runtime adapter)",
    }
