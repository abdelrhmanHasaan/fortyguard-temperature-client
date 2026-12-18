"""On-disk result cache keyed by endpoint plus request payload.

The cache is what makes a repeat run free: the key is a hash of the request
body, so the same AOI, date, hour and granularity resolve to the same file and
no second request is submitted.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional, Union

DEFAULT_CACHE_DIR = ".fortyguard-cache"


class ResultCache:
    """A directory of JSON files, one per distinct request."""

    def __init__(self, directory: Union[str, Path] = DEFAULT_CACHE_DIR) -> None:
        self.directory = Path(directory)

    def key(self, endpoint: str, payload: Mapping[str, Any]) -> str:
        blob = json.dumps(
            {"endpoint": endpoint, "payload": payload},
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=True,
        )
        return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:32]

    def path_for(self, key: str) -> Path:
        return self.directory / f"{key}.json"

    def get(self, key: str) -> Optional[dict]:
        path = self.path_for(key)
        if not path.is_file():
            return None
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return None
        return record if isinstance(record, dict) else None

    def put(
        self,
        key: str,
        *,
        endpoint: str,
        payload: Mapping[str, Any],
        activity_id: str,
        result: Mapping[str, Any],
    ) -> Path:
        self.directory.mkdir(parents=True, exist_ok=True)
        record = {
            "endpoint": endpoint,
            "payload": payload,
            "activity_id": activity_id,
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "result": result,
        }
        path = self.path_for(key)
        temp = path.with_suffix(".json.tmp")
        temp.write_text(json.dumps(record, indent=2, sort_keys=True), encoding="utf-8")
        temp.replace(path)
        return path
