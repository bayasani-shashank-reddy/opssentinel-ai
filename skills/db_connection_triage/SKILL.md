---
name: db-connection-triage
description: Triage and safe remediation procedure for database connection pool exhaustion and lock contention.
triggers:
  - db_connection_failure
  - pool_exhausted
  - postgres_timeout
mutating_tools:
  - restart_db_pool
  - purge_idle_connections
---

# Skill: Database Connection Pool Triage

## Diagnostic Checklist
1. Inspect `logs_mcp` for `ConnectionPoolExhausted`, `remaining connection slots`, or `FATAL` acquisition timeouts.
2. Inspect `metrics_mcp` for `db_connections_pct >= 90%`, `latency_ms` spikes, and `availability_pct` degradation.
3. Cross-check `memory_mcp` to verify whether `purge_idle_connections` or `restart_db_pool` previously failed on this service.

## Safe Remediation Options
- **Primary (`purge_idle_connections`):** Terminate idle-in-transaction sessions older than 60s and rebalance connection pool limits. Low blast radius; requires human approval.
- **Secondary (`restart_db_pool`):** Graceful rolling recycle of application connection pooler (PgBouncer / Hikari). Medium blast radius; requires human approval.

## Sandbox Verification Assertions
- `db_connections_pct < 75.0`
- `latency_ms < 450.0`
- `error_rate_pct < 2.0`
- `availability_pct >= 99.0`
