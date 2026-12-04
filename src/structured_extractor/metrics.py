from dataclasses import dataclass, field
from threading import Lock


@dataclass
class MetricsRegistry:
    extract_requests_total: int = 0
    extract_success_total: int = 0
    extract_failure_total: int = 0
    jobs_created_total: int = 0
    jobs_completed_total: int = 0
    jobs_failed_total: int = 0
    _lock: Lock = field(default_factory=Lock, repr=False)

    def inc(self, name: str, value: int = 1) -> None:
        with self._lock:
            current = getattr(self, name, 0)
            setattr(self, name, current + value)

    def prometheus_text(self) -> str:
        lines = []
        for key in (
            "extract_requests_total",
            "extract_success_total",
            "extract_failure_total",
            "jobs_created_total",
            "jobs_completed_total",
            "jobs_failed_total",
        ):
            val = getattr(self, key)
            lines.append(f"# TYPE {key} counter")
            lines.append(f"{key} {val}")
        return "\n".join(lines) + "\n"


metrics = MetricsRegistry()
