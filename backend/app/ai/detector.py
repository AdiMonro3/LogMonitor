"""LLM-powered anomaly detection over a batch of a service's logs.

Cost model is O(services), not O(logs): the worker batches recent logs per
service and makes one Claude call per service (see the build plan's scaling
answer). Structured outputs guarantee a parseable, schema-valid verdict.
"""

from collections import Counter
from typing import Optional

from pydantic import BaseModel, Field

from app.ai.client import get_anthropic
from app.core.config import settings
from app.model.anomaly import AnomalySeverity
from app.model.log import Log, LogLevel

_SYSTEM = (
    "You are an SRE anomaly detector for a log monitoring platform. Given a "
    "statistical summary of one service's recent logs, decide whether they "
    "indicate a genuine anomaly worth paging an engineer about — an error-rate "
    "spike, a cascading failure, or an unusual/never-seen pattern — as opposed "
    "to normal steady-state noise. Be conservative: only flag real problems, to "
    "keep false positives low. Set severity by impact (HIGH = user-facing "
    "outage/cascade, MEDIUM = elevated errors, LOW = minor)."
)


class AnomalyVerdict(BaseModel):
    """Structured result Claude returns for one service's log batch."""

    is_anomaly: bool = Field(description="True only if this is a real anomaly worth alerting on")
    severity: AnomalySeverity = Field(description="Bucketed severity if anomalous")
    confidence: float = Field(ge=0.0, le=1.0, description="Confidence in the verdict, 0-1")
    pattern: str = Field(description="One-line description of the pattern detected")
    root_cause_hint: str = Field(description="Best guess at the likely root cause")


def summarize_service_logs(service: str, logs: list[Log]) -> str:
    """Build a compact statistical summary (not raw dumps) for the model."""
    level_counts = Counter(log.level.value for log in logs)
    total = len(logs)
    errors = level_counts.get(LogLevel.ERROR.value, 0) + level_counts.get(LogLevel.CRITICAL.value, 0)
    timestamps = sorted(log.timestamp for log in logs)
    window = f"{timestamps[0].isoformat()} .. {timestamps[-1].isoformat()}" if timestamps else "n/a"
    # A few representative error/critical messages give the model signal without
    # blowing up the prompt.
    samples = [
        log.message[:200]
        for log in logs
        if log.level in (LogLevel.ERROR, LogLevel.CRITICAL)
    ][:10]
    lines = [
        f"service: {service}",
        f"window: {window}",
        f"total_logs: {total}",
        f"error+critical: {errors} ({(errors / total * 100):.1f}% of logs)" if total else "error+critical: 0",
        "level_breakdown: " + ", ".join(f"{lvl}={cnt}" for lvl, cnt in sorted(level_counts.items())),
        "sample_error_messages:",
        *(f"  - {msg}" for msg in samples),
    ]
    return "\n".join(lines)


async def analyze_service_logs(service: str, logs: list[Log]) -> Optional[AnomalyVerdict]:
    """Ask Claude whether this service's recent logs are anomalous.

    Returns the verdict, or ``None`` if AI isn't configured (no API key).
    """
    client = get_anthropic()
    if client is None:
        return None

    summary = summarize_service_logs(service, logs)
    response = await client.messages.parse(
        model=settings.ANTHROPIC_MODEL,
        max_tokens=1024,
        system=_SYSTEM,
        messages=[{"role": "user", "content": summary}],
        output_format=AnomalyVerdict,
    )
    return response.parsed_output
