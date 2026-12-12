"""FastAPI application entrypoint for OpsSentinel AI."""

from __future__ import annotations

from contextlib import asynccontextmanager
import sys
from pathlib import Path

# Ensure 06_Prototype root is importable regardless of working directory
PROTOTYPE_ROOT = Path(__file__).resolve().parents[2]
if str(PROTOTYPE_ROOT) not in sys.path:
    sys.path.insert(0, str(PROTOTYPE_ROOT))

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from agents.orchestrator import OrchestratorAgent
from agents.trueforge_manifest import build_trueforge_manifest
from backend.app.scenarios import SCENARIO_CATALOG
from backend.app.schemas import ApprovalDecisionRequest, CreateIncidentRequest
from backend.app.serializers import (
    serialize_approval,
    serialize_incident_detail,
    serialize_incident_summary,
    serialize_memory,
    serialize_report,
)
from database.models import (
    AgentStep,
    ApprovalRequest,
    Incident,
    IncidentMemory,
    IncidentReport,
    get_db,
    init_db,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="OpsSentinel AI API",
    version="1.0.0",
    description="Multi-Agent Intelligent Incident Investigation and Response System (Code Relay 5.0)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

orchestrator = OrchestratorAgent()


@app.get("/api/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "service": "opssentinel-ai"}


@app.get("/api/overview")
def get_overview(db: Session = Depends(get_db)) -> dict:
    incidents = db.query(Incident).order_by(Incident.created_at.desc()).all()
    total = len(incidents)
    active = sum(1 for i in incidents if i.status in ("DETECTED", "INVESTIGATING", "AWAITING_APPROVAL"))
    critical = sum(1 for i in incidents if i.severity == "CRITICAL" and i.status != "RESOLVED")
    resolved = sum(1 for i in incidents if i.status == "RESOLVED")
    escalated = sum(1 for i in incidents if i.status == "ESCALATED")
    pending_approvals = db.query(ApprovalRequest).filter(ApprovalRequest.status == "PENDING").count()

    recent_steps = db.query(AgentStep).order_by(AgentStep.created_at.desc()).limit(10).all()
    step_code_map = {i.id: i.incident_code for i in incidents}

    services_health: dict[str, dict] = {}
    for key, cfg in SCENARIO_CATALOG.items():
        svc = cfg["service_name"]
        matching = [i for i in incidents if i.service_name == svc]
        if not matching:
            services_health[svc] = {
                "service": svc,
                "status": "HEALTHY",
                "availability_pct": cfg["baseline_metrics"]["availability_pct"],
                "latency_ms": cfg["baseline_metrics"]["latency_ms"],
                "cpu_pct": cfg["baseline_metrics"]["cpu_pct"],
            }
        else:
            latest = serialize_incident_summary(matching[0])
            cm = latest["current_metrics"]
            services_health[svc] = {
                "service": svc,
                "status": "HEALTHY" if latest["healthy"] else "DEGRADED",
                "availability_pct": cm.get("availability_pct", 99.9),
                "latency_ms": cm.get("latency_ms", 150),
                "cpu_pct": cm.get("cpu_pct", 30),
                "latest_incident": latest["incident_code"],
            }

    return {
        "kpis": {
            "total_incidents": total,
            "active_incidents": active,
            "critical_open": critical,
            "resolved_incidents": resolved,
            "escalated_incidents": escalated,
            "pending_approvals": pending_approvals,
            "memory_entries": db.query(IncidentMemory).count(),
        },
        "infrastructure_health": list(services_health.values()),
        "recent_agent_activity": [
            {
                "id": s.id,
                "incident_code": step_code_map.get(s.incident_id, f"INC-{s.incident_id}"),
                "agent_name": s.agent_name,
                "status": s.status,
                "summary": s.summary,
                "duration_ms": s.duration_ms,
                "created_at": s.created_at.isoformat() + "Z",
            }
            for s in recent_steps
        ],
        "scenarios": [
            {
                "key": key,
                "title": cfg["title"],
                "service_name": cfg["service_name"],
                "severity": cfg["severity"],
            }
            for key, cfg in SCENARIO_CATALOG.items()
        ],
        "failure_drills": [
            {
                "key": "log_agent_timeout",
                "title": "Drill A: Log Analysis Agent Timeout",
                "description": "Simulates logs_mcp timeout, bounded 1-retry recovery, and metrics-only degraded RCA.",
            },
            {
                "key": "conflicting_findings",
                "title": "Drill B: Conflicting Agent Findings",
                "description": "Injects contradicting DB logs vs normal DB metrics; drops confidence <0.60 and blocks auto-fix.",
            },
            {
                "key": "verification_failure",
                "title": "Drill C: Remediation Verification Failure",
                "description": "Post-fix target stays degraded; sandboxed Verification Agent catches failure and escalates.",
            },
        ],
    }


@app.get("/api/incidents")
def list_incidents(
    severity: str | None = Query(default=None),
    status: str | None = Query(default=None),
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = db.query(Incident)
    if severity and severity != "ALL":
        query = query.filter(Incident.severity == severity.upper())
    if status and status != "ALL":
        query = query.filter(Incident.status == status.upper())
    incidents = query.order_by(Incident.created_at.desc()).all()
    results = [serialize_incident_summary(i) for i in incidents]
    if q:
        q_low = q.lower()
        results = [
            r
            for r in results
            if q_low in r["incident_code"].lower()
            or q_low in r["title"].lower()
            or q_low in r["service_name"].lower()
        ]
    return results


@app.post("/api/incidents", status_code=201)
def create_incident(req: CreateIncidentRequest, db: Session = Depends(get_db)) -> dict:
    try:
        incident = orchestrator.create_and_investigate_incident(
            db,
            scenario_key=req.scenario_key,
            failure_drill_mode=req.failure_drill_mode,
            custom_title=req.custom_title,
            custom_service=req.custom_service,
        )
        return serialize_incident_detail(incident)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/incidents/{incident_code}")
def get_incident(incident_code: str, db: Session = Depends(get_db)) -> dict:
    inc = db.query(Incident).filter(Incident.incident_code == incident_code).first()
    if not inc:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_code}' not found")
    return serialize_incident_detail(inc)


@app.get("/api/approvals")
def list_approvals(
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict]:
    query = db.query(ApprovalRequest)
    if status and status != "ALL":
        query = query.filter(ApprovalRequest.status == status.upper())
    rows = query.order_by(ApprovalRequest.created_at.desc()).all()
    return [serialize_approval(r) for r in rows]


@app.post("/api/incidents/{incident_code}/decision")
def decide_approval(
    incident_code: str,
    req: ApprovalDecisionRequest,
    db: Session = Depends(get_db),
) -> dict:
    inc = db.query(Incident).filter(Incident.incident_code == incident_code).first()
    if not inc:
        raise HTTPException(status_code=404, detail=f"Incident '{incident_code}' not found")
    try:
        updated = orchestrator.process_human_decision(
            db,
            incident=inc,
            decision=req.decision,
            operator_name=req.operator_name,
            operator_note=req.operator_note,
        )
        return serialize_incident_detail(updated)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/memory")
def list_memory(
    q: str | None = Query(default=None),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = db.query(IncidentMemory).order_by(IncidentMemory.created_at.desc()).all()
    serialized = [serialize_memory(r) for r in rows]
    if q:
        q_low = q.lower()
        serialized = [
            m
            for m in serialized
            if q_low in m["service_name"].lower()
            or q_low in m["incident_type"].lower()
            or q_low in m["root_cause"].lower()
            or q_low in m["recommended_action"].lower()
        ]
    return serialized


@app.get("/api/reports")
def list_reports(db: Session = Depends(get_db)) -> list[dict]:
    rows = db.query(IncidentReport).order_by(IncidentReport.created_at.desc()).all()
    return [serialize_report(r) for r in rows]


@app.get("/api/trueforge/manifest")
def get_trueforge_manifest() -> dict:
    return build_trueforge_manifest()
