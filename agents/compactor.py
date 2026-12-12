"""Context engineering utilities: log compaction and metric series summarization."""

from __future__ import annotations

from collections import Counter
import re
from typing import Any

_REQ_ID_RE = re.compile(r"req=[a-f0-9-]+", re.IGNORECASE)
_TIMESTAMP_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z?\s*")
_NUM_RE = re.compile(r"\b\d{4,}\b")


def _normalize_line(line: str) -> str:
    """Strip variable timestamps, request IDs, and long numeric IDs for deduplication."""
    cleaned = _TIMESTAMP_RE.sub("", line).strip()
    cleaned = _REQ_ID_RE.sub("req=<id>", cleaned)
    cleaned = _NUM_RE.sub("<num>", cleaned)
    return cleaned


def compact_logs(raw_logs: list[str], max_signatures: int = 12) -> dict[str, Any]:
    """Compress verbose production logs into deduplicated anomaly signatures and context stats."""
    total_lines = len(raw_logs)
    raw_chars = sum(len(line) for line in raw_logs)

    error_lines: list[str] = []
    warn_lines: list[str] = []
    info_count = 0

    for line in raw_logs:
        upper = line.upper()
        if "ERROR" in upper or "FATAL" in upper or "EXCEPTION" in upper or "504" in upper:
            error_lines.append(line)
        elif "WARN" in upper or "RETRY" in upper or "TIMEOUT" in upper or "SLOW" in upper:
            warn_lines.append(line)
        else:
            info_count += 1

    error_sig_counts = Counter(_normalize_line(l) for l in error_lines)
    warn_sig_counts = Counter(_normalize_line(l) for l in warn_lines)

    top_errors = [
        {"signature": sig, "count": cnt, "severity": "ERROR"}
        for sig, cnt in error_sig_counts.most_common(max_signatures)
    ]
    top_warnings = [
        {"signature": sig, "count": cnt, "severity": "WARN"}
        for sig, cnt in warn_sig_counts.most_common(max(4, max_signatures // 2))
    ]

    sample_tail = (error_lines[-3:] if error_lines else raw_logs[-3:])
    compacted_lines = len(top_errors) + len(top_warnings) + len(sample_tail) + 1
    compacted_chars = sum(len(item["signature"]) for item in top_errors + top_warnings) + sum(
        len(s) for s in sample_tail
    )
    reduction_pct = round(max(0.0, (1.0 - (compacted_chars / max(raw_chars, 1))) * 100.0), 1)

    return {
        "raw_line_count": total_lines,
        "compacted_line_count": compacted_lines,
        "raw_chars": raw_chars,
        "compacted_chars": compacted_chars,
        "token_reduction_pct": reduction_pct,
        "info_lines_dropped": info_count,
        "error_count": len(error_lines),
        "warn_count": len(warn_lines),
        "top_error_signatures": top_errors,
        "top_warning_signatures": top_warnings,
        "sample_critical_tail": sample_tail,
    }


def summarize_metrics_series(series: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize time-series metric points into baseline vs peak anomaly indicators."""
    if not series:
        return {"points": 0, "anomalies": [], "latest": {}}

    latest = series[-1]
    baseline = series[0]
    metric_keys = [k for k in ("cpu_pct", "memory_pct", "latency_ms", "db_connections_pct", "error_rate_pct", "availability_pct") if k in latest]

    stats: dict[str, dict[str, float]] = {}
    anomalies: list[str] = []

    for key in metric_keys:
        vals = [float(p[key]) for p in series if key in p]
        avg_val = round(sum(vals) / len(vals), 2)
        peak_val = round(max(vals), 2)
        min_val = round(min(vals), 2)
        curr_val = round(float(latest[key]), 2)
        base_val = round(float(baseline[key]), 2)
        stats[key] = {
            "baseline": base_val,
            "current": curr_val,
            "avg": avg_val,
            "min": min_val,
            "peak": peak_val,
        }

    if stats.get("db_connections_pct", {}).get("current", 0) >= 88:
        anomalies.append(f"DB connection pool saturated at {stats['db_connections_pct']['current']}%")
    if stats.get("memory_pct", {}).get("current", 0) >= 88:
        anomalies.append(f"Memory utilization critical at {stats['memory_pct']['current']}%")
    if stats.get("cpu_pct", {}).get("current", 0) >= 88:
        anomalies.append(f"CPU saturation at {stats['cpu_pct']['current']}%")
    if stats.get("latency_ms", {}).get("current", 0) >= 1500:
        anomalies.append(f"Request p99 latency elevated to {stats['latency_ms']['current']} ms")
    if stats.get("error_rate_pct", {}).get("current", 0) >= 5:
        anomalies.append(f"Error rate spiked to {stats['error_rate_pct']['current']}%")
    if stats.get("availability_pct", {}).get("current", 100) < 98:
        anomalies.append(f"Service availability degraded to {stats['availability_pct']['current']}%")

    return {
        "points": len(series),
        "latest": latest,
        "stats": stats,
        "anomalies": anomalies,
    }
