"""Serialization helpers translating SQLAlchemy ORM models into JSON responses."""

from __future__ import annotations

import json
from typing import Any

from database.models import ApprovalRequest, Incident, IncidentMemory, IncidentReport


def _loads(raw: str | None, default: Any) -> Any:
    if not raw:
        return default
    return json.loads(raw)


def serialize_incident_summary(inc: Incident) -> dict[str, Any]:
    sim_state = _loads(inc.simulated_state_json, {})
    return {
        "id": inc.id,
        "incident_code": inc.incident_code,
        "title": inc.title,
        "scenario_key": inc.scenario_key,
        "service_name": inc.service_name,
        "severity": inc.severity,
        "status": inc.status,
        "failure_drill_mode": inc.failure_drill_mode,
        "healthy": bool(sim_state.get("healthy", False)),
        "current_metrics": sim_state.get("current_metrics", {}),
        "created_at": inc.created_at.isoformat() + "Z",
        "updated_at": inc.updated_at.isoformat() + "Z",
        "resolved_at": inc.resolved_at.isoformat() + "Z" if inc.resolved_at else None,
        "rca_confidence": inc.rca_report.confidence if inc.rca_report else None,
        "root_cause": inc.rca_report.root_cause if inc.rca_report else None,
    }


def serialize_incident_detail(inc: Incident) -> dict[str, Any]:
    base = serialize_incident_summary(inc)
    base["alert_payload"] = _loads(inc.alert_payload_json, {})
    base["raw_logs"] = _loads(inc.raw_logs_json, [])
    base["compacted_logs"] = _loads(inc.compacted_logs_json, {})
    base["metrics_series"] = _loads(inc.metrics_series_json, [])
    base["simulated_state"] = _loads(inc.simulated_state_json, {})
    base["agent_steps"] = [
        {
            "id": s.id,
            "agent_name": s.agent_name,
            "step_order": s.step_order,
            "status": s.status,
            "summary": s.summary,
            "input_snapshot": _loads(s.input_snapshot_json, {}),
            "output_payload": _loads(s.output_payload_json, {}),
            "tool_calls": _loads(s.tool_calls_json, []),
            "retry_count": s.retry_count,
            "duration_ms": s.duration_ms,
            "error_message": s.error_message,
            "created_at": s.created_at.isoformat() + "Z",
        }
        for s in sorted(inc.agent_steps, key=lambda x: x.step_order)
    ]
    base["rca_report"] = (
        {
            "root_cause": inc.rca_report.root_cause,
            "confidence": inc.rca_report.confidence,
            "confidence_explanation": inc.rca_report.confidence_explanation,
            "evidence": _loads(inc.rca_report.evidence_json, []),
            "conflicting_signals": _loads(inc.rca_report.conflicting_signals_json, []),
            "memory_matches": _loads(inc.rca_report.memory_matches_json, []),
            "model_used": inc.rca_report.model_used,
            "created_at": inc.rca_report.created_at.isoformat() + "Z",
        }
        if inc.rca_report
        else None
    )
    base["approvals"] = [serialize_approval(a, inc) for a in sorted(inc.approvals, key=lambda x: x.id, reverse=True)]
    base["verifications"] = [
        {
            "id": v.id,
            "remediation_executed": v.remediation_executed,
            "sandbox_script": v.sandbox_script,
            "sandbox_exit_code": v.sandbox_exit_code,
            "sandbox_output": _loads(v.sandbox_output_json, {}),
            "passed": v.passed,
            "pre_metrics": _loads(v.pre_metrics_json, {}),
            "post_metrics": _loads(v.post_metrics_json, {}),
            "summary": v.summary,
            "created_at": v.created_at.isoformat() + "Z",
        }
        for v in sorted(inc.verifications, key=lambda x: x.id, reverse=True)
    ]
    base["report"] = serialize_report(inc.report, inc) if inc.report else None
    return base


def serialize_approval(a: ApprovalRequest, inc: Incident | None = None) -> dict[str, Any]:
    parent = inc or a.incident
    return {
        "id": a.id,
        "incident_id": a.incident_id,
        "incident_code": parent.incident_code if parent else None,
        "incident_title": parent.title if parent else None,
        "severity": parent.severity if parent else None,
        "root_cause": parent.rca_report.root_cause if (parent and parent.rca_report) else None,
        "confidence": parent.rca_report.confidence if (parent and parent.rca_report) else None,
        "action_name": a.action_name,
        "action_command": a.action_command,
        "target_service": a.target_service,
        "risk_level": a.risk_level,
        "blast_radius": a.blast_radius,
        "expected_outcome": a.expected_outcome,
        "rollback_plan": a.rollback_plan,
        "status": a.status,
        "operator_name": a.operator_name,
        "operator_note": a.operator_note,
        "decided_at": a.decided_at.isoformat() + "Z" if a.decided_at else None,
        "created_at": a.created_at.isoformat() + "Z",
    }


def serialize_memory(m: IncidentMemory) -> dict[str, Any]:
    return {
        "id": m.id,
        "incident_code": m.incident_code,
        "service_name": m.service_name,
        "incident_type": m.incident_type,
        "severity": m.severity,
        "error_signature": m.error_signature,
        "root_cause": m.root_cause,
        "recommended_action": m.recommended_action,
        "human_decision": m.human_decision,
        "verification_passed": m.verification_passed,
        "lesson_summary": m.lesson_summary,
        "created_at": m.created_at.isoformat() + "Z",
    }


def serialize_report(r: IncidentReport, inc: Incident | None = None) -> dict[str, Any]:
    parent = inc or r.incident
    return {
        "id": r.id,
        "incident_code": parent.incident_code if parent else None,
        "title": parent.title if parent else None,
        "service_name": parent.service_name if parent else None,
        "severity": parent.severity if parent else None,
        "status": parent.status if parent else None,
        "executive_summary": r.executive_summary,
        "mttr_seconds": r.mttr_seconds,
        "action_summary": r.action_summary,
        "verification_summary": r.verification_summary,
        "report_markdown": r.report_markdown,
        "created_at": r.created_at.isoformat() + "Z",
    }
