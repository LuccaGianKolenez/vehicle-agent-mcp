from __future__ import annotations

import hashlib
import json
from typing import Iterable, Mapping


def _normalize_record(record: Mapping[str, object]) -> str:
    """Converte um mapping em string determinística para hashing."""

    def _default(obj: object):  # pragma: no cover - fallback raro
        if hasattr(obj, "value"):
            return getattr(obj, "value")
        return str(obj)

    return json.dumps(record, sort_keys=True, default=_default, ensure_ascii=False)


def hash_record(record: Mapping[str, object]) -> str:
    payload = _normalize_record(record)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def hash_records(records: Iterable[Mapping[str, object]]) -> str:
    canonical_rows = [_normalize_record(r) for r in records]
    canonical_rows.sort()
    joined = "\n".join(canonical_rows)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()

