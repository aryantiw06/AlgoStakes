"""Single UTC convention for storage, arithmetic, and API serialization.

The SQLite database stores naive UTC datetimes (legacy behaviour). Every API
response must render them as explicit UTC instants ending in ``Z`` so the
browser never interprets a UTC value as local wall-clock time.
"""
from datetime import datetime, timezone
from typing import Annotated

from pydantic import PlainSerializer


def utc_now() -> datetime:
    """Timezone-aware UTC now."""
    return datetime.now(timezone.utc)


def utc_now_naive() -> datetime:
    """Naive UTC now, matching the DateTime columns used by the ORM."""
    return utc_now().replace(tzinfo=None)


def as_utc(value: datetime) -> datetime:
    """Interpret a naive datetime as UTC; normalize an aware datetime to UTC."""
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def utc_iso(value: datetime) -> str:
    """Serialize any datetime as an ISO-8601 UTC instant with a ``Z`` suffix."""
    return as_utc(value).isoformat().replace("+00:00", "Z")


def epoch_to_utc_naive(epoch_seconds: int | float) -> datetime:
    """Convert a UNIX epoch into the naive UTC representation stored in SQLite."""
    return datetime.fromtimestamp(epoch_seconds, timezone.utc).replace(tzinfo=None)


def epoch_to_utc_aware(epoch_seconds: int | float) -> datetime:
    return datetime.fromtimestamp(epoch_seconds, timezone.utc)


# Pydantic v2 annotation: python-level values stay ``datetime``; JSON output is
# always an explicit UTC instant. ``when_used="json"`` keeps model_dump()
# (python mode) unchanged for internal service code.
UtcDateTime = Annotated[
    datetime,
    PlainSerializer(utc_iso, return_type=str, when_used="json"),
]
