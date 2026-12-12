---
name: api-timeout-rollback
description: Triage and rollback runbook for cascading 504 API gateway timeouts and failed canary deployments.
triggers:
  - api_timeout_deployment
  - canary_regression
  - gateway_504
mutating_tools:
  - rollback_deployment
  - flush_edge_cache
---

# Skill: API Gateway Timeout & Canary Rollback

## Diagnostic Checklist
1. Correlate `logs_mcp` 504 upstream timeout bursts with deployment version tags.
2. Confirm `metrics_mcp` shows elevated `latency_ms > 2000` and `error_rate_pct > 10%` starting after canary rollout.
3. Verify target stable revision exists before proposing rollback.

## Safe Remediation Options
- **Primary (`rollback_deployment`):** Shift 100% traffic back to previous verified stable revision (`v2.13.4`) and halt canary rollout. Medium blast radius; requires human approval.
- **Fallback (`flush_edge_cache`):** Purge stale upstream route cache after traffic shift.

## Sandbox Verification Assertions
- `latency_ms < 400.0`
- `error_rate_pct < 1.5`
- `availability_pct >= 99.5`
