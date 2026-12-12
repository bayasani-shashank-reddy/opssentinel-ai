"""MCP-compatible tool registry with explicit human-approval annotations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MCPToolSpec:
    """Schema specification for an MCP-compatible tool exposed to OpsSentinel agents."""

    name: str
    server: str
    description: str
    requires_approval: bool
    input_schema: dict[str, Any]


MCP_TOOLS: list[MCPToolSpec] = [
    MCPToolSpec(
        name="fetch_alert",
        server="alerts_mcp",
        description="Read normalized infrastructure alert payload and affected service metadata.",
        requires_approval=False,
        input_schema={"type": "object", "properties": {"incident_code": {"type": "string"}}, "required": ["incident_code"]},
    ),
    MCPToolSpec(
        name="query_logs",
        server="logs_mcp",
        description="Fetch raw application logs for an incident window prior to ContextCompactor summarization.",
        requires_approval=False,
        input_schema={"type": "object", "properties": {"service": {"type": "string"}}, "required": ["service"]},
    ),
    MCPToolSpec(
        name="query_timeseries",
        server="metrics_mcp",
        description="Retrieve CPU, memory, latency, DB pool, error rate, and availability series.",
        requires_approval=False,
        input_schema={"type": "object", "properties": {"service": {"type": "string"}}, "required": ["service"]},
    ),
    MCPToolSpec(
        name="search_similar_incidents",
        server="memory_mcp",
        description="Query persistent SQLite incident memory for past root causes, human decisions, and verification outcomes.",
        requires_approval=False,
        input_schema={"type": "object", "properties": {"service": {"type": "string"}, "incident_type": {"type": "string"}}},
    ),
    MCPToolSpec(
        name="load_skill",
        server="runbook_mcp",
        description="Deferred loader that retrieves the full SKILL.md runbook only when a trigger matches.",
        requires_approval=False,
        input_schema={"type": "object", "properties": {"scenario_key": {"type": "string"}}, "required": ["scenario_key"]},
    ),
    MCPToolSpec(
        name="run_diagnostic_sandbox",
        server="sandbox_mcp",
        description="Run AST-validated Python diagnostic verification script in an isolated subprocess.",
        requires_approval=False,
        input_schema={"type": "object", "properties": {"scenario_key": {"type": "string"}}, "required": ["scenario_key"]},
    ),
    MCPToolSpec(
        name="execute_remediation_action",
        server="remediation_mcp",
        description="Execute state-changing simulated infrastructure remediation (GATED BY MANDATORY HUMAN APPROVAL).",
        requires_approval=True,
        input_schema={
            "type": "object",
            "properties": {
                "action_name": {"type": "string"},
                "target_service": {"type": "string"},
                "approval_id": {"type": "integer"},
            },
            "required": ["action_name", "target_service", "approval_id"],
        },
    ),
]


def export_mcp_tools() -> list[dict[str, Any]]:
    """Serialize registered MCP tool definitions for API/UI/TrueForge inspection."""
    return [
        {
            "name": t.name,
            "server": t.server,
            "description": t.description,
            "requires_approval": t.requires_approval,
            "input_schema": t.input_schema,
        }
        for t in MCP_TOOLS
    ]
