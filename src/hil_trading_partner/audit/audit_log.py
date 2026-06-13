from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hil_trading_partner.core.models import AuditEvent, to_jsonable
from hil_trading_partner.core.paths import audit_log_path, ensure_runtime_dirs, project_root
from hil_trading_partner.core.time import utc_now


class AuditLogger:
    def __init__(self, root: str | Path | None = None) -> None:
        self.root = project_root(root)
        ensure_runtime_dirs(self.root)
        self.path = audit_log_path(self.root)

    def log(self, event_type: str, payload: dict[str, Any], actor: str = "system") -> AuditEvent:
        event = AuditEvent(
            timestamp=utc_now(),
            event_type=event_type,
            actor=actor,
            payload=payload,
            hash_previous=None,
        )
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(to_jsonable(event), sort_keys=True) + "\n")
        return event
