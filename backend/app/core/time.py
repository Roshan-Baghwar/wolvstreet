"""Application clock helpers.

The released schema stores UTC timestamps in timezone-naive SQL columns
(`TIMESTAMP WITHOUT TIME ZONE` on PostgreSQL).  Keep that persistence contract
while obtaining the current time through Python's supported aware-UTC API.
"""

from datetime import datetime, timezone


def utc_now_naive() -> datetime:
    """Return the current UTC instant as a naive datetime for persistence."""

    return datetime.now(timezone.utc).replace(tzinfo=None)
