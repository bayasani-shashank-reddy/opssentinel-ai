"""Synthetic telemetry generators and simulated infrastructure state transitions."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import random
from typing import Any


SCENARIO_CATALOG: dict[str, dict[str, Any]] = {
    "db_connection_failure": {
        "title": "PostgreSQL Connection Pool Exhaustion on orders-api",
        "service_name": "orders-api",
        "severity": "CRITICAL",
        "alert": {
            "source": "prometheus-alertmanager",
            "alert_name": "PostgresPoolExhausted",
            "cluster": "prod-ap-south-1",
            "symptom": "Active DB connections reached 100/100; checkout requests timing out",
        },
        "baseline_metrics": {
            "cpu_pct": 32.0,
            "memory_pct": 54.0,
            "latency_ms": 145.0,
            "db_connections_pct": 42.0,
            "error_rate_pct": 0.2,
            "availability_pct": 99.9,
        },
        "incident_metrics": {
            "cpu_pct": 58.0,
            "memory_pct": 66.0,
            "latency_ms": 4850.0,
            "db_connections_pct": 100.0,
            "error_rate_pct": 34.6,
            "availability_pct": 64.2,
        },
        "recovered_metrics": {
            "cpu_pct": 35.0,
            "memory_pct": 56.0,
            "latency_ms": 168.0,
            "db_connections_pct": 46.0,
            "error_rate_pct": 0.4,
            "availability_pct": 99.8,
        },
        "error_lines": [
            "ERROR HikariPool-1 - Connection is not available, request timed out after 30000ms",
            "FATAL org.postgresql.util.PSQLException: FATAL: remaining connection slots are reserved for superuser",
            "ERROR orders.checkout - Failed to acquire JDBC connection from pool (active=100, idle=0, waiting=47)",
        ],
        "warn_lines": [
            "WARN pg-bouncer - Idle-in-transaction session open for >180s on shard-02",
            "WARN orders.retry - Retrying transaction after SQLTransientConnectionException",
        ],
    },
    "memory_exhaustion": {
        "title": "Worker Heap Memory Exhaustion (OOM Pressure) on billing-worker",
        "service_name": "billing-worker",
        "severity": "CRITICAL",
        "alert": {
            "source": "kube-state-metrics",
            "alert_name": "ContainerMemoryNearOOM",
            "cluster": "prod-ap-south-1",
            "symptom": "billing-worker pods hitting 96.4% memory limit with repeated GC pauses",
        },
        "baseline_metrics": {
            "cpu_pct": 28.0,
            "memory_pct": 48.0,
            "latency_ms": 190.0,
            "db_connections_pct": 30.0,
            "error_rate_pct": 0.1,
            "availability_pct": 99.9,
        },
        "incident_metrics": {
            "cpu_pct": 81.0,
            "memory_pct": 96.4,
            "latency_ms": 3420.0,
            "db_connections_pct": 44.0,
            "error_rate_pct": 19.8,
            "availability_pct": 78.5,
        },
        "recovered_metrics": {
            "cpu_pct": 31.0,
            "memory_pct": 51.0,
            "latency_ms": 205.0,
            "db_connections_pct": 32.0,
            "error_rate_pct": 0.3,
            "availability_pct": 99.7,
        },
        "error_lines": [
            "ERROR billing.invoice - MemoryError: unable to allocate 256MB buffer for batch PDF export",
            "FATAL jvm.gc - GC overhead limit exceeded; heap usage 3940MB/4096MB",
            "ERROR kubelet - Pod billing-worker-7c9f terminated with OOMKilled (exit code 137)",
        ],
        "warn_lines": [
            "WARN billing.cache - Unbounded in-memory invoice cache grew to 142000 entries",
            "WARN worker.heartbeat - Event loop stalled for 4200ms during full GC",
        ],
    },
    "api_timeout_deployment": {
        "title": "Cascading 504 API Timeouts After Canary v2.14.0 on checkout-gateway",
        "service_name": "checkout-gateway",
        "severity": "HIGH",
        "alert": {
            "source": "envoy-gateway",
            "alert_name": "Upstream504SpikePostCanary",
            "cluster": "prod-ap-south-1",
            "symptom": "Canary revision v2.14.0 returning 504 Gateway Timeout on 38% of requests",
        },
        "baseline_metrics": {
            "cpu_pct": 34.0,
            "memory_pct": 52.0,
            "latency_ms": 160.0,
            "db_connections_pct": 38.0,
            "error_rate_pct": 0.3,
            "availability_pct": 99.9,
        },
        "incident_metrics": {
            "cpu_pct": 64.0,
            "memory_pct": 61.0,
            "latency_ms": 6200.0,
            "db_connections_pct": 51.0,
            "error_rate_pct": 38.2,
            "availability_pct": 61.8,
        },
        "recovered_metrics": {
            "cpu_pct": 36.0,
            "memory_pct": 53.0,
            "latency_ms": 175.0,
            "db_connections_pct": 40.0,
            "error_rate_pct": 0.4,
            "availability_pct": 99.8,
        },
        "error_lines": [
            "ERROR envoy-proxy - 504 upstream request timeout on POST /api/v2/checkout (canary=v2.14.0)",
            "ERROR payment-client - DeadlineExceeded calling tax-service:50051 after 5000ms",
            "ERROR deploy-controller - Canary v2.14.0 SLO burn rate exceeded 14x threshold",
        ],
        "warn_lines": [
            "WARN envoy-proxy - Circuit breaker half-open on upstream tax-service-canary",
            "WARN rollout-watcher - Error budget burn alert triggered for release v2.14.0",
        ],
    },
    "high_cpu_usage": {
        "title": "Runaway Retry Loop Causing CPU Saturation on analytics-ingestor",
        "service_name": "analytics-ingestor",
        "severity": "HIGH",
        "alert": {
            "source": "cloudwatch-synthetics",
            "alert_name": "CPUUtilizationAbove95",
            "cluster": "prod-ap-south-1",
            "symptom": "CPU pinned at 98.2% while Kafka consumer lag rises steeply",
        },
        "baseline_metrics": {
            "cpu_pct": 39.0,
            "memory_pct": 55.0,
            "latency_ms": 210.0,
            "db_connections_pct": 35.0,
            "error_rate_pct": 0.2,
            "availability_pct": 99.9,
        },
        "incident_metrics": {
            "cpu_pct": 98.2,
            "memory_pct": 72.0,
            "latency_ms": 2890.0,
            "db_connections_pct": 48.0,
            "error_rate_pct": 14.5,
            "availability_pct": 85.4,
        },
        "recovered_metrics": {
            "cpu_pct": 42.0,
            "memory_pct": 58.0,
            "latency_ms": 225.0,
            "db_connections_pct": 36.0,
            "error_rate_pct": 0.3,
            "availability_pct": 99.6,
        },
        "error_lines": [
            "ERROR kafka.consumer - Tight retry loop on malformed event partition=3 offset=9918273",
            "ERROR parser.json - JSONDecodeError triggering immediate spin-retry without backoff",
        ],
        "warn_lines": [
            "WARN runtime.scheduler - Thread pool saturated (64/64 runnable workers, CPU=98.2%)",
            "WARN kafka.lag - Consumer group lag exceeded 85000 messages",
        ],
    },
}


def generate_scenario_payload(
    scenario_key: str,
    failure_drill_mode: str | None = None,
    custom_title: str | None = None,
    custom_service: str | None = None,
) -> dict[str, Any]:
    """Generate realistic noisy logs, 15-point metrics series, and initial simulated state."""
    if scenario_key not in SCENARIO_CATALOG:
        raise ValueError(f"Unknown scenario_key: {scenario_key}")

    cfg = SCENARIO_CATALOG[scenario_key]
    rng = random.Random(f"{scenario_key}:{failure_drill_mode or 'normal'}")
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    # Generate 140 realistic log lines (100+ noisy INFO lines + concentrated error/warn bursts)
    raw_logs: list[str] = []
    info_templates = [
        "INFO http.access - GET /healthz 200 2ms",
        "INFO telemetry.flush - Exported 42 metrics batch to collector",
        "INFO auth.middleware - Verified JWT token scope=service:internal",
        "INFO worker.poll - Heartbeat ok on shard=01",
    ]
    for i in range(140):
        ts = (now - timedelta(seconds=(140 - i) * 3)).strftime("%Y-%m-%dT%H:%M:%SZ")
        req_id = f"req={rng.randrange(10**8, 10**9):x}"
        if i < 55:
            msg = rng.choice(info_templates)
        elif i % 4 == 0:
            msg = rng.choice(info_templates)
        elif i % 3 == 0:
            msg = rng.choice(cfg["warn_lines"])
        else:
            msg = rng.choice(cfg["error_lines"])
        raw_logs.append(f"{ts} {req_id} {msg}")

    # For Failure Drill B (conflicting findings), inject metrics that contradict DB logs
    incident_metrics = dict(cfg["incident_metrics"])
    if failure_drill_mode == "conflicting_findings":
        incident_metrics = {
            "cpu_pct": 91.5,
            "memory_pct": 52.0,
            "latency_ms": 1950.0,
            "db_connections_pct": 18.0,  # Contradicts DB pool exhaustion logs!
            "error_rate_pct": 11.2,
            "availability_pct": 88.0,
        }

    # Generate 15-point time-series ramping from baseline -> incident state
    base = cfg["baseline_metrics"]
    series: list[dict[str, Any]] = []
    for idx in range(15):
        ratio = 0.0 if idx < 5 else min(1.0, (idx - 4) / 8.0)
        ts = (now - timedelta(minutes=15 - idx)).strftime("%H:%M")
        point: dict[str, Any] = {"timestamp": ts}
        for key in base:
            b_val = float(base[key])
            t_val = float(incident_metrics[key])
            jitter = rng.uniform(-1.2, 1.2) if key != "availability_pct" else rng.uniform(-0.2, 0.2)
            val = b_val + (t_val - b_val) * ratio + (jitter * ratio)
            if key in ("cpu_pct", "memory_pct", "db_connections_pct", "availability_pct"):
                val = max(0.0, min(100.0, val))
            elif key == "error_rate_pct":
                val = max(0.0, min(100.0, val))
            else:
                val = max(10.0, val)
            point[key] = round(val, 2)
        series.append(point)

    # Ensure final point reflects exact incident telemetry
    series[-1].update(incident_metrics)

    simulated_state = {
        "scenario_key": scenario_key,
        "service": custom_service or cfg["service_name"],
        "healthy": False,
        "remediation_applied": None,
        "current_metrics": dict(series[-1]),
        "recovered_metrics": dict(cfg["recovered_metrics"]),
        "failure_drill_mode": failure_drill_mode,
    }

    alert_payload = dict(cfg["alert"])
    alert_payload["service"] = custom_service or cfg["service_name"]
    alert_payload["triggered_at"] = now.isoformat() + "Z"
    if failure_drill_mode:
        alert_payload["failure_drill_mode"] = failure_drill_mode

    return {
        "title": custom_title or cfg["title"],
        "service_name": custom_service or cfg["service_name"],
        "severity": cfg["severity"],
        "alert_payload": alert_payload,
        "raw_logs": raw_logs,
        "metrics_series": series,
        "simulated_state": simulated_state,
    }


def apply_simulated_remediation(simulated_state: dict[str, Any], action_name: str) -> dict[str, Any]:
    """Mutate simulated infrastructure state after human approval.

    In `verification_failure` drill mode, the simulated target remains unhealthy
    to prove the Verification Agent does not fake recovery.
    """
    updated = dict(simulated_state)
    updated["remediation_applied"] = action_name

    if updated.get("failure_drill_mode") == "verification_failure":
        # Simulated lock prevents recovery even though command ran
        degraded = dict(updated["current_metrics"])
        degraded["latency_ms"] = max(2900.0, float(degraded.get("latency_ms", 3000.0)) * 0.88)
        degraded["availability_pct"] = min(81.0, float(degraded.get("availability_pct", 70.0)) + 4.0)
        updated["current_metrics"] = degraded
        updated["healthy"] = False
        return updated

    updated["current_metrics"] = dict(updated["recovered_metrics"])
    updated["healthy"] = True
    return updated
