"""Six specialized sub-agents with strict Pydantic output contracts."""

from __future__ import annotations

import time
from typing import Any
from pydantic import BaseModel, Field

from agents.compactor import compact_logs, summarize_metrics_series
from agents.llm_client import synthesize_rca_with_gemini_or_fallback
from agents.sandbox import build_verification_script, run_diagnostic_sandbox
from agents.skills_loader import SkillRegistry
from backend.app.config import MAX_AGENT_RETRIES


class MonitoringOutput(BaseModel):
    affected_service: str
    alert_name: str
    severity: str
    matched_skill: str
    prior_memory_count: int
    previously_failed_actions: list[str] = Field(default_factory=list)
    summary: str


class LogAnalysisOutput(BaseModel):
    degraded_mode: bool = False
    retry_count: int = 0
    compacted: dict[str, Any]
    dominant_pattern: str
    error_message: str | None = None


class MetricsAnalysisOutput(BaseModel):
    summary: dict[str, Any]
    anomalies: list[str]
    primary_metric_signal: str


class RCAOutput(BaseModel):
    root_cause: str
    confidence: float
    confidence_explanation: str
    evidence: list[str]
    conflicting_signals: list[str]
    memory_matches: list[dict[str, Any]]
    model_used: str


class RemediationPlanOutput(BaseModel):
    requires_human_approval: bool = True
    blocked_low_confidence: bool = False
    action_name: str
    action_command: str
    target_service: str
    risk_level: str
    blast_radius: str
    expected_outcome: str
    rollback_plan: str
    skill_applied: str
    rationale: str


class VerificationOutput(BaseModel):
    passed: bool
    sandbox_exit_code: int
    sandbox_script: str
    sandbox_output: dict[str, Any]
    pre_metrics: dict[str, Any]
    post_metrics: dict[str, Any]
    summary: str


class MonitoringAgent:
    """Normalizes incoming alerts, checks persistent memory, and selects deferred SKILL.md."""

    def __init__(self, skill_registry: SkillRegistry) -> None:
        self.skill_registry = skill_registry

    def run(
        self,
        *,
        service_name: str,
        severity: str,
        scenario_key: str,
        alert_payload: dict[str, Any],
        memory_matches: list[dict[str, Any]],
    ) -> tuple[MonitoringOutput, int]:
        t0 = time.perf_counter()
        skill = self.skill_registry.load_matching_skill(scenario_key)
        failed_actions = [
            m["recommended_action"]
            for m in memory_matches
            if m.get("verification_passed") is False or m.get("human_decision") == "REJECTED"
        ]
        output = MonitoringOutput(
            affected_service=service_name,
            alert_name=str(alert_payload.get("alert_name", "InfraAlert")),
            severity=severity,
            matched_skill=skill.name if skill else "generic-triage",
            prior_memory_count=len(memory_matches),
            previously_failed_actions=sorted(set(failed_actions)),
            summary=(
                f"Alert '{alert_payload.get('alert_name')}' triaged on {service_name} ({severity}). "
                f"Matched skill '{skill.name if skill else 'none'}'; found {len(memory_matches)} prior memory record(s)."
            ),
        )
        return output, max(1, int((time.perf_counter() - t0) * 1000))


