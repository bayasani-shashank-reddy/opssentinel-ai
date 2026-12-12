"""Pydantic request and response models for the OpsSentinel AI FastAPI service."""

from __future__ import annotations

from typing import Literal
from pydantic import BaseModel, Field


class CreateIncidentRequest(BaseModel):
    scenario_key: Literal[
        "db_connection_failure",
        "memory_exhaustion",
        "api_timeout_deployment",
        "high_cpu_usage",
    ] = "db_connection_failure"
    failure_drill_mode: Literal[
        "log_agent_timeout",
        "conflicting_findings",
        "verification_failure",
    ] | None = None
    custom_title: str | None = Field(default=None, max_length=180)
    custom_service: str | None = Field(default=None, max_length=80)


class ApprovalDecisionRequest(BaseModel):
    decision: Literal["APPROVE", "REJECT", "REQUEST_MODIFICATION"]
    operator_name: str = Field(default="sre-lead@aavishpa.local", min_length=2, max_length=80)
    operator_note: str = Field(default="", max_length=400)
