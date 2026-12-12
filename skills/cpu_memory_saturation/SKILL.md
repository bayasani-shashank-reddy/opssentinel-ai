---
name: cpu-memory-saturation
description: Triage and remediation runbook for memory leaks, OOM pressure, and runaway CPU saturation loops.
triggers:
  - memory_exhaustion
  - high_cpu_usage
  - oom_kill
mutating_tools:
  - scale_service_replicas
  - recycle_worker_pods
---

# Skill: CPU & Memory Saturation Triage

## Diagnostic Checklist
1. Check `logs_mcp` for `OutOfMemoryError`, `MemoryError`, `GC overhead`, or tight retry loop warnings.
2. Check `metrics_mcp` for sustained `memory_pct >= 88%` or `cpu_pct >= 90%` alongside rising queue lag.
3. Confirm whether a recent deployment or poison message triggered the loop.

## Safe Remediation Options
- **Memory Exhaustion (`recycle_worker_pods`):** Rolling graceful drain and restart of saturated worker pods with heap cap enforcement.
- **CPU Saturation (`scale_service_replicas`):** Horizontally scale stateless worker replicas and quarantine poison queue messages.

## Sandbox Verification Assertions
- `cpu_pct < 75.0`
- `memory_pct < 80.0`
- `availability_pct >= 99.0`
