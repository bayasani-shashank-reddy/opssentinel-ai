"""Comprehensive pytest suite for OpsSentinel AI backend, agents, sandbox, memory, and failure drills."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PROTOTYPE_ROOT = Path(__file__).resolve().parents[1]
if str(PROTOTYPE_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTOTYPE_ROOT))

# Use isolated test SQLite database
TEST_DB_PATH = PROTOTYPE_ROOT / "database" / "test_opssentinel.db"
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB_PATH.as_posix()}"
os.environ.pop("GEMINI_API_KEY", None)

from agents.compactor import compact_logs
from agents.llm_client import synthesize_rca_with_gemini_or_fallback
from agents.sandbox import SandboxSecurityError, run_diagnostic_sandbox
from backend.app.main import app
from database.models import Base, engine, init_db


@pytest.fixture(autouse=True)
def reset_database():
    Base.metadata.drop_all(bind=engine)
    init_db()
    yield
    Base.metadata.drop_all(bind=engine)


client = TestClient(app)


def test_health_and_manifest():
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.json()["status"] == "ok"

    manifest = client.get("/api/trueforge/manifest").json()
    assert len(manifest["capabilities_used"]) == 6
    assert any(t["requires_approval"] for t in manifest["mcp_tools"])
    assert len(manifest["skills"]) == 3


def test_context_compactor_reduces_noisy_logs():
    logs = [
        "2026-12-12T10:00:01Z req=a1b2c3d4 INFO http.access - GET /healthz 200 2ms"
        for _ in range(90)
    ] + [
        "2026-12-12T10:01:01Z req=deadbeef ERROR HikariPool-1 - Connection is not available"
        for _ in range(30)
    ]
    compacted = compact_logs(logs)
    assert compacted["raw_line_count"] == 120
    assert compacted["info_lines_dropped"] == 90
    assert compacted["token_reduction_pct"] >= 80.0
    assert len(compacted["top_error_signatures"]) == 1
    assert compacted["top_error_signatures"][0]["count"] == 30


def test_sandbox_blocks_unsafe_code_and_validates_healthy_metrics():
    with pytest.raises(SandboxSecurityError):
        run_diagnostic_sandbox("import os\nos.system('echo hacked')", {})

    with pytest.raises(SandboxSecurityError):
        run_diagnostic_sandbox("eval('1+1')", {})

    res = run_diagnostic_sandbox(
        "import json\nprint(json.dumps({'passed': metrics['latency_ms'] < 450}))\n",
        {"latency_ms": 180.0},
    )
    assert res["exit_code"] == 0
    assert res["passed"] is True


def test_full_db_connection_incident_lifecycle_approve_and_verify():
    create_res = client.post("/api/incidents", json={"scenario_key": "db_connection_failure"})
    assert create_res.status_code == 201
    inc = create_res.json()
    code = inc["incident_code"]

    assert inc["status"] == "AWAITING_APPROVAL"
    assert len(inc["agent_steps"]) == 6
    assert inc["rca_report"]["confidence"] >= 0.80
    assert len(inc["approvals"]) == 1
    assert inc["approvals"][0]["status"] == "PENDING"
    assert inc["simulated_state"]["healthy"] is False

    approve_res = client.post(
        f"/api/incidents/{code}/decision",
        json={"decision": "APPROVE", "operator_name": "shashank-sre", "operator_note": "Approved safe drain"},
    )
    assert approve_res.status_code == 200
    resolved = approve_res.json()

    assert resolved["status"] == "RESOLVED"
    assert resolved["simulated_state"]["healthy"] is True
    assert resolved["verifications"][0]["passed"] is True
    assert resolved["approvals"][0]["status"] == "APPROVED"
    assert resolved["report"] is not None
    assert "Probable Root Cause" in resolved["report"]["report_markdown"]

    mem_res = client.get("/api/memory").json()
    assert len(mem_res) == 1
    assert mem_res[0]["incident_code"] == code
    assert mem_res[0]["verification_passed"] is True


@pytest.mark.parametrize(
    "scenario_key",
    ["db_connection_failure", "memory_exhaustion", "api_timeout_deployment", "high_cpu_usage"],
)
def test_all_four_scenarios_resolve_after_approval(scenario_key: str):
    inc = client.post("/api/incidents", json={"scenario_key": scenario_key}).json()
    assert inc["status"] == "AWAITING_APPROVAL"
    resolved = client.post(
        f"/api/incidents/{inc['incident_code']}/decision",
        json={"decision": "APPROVE", "operator_name": "sre-verifier"},
    ).json()
    assert resolved["status"] == "RESOLVED"
    assert resolved["verifications"][0]["passed"] is True


def test_human_rejection_and_modification_workflows():
    inc1 = client.post("/api/incidents", json={"scenario_key": "memory_exhaustion"}).json()
    rej = client.post(
        f"/api/incidents/{inc1['incident_code']}/decision",
        json={"decision": "REJECT", "operator_name": "lead-sre", "operator_note": "Wait for heap dump"},
    ).json()
    assert rej["status"] == "ESCALATED"
    assert rej["approvals"][0]["status"] == "REJECTED"
    assert rej["simulated_state"]["healthy"] is False
    assert len(rej["verifications"]) == 0

    inc2 = client.post("/api/incidents", json={"scenario_key": "db_connection_failure"}).json()
    mod = client.post(
        f"/api/incidents/{inc2['incident_code']}/decision",
        json={"decision": "REQUEST_MODIFICATION", "operator_name": "lead-sre", "operator_note": "Please restart full pool"},
    ).json()
    assert mod["status"] == "AWAITING_APPROVAL"
    assert mod["approvals"][0]["status"] == "PENDING"
    assert mod["approvals"][0]["action_name"] == "restart_db_pool"


def test_failure_drill_a_log_agent_timeout():
    inc = client.post(
        "/api/incidents",
        json={"scenario_key": "high_cpu_usage", "failure_drill_mode": "log_agent_timeout"},
    ).json()
    log_step = next(s for s in inc["agent_steps"] if s["agent_name"] == "LogAnalysisAgent")
    assert log_step["status"] == "DEGRADED"
    assert log_step["retry_count"] >= 1
    assert inc["rca_report"]["confidence"] <= 0.75
    assert inc["status"] == "AWAITING_APPROVAL"


def test_failure_drill_b_conflicting_findings_blocks_automation():
    inc = client.post(
        "/api/incidents",
        json={"scenario_key": "db_connection_failure", "failure_drill_mode": "conflicting_findings"},
    ).json()
    assert inc["status"] == "ESCALATED"
    assert inc["rca_report"]["confidence"] < 0.60
    assert len(inc["rca_report"]["conflicting_signals"]) >= 1
    assert len(inc["approvals"]) == 0
    assert inc["report"] is not None


def test_failure_drill_c_verification_failure_escalates_and_teaches_memory():
    inc = client.post(
        "/api/incidents",
        json={"scenario_key": "db_connection_failure", "failure_drill_mode": "verification_failure"},
    ).json()
    assert inc["status"] == "AWAITING_APPROVAL"
    first_action = inc["approvals"][0]["action_name"]

    after = client.post(
        f"/api/incidents/{inc['incident_code']}/decision",
        json={"decision": "APPROVE", "operator_name": "sre-oncall"},
    ).json()
    assert after["status"] == "ESCALATED"
    assert after["verifications"][0]["passed"] is False
    assert after["simulated_state"]["healthy"] is False

    inc2 = client.post("/api/incidents", json={"scenario_key": "db_connection_failure"}).json()
    assert inc2["approvals"][0]["action_name"] != first_action
    assert len(inc2["rca_report"]["memory_matches"]) >= 1


def test_filtering_reports_and_invalid_model_fallback(monkeypatch):
    client.post("/api/incidents", json={"scenario_key": "db_connection_failure"})
    inc_b = client.post("/api/incidents", json={"scenario_key": "api_timeout_deployment"}).json()
    client.post(
        f"/api/incidents/{inc_b['incident_code']}/decision",
        json={"decision": "APPROVE", "operator_name": "ops"},
    )

    crit_list = client.get("/api/incidents?severity=CRITICAL").json()
    assert len(crit_list) == 1
    assert crit_list[0]["service_name"] == "orders-api"

    reports = client.get("/api/reports").json()
    assert len(reports) == 1
    assert reports[0]["incident_code"] == inc_b["incident_code"]

    # Simulate configured key with broken google.genai module -> safe deterministic fallback
    import agents.llm_client as lc

    monkeypatch.setattr(lc, "GEMINI_API_KEY", "fake-test-key")
    fallback = {"root_cause": "Fallback cause", "confidence": 0.85, "confidence_explanation": "ok", "evidence": [], "conflicting_signals": []}
    out, model_used = synthesize_rca_with_gemini_or_fallback(
        incident_title="Test",
        service_name="orders-api",
        compacted_logs={},
        metrics_summary={},
        memory_matches=[],
        fallback_payload=fallback,
    )
    assert out["root_cause"] == "Fallback cause"
    assert "deterministic-fallback" in model_used
