"""Orchestrator Agent coordinating the full multi-agent incident lifecycle."""

from __future__ import annotations

from datetime import datetime, timezone
import json
import uuid
from typing import Any

from sqlalchemy.orm import Session

from agents.skills_loader import SkillRegistry
from agents.specialists import (
    LogAnalysisAgent,
    MetricsAnalysisAgent,
    MonitoringAgent,
    RCAOutput,
    RemediationAgent,
    RootCauseAnalysisAgent,
    VerificationAgent,
)
from backend.app.scenarios import apply_simulated_remediation, generate_scenario_payload
from database.models import (
    AgentStep,
    ApprovalRequest,
    Incident,
    IncidentMemory,
    IncidentReport,
    RCAReport,
    VerificationResult,
    utc_now,
)


class OrchestratorAgent:
    """Finite-state multi-agent coordinator enforcing approval gates and auditability."""

    def __init__(self) -> None:
        self.skill_registry = SkillRegistry()
        self.monitoring_agent = MonitoringAgent(self.skill_registry)
        self.log_agent = LogAnalysisAgent()
        self.metrics_agent = MetricsAnalysisAgent()
        self.rca_agent = RootCauseAnalysisAgent()
        self.remediation_agent = RemediationAgent(self.skill_registry)
        self.verification_agent = VerificationAgent()

    def _query_memory(self, db: Session, service_name: str, scenario_key: str) -> list[dict[str, Any]]:
        rows = (
            db.query(IncidentMemory)
            .filter(
                (IncidentMemory.service_name == service_name)
                | (IncidentMemory.incident_type == scenario_key)
            )
            .order_by(IncidentMemory.created_at.desc())
            .limit(5)
            .all()
        )
        return [
            {
                "incident_code": r.incident_code,
                "service_name": r.service_name,
                "incident_type": r.incident_type,
                "root_cause": r.root_cause,
                "recommended_action": r.recommended_action,
                "human_decision": r.human_decision,
                "verification_passed": r.verification_passed,
                "lesson_summary": r.lesson_summary,
            }
            for r in rows
        ]

    def _record_step(
        self,
        db: Session,
        *,
        incident_id: int,
        agent_name: str,
        step_order: int,
        status: str,
        summary: str,
        input_snapshot: Any,
        output_payload: Any,
        tool_calls: list[str],
        retry_count: int = 0,
        duration_ms: int = 1,
        error_message: str | None = None,
    ) -> None:
        step = AgentStep(
            incident_id=incident_id,
            agent_name=agent_name,
            step_order=step_order,
            status=status,
            summary=summary,
            input_snapshot_json=json.dumps(input_snapshot),
            output_payload_json=json.dumps(output_payload),
            tool_calls_json=json.dumps(tool_calls),
            retry_count=retry_count,
            duration_ms=duration_ms,
            error_message=error_message,
        )
        db.add(step)

    def _record_memory_and_report(
        self,
        db: Session,
        *,
        incident: Incident,
        root_cause: str,
        error_signature: str,
        recommended_action: str,
        human_decision: str,
        verification_passed: bool | None,
        action_summary: str,
        verification_summary: str,
    ) -> None:
        if verification_passed is True:
            lesson = f"Action '{recommended_action}' verified healthy on {incident.service_name}."
        elif verification_passed is False:
            lesson = f"WARNING: Action '{recommended_action}' FAILED post-fix verification on {incident.service_name}; avoid repeating blindly."
        else:
            lesson = f"Operator decision '{human_decision}' recorded for '{recommended_action}' on {incident.service_name}."

        mem = IncidentMemory(
            incident_id=incident.id,
            incident_code=incident.incident_code,
            service_name=incident.service_name,
            incident_type=incident.scenario_key,
            severity=incident.severity,
            error_signature=error_signature[:235],
            root_cause=root_cause,
            recommended_action=recommended_action,
            human_decision=human_decision,
            verification_passed=verification_passed,
            lesson_summary=lesson,
        )
        db.add(mem)

        mttr = max(1, int((utc_now() - incident.created_at).total_seconds()))
        exec_summary = (
            f"[{incident.incident_code}] {incident.title} ({incident.severity}) -> "
            f"Status: {incident.status}. Root Cause: {root_cause}"
        )
        report_md = (
            f"# Incident Report: {incident.incident_code}\n\n"
            f"- **Title:** {incident.title}\n"
            f"- **Service:** {incident.service_name}\n"
            f"- **Severity:** {incident.severity}\n"
            f"- **Final Status:** {incident.status}\n"
            f"- **MTTR:** {mttr}s\n\n"
            f"## Probable Root Cause\n{root_cause}\n\n"
            f"## Actions & Human Decision\n{action_summary}\n\n"
            f"## Verification Outcome\n{verification_summary}\n"
        )
        existing_report = db.query(IncidentReport).filter(IncidentReport.incident_id == incident.id).first()
        if existing_report:
            existing_report.executive_summary = exec_summary
            existing_report.mttr_seconds = mttr
            existing_report.action_summary = action_summary
            existing_report.verification_summary = verification_summary
            existing_report.report_markdown = report_md
        else:
            db.add(
                IncidentReport(
                    incident_id=incident.id,
                    executive_summary=exec_summary,
                    mttr_seconds=mttr,
                    action_summary=action_summary,
                    verification_summary=verification_summary,
                    report_markdown=report_md,
                )
            )

    def create_and_investigate_incident(
        self,
        db: Session,
        *,
        scenario_key: str,
        failure_drill_mode: str | None = None,
        custom_title: str | None = None,
        custom_service: str | None = None,
    ) -> Incident:
        """Create an incident and execute Orchestrator -> Monitor -> Logs -> Metrics -> RCA -> Remediation -> ApprovalGate."""
        payload = generate_scenario_payload(
            scenario_key=scenario_key,
            failure_drill_mode=failure_drill_mode,
            custom_title=custom_title,
            custom_service=custom_service,
        )
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d")
        incident_code = f"INC-{stamp}-{uuid.uuid4().hex[:4].upper()}"

        incident = Incident(
            incident_code=incident_code,
            title=payload["title"],
            scenario_key=scenario_key,
            service_name=payload["service_name"],
            severity=payload["severity"],
            status="INVESTIGATING",
            failure_drill_mode=failure_drill_mode,
            alert_payload_json=json.dumps(payload["alert_payload"]),
            raw_logs_json=json.dumps(payload["raw_logs"]),
            metrics_series_json=json.dumps(payload["metrics_series"]),
            simulated_state_json=json.dumps(payload["simulated_state"]),
        )
        db.add(incident)
        db.flush()

        # Step 1: Orchestrator Initialization
        self._record_step(
            db,
            incident_id=incident.id,
            agent_name="OrchestratorAgent",
            step_order=1,
            status="COMPLETED",
            summary=f"Initialized multi-agent investigation pipeline for {incident_code} ({scenario_key}).",
            input_snapshot={"scenario_key": scenario_key, "failure_drill_mode": failure_drill_mode},
            output_payload={"pipeline": ["MonitoringAgent", "LogAnalysisAgent", "MetricsAnalysisAgent", "RootCauseAnalysisAgent", "RemediationAgent", "ApprovalGate"]},
            tool_calls=["alerts_mcp.fetch_alert"],
            duration_ms=2,
        )

        # Step 2: Monitoring Agent
        memory_matches = self._query_memory(db, incident.service_name, scenario_key)
        mon_out, mon_ms = self.monitoring_agent.run(
            service_name=incident.service_name,
            severity=incident.severity,
            scenario_key=scenario_key,
            alert_payload=payload["alert_payload"],
            memory_matches=memory_matches,
        )
        self._record_step(
            db,
            incident_id=incident.id,
            agent_name="MonitoringAgent",
            step_order=2,
            status="COMPLETED",
            summary=mon_out.summary,
            input_snapshot={"alert_name": payload["alert_payload"].get("alert_name")},
            output_payload=mon_out.model_dump(),
            tool_calls=["alerts_mcp.fetch_alert", "memory_mcp.search_similar_incidents", "runbook_mcp.load_skill"],
            duration_ms=mon_ms,
        )

        # Step 3: Log Analysis Agent (with ContextCompactor & bounded retry)
        log_out, log_ms = self.log_agent.run(raw_logs=payload["raw_logs"], failure_drill_mode=failure_drill_mode)
        incident.compacted_logs_json = json.dumps(log_out.compacted)
        self._record_step(
            db,
            incident_id=incident.id,
            agent_name="LogAnalysisAgent",
            step_order=3,
            status="DEGRADED" if log_out.degraded_mode else "COMPLETED",
            summary=(
                log_out.error_message
                if log_out.degraded_mode
                else f"Compacted {log_out.compacted['raw_line_count']} log lines to {log_out.compacted['compacted_line_count']} signatures ({log_out.compacted['token_reduction_pct']}% reduction)."
            ),
            input_snapshot={"raw_line_count": len(payload["raw_logs"])},
            output_payload=log_out.model_dump(),
            tool_calls=["logs_mcp.query_logs"],
            retry_count=log_out.retry_count,
            duration_ms=log_ms,
            error_message=log_out.error_message,
        )

        # Step 4: Metrics Analysis Agent
        met_out, met_ms = self.metrics_agent.run(metrics_series=payload["metrics_series"])
        self._record_step(
            db,
            incident_id=incident.id,
            agent_name="MetricsAnalysisAgent",
            step_order=4,
            status="COMPLETED",
            summary=f"Analyzed {met_out.summary['points']} telemetry points; signal={met_out.primary_metric_signal}; anomalies={len(met_out.anomalies)}.",
            input_snapshot={"series_points": len(payload["metrics_series"])},
            output_payload=met_out.model_dump(),
            tool_calls=["metrics_mcp.query_timeseries"],
            duration_ms=met_ms,
        )

        # Step 5: Root Cause Analysis Agent
        rca_out, rca_ms = self.rca_agent.run(
            incident_title=incident.title,
            service_name=incident.service_name,
            scenario_key=scenario_key,
            monitoring=mon_out,
            logs=log_out,
            metrics=met_out,
            memory_matches=memory_matches,
            failure_drill_mode=failure_drill_mode,
        )
        db.add(
            RCAReport(
                incident_id=incident.id,
                root_cause=rca_out.root_cause,
                confidence=rca_out.confidence,
                confidence_explanation=rca_out.confidence_explanation,
                evidence_json=json.dumps(rca_out.evidence),
                conflicting_signals_json=json.dumps(rca_out.conflicting_signals),
                memory_matches_json=json.dumps(rca_out.memory_matches),
                model_used=rca_out.model_used,
            )
        )
        self._record_step(
            db,
            incident_id=incident.id,
            agent_name="RootCauseAnalysisAgent",
            step_order=5,
            status="WARNING" if rca_out.conflicting_signals else "COMPLETED",
            summary=f"Confidence {rca_out.confidence:.2f} ({rca_out.model_used}): {rca_out.root_cause}",
            input_snapshot={"matched_memory": len(memory_matches), "log_degraded": log_out.degraded_mode},
            output_payload=rca_out.model_dump(),
            tool_calls=["memory_mcp.search_similar_incidents"],
            duration_ms=rca_ms,
        )

        # Step 6: Remediation Agent -> Mandatory Human Approval Gate
        rem_out, rem_ms = self.remediation_agent.run(
            scenario_key=scenario_key,
            service_name=incident.service_name,
            rca=rca_out,
            previously_failed_actions=mon_out.previously_failed_actions,
        )
        self._record_step(
            db,
            incident_id=incident.id,
            agent_name="RemediationAgent",
            step_order=6,
            status="BLOCKED_FOR_ESCALATION" if rem_out.blocked_low_confidence else "AWAITING_APPROVAL",
            summary=(
                f"Blocked automated fix proposal due to low confidence ({rca_out.confidence:.2f} < 0.60); escalated to human operator."
                if rem_out.blocked_low_confidence
                else f"Proposed '{rem_out.action_name}' via skill '{rem_out.skill_applied}'. Paused at mandatory Human Approval Gate."
            ),
            input_snapshot={"skill": mon_out.matched_skill, "avoided_actions": mon_out.previously_failed_actions},
            output_payload=rem_out.model_dump(),
            tool_calls=["runbook_mcp.load_skill"],
            duration_ms=rem_ms,
        )

        if rem_out.blocked_low_confidence:
            incident.status = "ESCALATED"
            self._record_memory_and_report(
                db,
                incident=incident,
                root_cause=rca_out.root_cause,
                error_signature=log_out.dominant_pattern,
                recommended_action=rem_out.action_name,
                human_decision="AUTO_ESCALATED",
                verification_passed=None,
                action_summary="Automated remediation blocked because telemetry signals conflicted (confidence 0.42 < 0.60).",
                verification_summary="No infrastructure mutation executed; escalated for manual SRE inspection.",
            )
        else:
            incident.status = "AWAITING_APPROVAL"
            db.add(
                ApprovalRequest(
                    incident_id=incident.id,
                    action_name=rem_out.action_name,
                    action_command=rem_out.action_command,
                    target_service=rem_out.target_service,
                    risk_level=rem_out.risk_level,
                    blast_radius=rem_out.blast_radius,
                    expected_outcome=rem_out.expected_outcome,
                    rollback_plan=rem_out.rollback_plan,
                    status="PENDING",
                )
            )

        db.commit()
        db.refresh(incident)
        return incident

    def process_human_decision(
        self,
        db: Session,
        *,
        incident: Incident,
        decision: str,
        operator_name: str,
        operator_note: str = "",
    ) -> Incident:
        """Process Approve / Reject / Request Modification on the active approval request."""
        approval = (
            db.query(ApprovalRequest)
            .filter(ApprovalRequest.incident_id == incident.id, ApprovalRequest.status == "PENDING")
            .order_by(ApprovalRequest.created_at.desc())
            .first()
        )
        if not approval:
            raise ValueError("No pending approval request found for this incident.")

        rca = incident.rca_report
        compacted = json.loads(incident.compacted_logs_json or "{}")
        top_sig = (
            compacted.get("top_error_signatures", [{}])[0].get("signature", incident.title)
            if compacted.get("top_error_signatures")
            else incident.title
        )
        next_order = len(incident.agent_steps) + 1

        decision_upper = decision.upper()
        approval.operator_name = operator_name
        approval.operator_note = operator_note
        approval.decided_at = utc_now()

        if decision_upper == "REJECT":
            approval.status = "REJECTED"
            incident.status = "ESCALATED"
            self._record_step(
                db,
                incident_id=incident.id,
                agent_name="HumanApprovalGate",
                step_order=next_order,
                status="REJECTED",
                summary=f"Operator {operator_name} REJECTED '{approval.action_name}'. Note: {operator_note or 'None'}.",
                input_snapshot={"action_name": approval.action_name},
                output_payload={"decision": "REJECTED", "operator": operator_name, "note": operator_note},
                tool_calls=[],
                duration_ms=1,
            )
            self._record_memory_and_report(
                db,
                incident=incident,
                root_cause=rca.root_cause if rca else incident.title,
                error_signature=top_sig,
                recommended_action=approval.action_name,
                human_decision="REJECTED",
                verification_passed=None,
                action_summary=f"Proposed action '{approval.action_name}' was REJECTED by {operator_name}. Note: {operator_note or 'N/A'}.",
                verification_summary="No remediation executed due to human rejection; incident escalated.",
            )
            db.commit()
            db.refresh(incident)
            return incident

        if decision_upper == "REQUEST_MODIFICATION":
            approval.status = "MODIFICATION_REQUESTED"
            self._record_step(
                db,
                incident_id=incident.id,
                agent_name="HumanApprovalGate",
                step_order=next_order,
                status="MODIFICATION_REQUESTED",
                summary=f"Operator {operator_name} requested modification: {operator_note}",
                input_snapshot={"previous_action": approval.action_name},
                output_payload={"decision": "MODIFICATION_REQUESTED", "note": operator_note},
                tool_calls=[],
                duration_ms=1,
            )
            rca_out = RCAOutput(
                root_cause=rca.root_cause,
                confidence=rca.confidence,
                confidence_explanation=rca.confidence_explanation,
                evidence=json.loads(rca.evidence_json),
                conflicting_signals=json.loads(rca.conflicting_signals_json),
                memory_matches=json.loads(rca.memory_matches_json),
                model_used=rca.model_used,
            )
            rem_out, rem_ms = self.remediation_agent.run(
                scenario_key=incident.scenario_key,
                service_name=incident.service_name,
                rca=rca_out,
                previously_failed_actions=[],
                operator_modification_note=operator_note,
            )
            self._record_step(
                db,
                incident_id=incident.id,
                agent_name="RemediationAgent",
                step_order=next_order + 1,
                status="AWAITING_APPROVAL",
                summary=f"Revised remediation plan -> '{rem_out.action_name}' based on operator guidance.",
                input_snapshot={"operator_note": operator_note},
                output_payload=rem_out.model_dump(),
                tool_calls=["runbook_mcp.load_skill"],
                duration_ms=rem_ms,
            )
            db.add(
                ApprovalRequest(
                    incident_id=incident.id,
                    action_name=rem_out.action_name,
                    action_command=rem_out.action_command,
                    target_service=rem_out.target_service,
                    risk_level=rem_out.risk_level,
                    blast_radius=rem_out.blast_radius,
                    expected_outcome=rem_out.expected_outcome,
                    rollback_plan=rem_out.rollback_plan,
                    status="PENDING",
                )
            )
            incident.status = "AWAITING_APPROVAL"
            db.commit()
            db.refresh(incident)
            return incident

        if decision_upper != "APPROVE":
            raise ValueError(f"Unsupported decision: {decision}")

        # APPROVE -> Execute simulated remediation -> Sandboxed Verification
        approval.status = "APPROVED"
        sim_state = json.loads(incident.simulated_state_json)
        pre_metrics = dict(sim_state["current_metrics"])
        updated_state = apply_simulated_remediation(sim_state, approval.action_name)
        incident.simulated_state_json = json.dumps(updated_state)
        post_metrics = dict(updated_state["current_metrics"])

        self._record_step(
            db,
            incident_id=incident.id,
            agent_name="RemediationExecutor",
            step_order=next_order,
            status="COMPLETED",
            summary=f"Human approval #{approval.id} granted by {operator_name}. Executed simulated '{approval.action_name}'.",
            input_snapshot={"approval_id": approval.id, "command": approval.action_command},
            output_payload={"post_metrics": post_metrics, "action": approval.action_name},
            tool_calls=["remediation_mcp.execute_action"],
            duration_ms=4,
        )

        ver_out, ver_ms = self.verification_agent.run(
            scenario_key=incident.scenario_key,
            pre_metrics=pre_metrics,
            post_metrics=post_metrics,
        )
        db.add(
            VerificationResult(
                incident_id=incident.id,
                remediation_executed=approval.action_name,
                sandbox_script=ver_out.sandbox_script,
                sandbox_exit_code=ver_out.sandbox_exit_code,
                sandbox_output_json=json.dumps(ver_out.sandbox_output),
                passed=ver_out.passed,
                pre_metrics_json=json.dumps(ver_out.pre_metrics),
                post_metrics_json=json.dumps(ver_out.post_metrics),
                summary=ver_out.summary,
            )
        )

        if ver_out.passed:
            incident.status = "RESOLVED"
            incident.resolved_at = utc_now()
            step_status = "COMPLETED"
        else:
            incident.status = "ESCALATED"
            step_status = "FAILED"

        self._record_step(
            db,
            incident_id=incident.id,
            agent_name="VerificationAgent",
            step_order=next_order + 1,
            status=step_status,
            summary=ver_out.summary,
            input_snapshot={"post_metrics": post_metrics},
            output_payload=ver_out.model_dump(),
            tool_calls=["sandbox_mcp.run_diagnostic_sandbox"],
            duration_ms=ver_ms,
            error_message=None if ver_out.passed else "Post-remediation SLO verification failed.",
        )

        self._record_memory_and_report(
            db,
            incident=incident,
            root_cause=rca.root_cause if rca else incident.title,
            error_signature=top_sig,
            recommended_action=approval.action_name,
            human_decision="APPROVED",
            verification_passed=ver_out.passed,
            action_summary=f"Approved by {operator_name}: executed '{approval.action_command}'.",
            verification_summary=ver_out.summary,
        )

        db.commit()
        db.refresh(incident)
        return incident