class LogAnalysisAgent:
    """Calls logs_mcp and ContextCompactor with bounded retry on tool timeout."""

    def run(self, *, raw_logs: list[str], failure_drill_mode: str | None) -> tuple[LogAnalysisOutput, int]:
        t0 = time.perf_counter()
        retries = 0

        if failure_drill_mode == "log_agent_timeout":
            for attempt in range(MAX_AGENT_RETRIES + 1):
                if attempt < MAX_AGENT_RETRIES:
                    retries += 1
                    continue
            # All bounded retries exhausted -> safe degraded continuation
            empty_compacted = {
                "raw_line_count": len(raw_logs),
                "compacted_line_count": 0,
                "raw_chars": sum(len(l) for l in raw_logs),
                "compacted_chars": 0,
                "token_reduction_pct": 0.0,
                "info_lines_dropped": 0,
                "error_count": 0,
                "warn_count": 0,
                "top_error_signatures": [],
                "top_warning_signatures": [],
                "sample_critical_tail": [],
            }
            output = LogAnalysisOutput(
                degraded_mode=True,
                retry_count=retries,
                compacted=empty_compacted,
                dominant_pattern="Unavailable (logs_mcp timed out after bounded retries)",
                error_message="logs_mcp.query_logs timed out after 1 retry; continuing in metrics-only degraded mode.",
            )
            return output, max(5, int((time.perf_counter() - t0) * 1000))

        compacted = compact_logs(raw_logs)
        top_errs = compacted["top_error_signatures"]
        dominant = top_errs[0]["signature"] if top_errs else "No critical error signatures detected"
        output = LogAnalysisOutput(
            degraded_mode=False,
            retry_count=0,
            compacted=compacted,
            dominant_pattern=dominant,
        )
        return output, max(2, int((time.perf_counter() - t0) * 1000))


class MetricsAnalysisAgent:
    """Evaluates time-series telemetry and extracts statistical anomalies."""

    def run(self, *, metrics_series: list[dict[str, Any]]) -> tuple[MetricsAnalysisOutput, int]:
        t0 = time.perf_counter()
        summary = summarize_metrics_series(metrics_series)
        anomalies = summary.get("anomalies", [])
        latest = summary.get("latest", {})

        if latest.get("db_connections_pct", 0) >= 88:
            signal = "db_pool_saturation"
        elif latest.get("memory_pct", 0) >= 88:
            signal = "memory_oom_pressure"
        elif latest.get("cpu_pct", 0) >= 88:
            signal = "cpu_saturation"
        elif latest.get("latency_ms", 0) >= 1500 and latest.get("error_rate_pct", 0) >= 10:
            signal = "upstream_timeout_regression"
        else:
            signal = "general_degradation"

        output = MetricsAnalysisOutput(
            summary=summary,
            anomalies=anomalies,
            primary_metric_signal=signal,
        )
        return output, max(2, int((time.perf_counter() - t0) * 1000))


