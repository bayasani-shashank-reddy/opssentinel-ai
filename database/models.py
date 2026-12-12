"""SQLAlchemy database engine and PostgreSQL-compatible ORM models."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Generator

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy.orm import declarative_base, relationship, sessionmaker, Session

from backend.app.config import DATABASE_DIR, DATABASE_URL


def utc_now() -> datetime:
    """Return timezone-naive UTC datetime compatible with SQLite & Postgres."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


DATABASE_DIR.mkdir(parents=True, exist_ok=True)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args, future=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
Base = declarative_base()


class Incident(Base):
    """Primary incident record and simulated infrastructure state."""

    __tablename__ = "incidents"

    id = Column(Integer, primary_key=True, index=True)
    incident_code = Column(String(40), unique=True, nullable=False, index=True)
    title = Column(String(200), nullable=False)
    scenario_key = Column(String(80), nullable=False, index=True)
    service_name = Column(String(120), nullable=False, index=True)
    severity = Column(String(20), nullable=False, index=True)
    status = Column(String(40), nullable=False, default="DETECTED", index=True)
    failure_drill_mode = Column(String(60), nullable=True)
    alert_payload_json = Column(Text, nullable=False)
    raw_logs_json = Column(Text, nullable=False)
    compacted_logs_json = Column(Text, nullable=True)
    metrics_series_json = Column(Text, nullable=False)
    simulated_state_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)
    updated_at = Column(DateTime, default=utc_now, onupdate=utc_now, nullable=False)
    resolved_at = Column(DateTime, nullable=True)

    agent_steps = relationship("AgentStep", back_populates="incident", cascade="all, delete-orphan")
    rca_report = relationship("RCAReport", back_populates="incident", uselist=False, cascade="all, delete-orphan")
    approvals = relationship("ApprovalRequest", back_populates="incident", cascade="all, delete-orphan")
    verifications = relationship("VerificationResult", back_populates="incident", cascade="all, delete-orphan")
    report = relationship("IncidentReport", back_populates="incident", uselist=False, cascade="all, delete-orphan")


class AgentStep(Base):
    """Execution trace of an individual specialist agent step."""

    __tablename__ = "agent_steps"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_name = Column(String(80), nullable=False)
    step_order = Column(Integer, nullable=False)
    status = Column(String(40), nullable=False)
    summary = Column(Text, nullable=False)
    input_snapshot_json = Column(Text, nullable=True)
    output_payload_json = Column(Text, nullable=True)
    tool_calls_json = Column(Text, nullable=True)
    retry_count = Column(Integer, default=0, nullable=False)
    duration_ms = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    incident = relationship("Incident", back_populates="agent_steps")


class RCAReport(Base):
    """Root Cause Analysis output with confidence and conflicting-signal audit."""

    __tablename__ = "rca_reports"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id", ondelete="CASCADE"), unique=True, nullable=False)
    root_cause = Column(Text, nullable=False)
    confidence = Column(Float, nullable=False)
    confidence_explanation = Column(Text, nullable=False)
    evidence_json = Column(Text, nullable=False)
    conflicting_signals_json = Column(Text, nullable=False)
    memory_matches_json = Column(Text, nullable=False)
    model_used = Column(String(80), nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    incident = relationship("Incident", back_populates="rca_report")


class ApprovalRequest(Base):
    """Mandatory Human-in-the-Loop approval gate before mutating remediations."""

    __tablename__ = "approval_requests"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    action_name = Column(String(120), nullable=False)
    action_command = Column(Text, nullable=False)
    target_service = Column(String(120), nullable=False)
    risk_level = Column(String(30), nullable=False)
    blast_radius = Column(Text, nullable=False)
    expected_outcome = Column(Text, nullable=False)
    rollback_plan = Column(Text, nullable=False)
    status = Column(String(40), nullable=False, default="PENDING", index=True)
    operator_name = Column(String(80), nullable=True)
    operator_note = Column(Text, nullable=True)
    decided_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    incident = relationship("Incident", back_populates="approvals")


class VerificationResult(Base):
    """Sandboxed verification proof recorded after an approved remediation."""

    __tablename__ = "verification_results"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    remediation_executed = Column(String(120), nullable=False)
    sandbox_script = Column(Text, nullable=False)
    sandbox_exit_code = Column(Integer, nullable=False)
    sandbox_output_json = Column(Text, nullable=False)
    passed = Column(Boolean, nullable=False)
    pre_metrics_json = Column(Text, nullable=False)
    post_metrics_json = Column(Text, nullable=False)
    summary = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    incident = relationship("Incident", back_populates="verifications")


class IncidentMemory(Base):
    """Persistent cross-run incident memory for context retrieval and safety."""

    __tablename__ = "incident_memory"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id", ondelete="CASCADE"), nullable=False, index=True)
    incident_code = Column(String(40), nullable=False, index=True)
    service_name = Column(String(120), nullable=False, index=True)
    incident_type = Column(String(80), nullable=False, index=True)
    severity = Column(String(20), nullable=False)
    error_signature = Column(String(240), nullable=False)
    root_cause = Column(Text, nullable=False)
    recommended_action = Column(String(120), nullable=False)
    human_decision = Column(String(40), nullable=False)
    verification_passed = Column(Boolean, nullable=True)
    lesson_summary = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)


class IncidentReport(Base):
    """Executive report designed to be actionable by an operator in under 2 minutes."""

    __tablename__ = "incident_reports"

    id = Column(Integer, primary_key=True, index=True)
    incident_id = Column(Integer, ForeignKey("incidents.id", ondelete="CASCADE"), unique=True, nullable=False)
    executive_summary = Column(Text, nullable=False)
    mttr_seconds = Column(Integer, nullable=False)
    action_summary = Column(Text, nullable=False)
    verification_summary = Column(Text, nullable=False)
    report_markdown = Column(Text, nullable=False)
    created_at = Column(DateTime, default=utc_now, nullable=False)

    incident = relationship("Incident", back_populates="report")


def init_db() -> None:
    """Create database tables if they do not yet exist."""
    Base.metadata.create_all(bind=engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
