"""Job queue. Thread pool, in-memory, one process."""
from __future__ import annotations

import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path


@dataclass(slots=True)
class Job:
    id: str
    kind: str
    state: str = "queued"
    steps: list[str] = field(default_factory=list)
    done: int = 0
    total: int = 0
    result: dict = field(default_factory=dict)
    error: str = ""
    created: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def step(self, label: str) -> None:
        self.steps.append(label)
        self.done += 1

    def as_dict(self) -> dict:
        return {"id": self.id, "kind": self.kind, "state": self.state,
                "done": self.done, "total": self.total, "error": self.error,
                "result": self.result, "steps": self.steps[-40:]}


class Queue:
    def __init__(self, workers: int = 2) -> None:
        self._jobs: dict[str, Job] = {}
        self._lock = threading.Lock()
        self._pool = ThreadPoolExecutor(max_workers=workers)

    def submit(self, kind: str, fn, total: int = 0) -> Job:
        job = Job(uuid.uuid4().hex[:12], kind, total=total)
        with self._lock:
            self._jobs[job.id] = job

        def wrapped() -> None:
            job.state = "running"
            try:
                job.result = fn(job) or {}
                job.state = "done"
            except Exception as e:  # noqa: BLE001
                job.state = "failed"
                job.error = str(e)

        self._pool.submit(wrapped)
        return job

    def get(self, jid: str) -> Job | None:
        return self._jobs.get(jid)