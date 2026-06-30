from __future__ import annotations

import json
import time
from pathlib import Path


class Telemetry:
    """Lightweight local telemetry logger for balancing and monetization funnel."""

    def __init__(self, path: str = "data/telemetry.jsonl") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.session_id = f"session-{int(time.time() * 1000)}"
        self.enabled = True

    def track(self, event: str, payload: dict | None = None) -> None:
        if not self.enabled:
            return
        record = {
            "t": int(time.time()),
            "session": self.session_id,
            "event": event,
            "payload": payload or {},
        }
        try:
            with self.path.open("a", encoding="utf-8") as fp:
                fp.write(json.dumps(record, separators=(",", ":")) + "\n")
        except Exception:
            # Telemetry should never break gameplay.
            return