class RootCauseAnalysisAgent:
    """Correlates monitor, compacted logs, metrics, and memory; detects conflicts."""

    def run(
        self,
        *,
        incident_title: str,
        service_name: str,
        scenario_key: str,
        monitoring: MonitoringOutput,
        logs: LogAnalysisOutput,
        metrics: MetricsAnalysisOutput,
        memory_matches: list[dict[str, Any]],
        failure_drill_mode: str | None,
    ) -> tuple[RCAOutput, int]:
        t0 = time.perf_counter()
        conflicts: list[str] = []
        evidence: list[str] = []

        if logs.degraded_mode:
            evidence.append("DEGRADED MODE: Log evidence unavailable due to logs_mcp timeout; diagnosis relies on metrics & memory.")
        else:
            evidence.append(
                f"Log compactor reduced {logs.compacted['raw_line_count']} lines -> {logs.compacted['compacted_line_count']} signatures "
                f"({logs.compacted['token_reduction_pct']}% reduction). Top error: {logs.dominant_pattern}"
            )

        for anomaly in metrics.anomalies:
            evidence.append(f"Metric anomaly: {anomaly}")

        if memory_matches:
            evidence.append(
                f"Memory matched {len(memory_matches)} past incident(s) on {service_name}; latest outcome: {memory_matches[0]['lesson_summary']}"
            )

        # Conflict check: DB logs vs normal DB metrics (Failure Drill B)
        log_points_to_db = ("HikariPool" in logs.dominant_pattern or "connection" in logs.dominant_pattern.lower())
        db_pct = float(metrics.summary.get("latest", {}).get("db_connections_pct", 0.0))
        if (log_points_to_db and db_pct < 35.0) or failure_drill_mode == "conflicting_findings":
            conflicts.append(
                f"Signal conflict: Logs indicate DB connection pool exhaustion, but metrics show db_connections_pct={db_pct}% alongside cpu_pct={metrics.summary.get('latest', {}).get('cpu_pct')}%."
            )

        # Deterministic scenario diagnosis + calibrated confidence
        cause_map = {
            "db_connection_failure": "Exhausted PostgreSQL connection pool due to leaked idle-in-transaction sessions starving checkout threads.",
            "memory_exhaustion": "Unbounded in-memory invoice buffer causing JVM/worker heap saturation and OOMKills.",
            "api_timeout_deployment": "Canary release v2.14.0 introduced blocking upstream tax-service call causing cascading 504 gateway timeouts.",
            "high_cpu_usage": "Malformed Kafka payload triggered a spin-retry loop without exponential backoff, pinning worker CPU at >98%.",
        }
        base_cause = cause_map.get(scenario_key, f"Service degradation on {service_name}.")

        confidence = 0.89
        if logs.degraded_mode:
            confidence -= 0.19
            explanation = "Degraded-mode confidence (0.70): Log Analysis Agent timed out after retries; metrics and historical memory still indicate clear saturation."
        elif conflicts:
            confidence = 0.42
            base_cause = f"Inconclusive root cause on {service_name}: telemetry signals contradict each other."
            explanation = (
                "Low confidence (0.42 < 0.60 threshold): Log stack traces point to DB pool exhaustion while live metrics show normal DB pool utilization (18%) and high CPU. Human triage required."
            )
        else:
            if memory_matches and any(m.get("verification_passed") for m in memory_matches):
                confidence = min(0.95, confidence + 0.04)
            explanation = (
                f"High confidence ({confidence:.2f}): Corroborated log error signatures, metric saturation anomalies, and {len(memory_matches)} historical memory match(es)."
            )

        fallback_payload = {
            "root_cause": base_cause,
            "confidence": round(confidence, 2),
            "confidence_explanation": explanation,
            "evidence": evidence,
            "conflicting_signals": conflicts,
        }

        if conflicts:
            # Never let an LLM override a hard telemetry conflict escalation
            synthesized, model_used = fallback_payload, "deterministic-safety-gate"
        else:
            synthesized, model_used = synthesize_rca_with_gemini_or_fallback(
                incident_title=incident_title,
                service_name=service_name,
                compacted_logs=logs.compacted,
                metrics_summary=metrics.summary,
                memory_matches=memory_matches,
                fallback_payload=fallback_payload,
            )
            if logs.degraded_mode:
                synthesized["confidence"] = min(float(synthesized["confidence"]), 0.72)

        output = RCAOutput(
            root_cause=str(synthesized["root_cause"]),
            confidence=float(synthesized["confidence"]),
            confidence_explanation=str(synthesized["confidence_explanation"]),
            evidence=[str(e) for e in synthesized["evidence"]],
            conflicting_signals=[str(c) for c in synthesized["conflicting_signals"]],
            memory_matches=memory_matches,
            model_used=model_used,
        )
        return output, max(3, int((time.perf_counter() - t0) * 1000))


class RemediationAgent:
    """Selects safe, skill-backed remediation while avoiding previously failed actions."""

    def __init__(self, skill_registry: SkillRegistry) -> None:
        self.skill_registry = skill_registry

    def run(
        self,
        *,
        scenario_key: str,
        service_name: str,
        rca: RCAOutput,
        previously_failed_actions: list[str],
        operator_modification_note: str | None = None,
    ) -> tuple[RemediationPlanOutput, int]:
        t0 = time.perf_counter()
        skill = self.skill_registry.load_matching_skill(scenario_key)
        skill_name = skill.name if skill else "generic-triage"

        if rca.confidence < 0.60 or rca.conflicting_signals:
            output = RemediationPlanOutput(
                requires_human_approval=True,
                blocked_low_confidence=True,
                action_name="escalate_manual_investigation",
                action_command="NONE (Blocked due to conflicting signals / low RCA confidence)",
                target_service=service_name,
                risk_level="HIGH",
                blast_radius="Automated mutation blocked by safety gate.",
                expected_outcome="Human SRE inspects contradicting telemetry before taking action.",
                rollback_plan="No automated mutation executed.",
                skill_applied=skill_name,
                rationale=f"RCA confidence {rca.confidence:.2f} is below safety threshold 0.60.",
            )
            return output, max(2, int((time.perf_counter() - t0) * 1000))

        # Select primary vs secondary remediation, factoring in memory of failed actions and operator feedback
        if scenario_key == "db_connection_failure":
            if "purge_idle_connections" in previously_failed_actions or (
                operator_modification_note and "restart" in operator_modification_note.lower()
            ):
                action_name = "restart_db_pool"
                cmd = f"pgbouncer-ctl reload-pool --service {service_name} --graceful-timeout 15s"
                blast = "Brief (<3s) connection queue pause for in-flight checkout queries."
                rationale = "Selected rolling pool restart because prior memory or operator modification requested deeper reset."
            else:
                action_name = "purge_idle_connections"
                cmd = f"pg-admin terminate-idle-tx --service {service_name} --min-age 60s"
                blast = "Terminates only idle-in-transaction connections >60s; active queries untouched."
                rationale = "Lowest-risk remediation from db-connection-triage SKILL.md."
        elif scenario_key == "memory_exhaustion":
            action_name = "recycle_worker_pods"
            cmd = f"kubectl rollout restart deployment/{service_name} --max-unavailable=1"
            blast = "Rolling restart of worker pods one by one; transient job requeue possible."
            rationale = "Clears leaked heap buffer safely per cpu-memory-saturation SKILL.md."
        elif scenario_key == "api_timeout_deployment":
            action_name = "rollback_deployment"
            cmd = f"argo-rollouts undo {service_name} --to-revision=v2.13.4"
            blast = "Reverts 100% canary traffic from v2.14.0 back to verified v2.13.4."
            rationale = "Stops 504 error budget burn per api-timeout-rollback SKILL.md."
        else:
            action_name = "scale_service_replicas"
            cmd = f"kubectl scale deployment/{service_name} --replicas=6 && dlq-quarantine --offset=9918273"
            blast = "Adds 2 stateless replicas and isolates malformed Kafka message to DLQ."
            rationale = "Breaks runaway retry loop per cpu-memory-saturation SKILL.md."

        if operator_modification_note:
            rationale += f" | Operator modification applied: '{operator_modification_note}'."

        output = RemediationPlanOutput(
            requires_human_approval=True,
            blocked_low_confidence=False,
            action_name=action_name,
            action_command=cmd,
            target_service=service_name,
            risk_level="MEDIUM" if action_name != "rollback_deployment" else "HIGH",
            blast_radius=blast,
            expected_outcome=f"Restores {service_name} latency, error rate, and availability within SLO thresholds.",
            rollback_plan=f"Revert {action_name} configuration snapshot and escalate to on-call L2.",
            skill_applied=skill_name,
            rationale=rationale,
        )
        return output, max(2, int((time.perf_counter() - t0) * 1000))


class VerificationAgent:
    """Runs isolated AST-validated diagnostic verification script against post-fix state."""

    def run(
        self,
        *,
        scenario_key: str,
        pre_metrics: dict[str, Any],
        post_metrics: dict[str, Any],
    ) -> tuple[VerificationOutput, int]:
        t0 = time.perf_counter()
        script = build_verification_script(scenario_key)
        res = run_diagnostic_sandbox(script, post_metrics)
        passed = bool(res["passed"])
        if passed:
            summary = "Sandboxed diagnostic checks PASSED: all post-remediation metrics returned within healthy SLO thresholds."
        else:
            summary = "Sandboxed diagnostic checks FAILED: simulated service remained degraded after remediation; escalation required."

        output = VerificationOutput(
            passed=passed,
            sandbox_exit_code=int(res["exit_code"]),
            sandbox_script=script,
            sandbox_output=res["output"],
            pre_metrics=pre_metrics,
            post_metrics=post_metrics,
            summary=summary,
        )
        return output, max(5, int((time.perf_counter() - t0) * 1000))
