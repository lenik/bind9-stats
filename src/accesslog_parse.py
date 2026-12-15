#!/usr/bin/env python3
# Copyright (C) 2026 Lenik <bind9-stats@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Parse BIND9 access/query log timestamps and query fields."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo

# Classic BIND print-time local: 15-Dec-2026 07:42:01.123
_LOCAL_TS = re.compile(
    r"^(?P<ts>\d{2}-[A-Za-z]{3}-\d{4}\s+\d{2}:\d{2}:\d{2}(?:\.\d+)?)\b"
)

# ISO-8601 (utc / tzinfo / bare local): 2023-02-23T21:31:02.205Z
_ISO_TS = re.compile(
    r"^(?P<ts>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?"
    r"(?:Z|[+-]\d{2}:?\d{2})?)\b"
)

_QUERY = re.compile(
    r"client\s+(?:@\S+\s+)?(?P<client>\S+)#(?P<port>\d+)\s+"
    r"\((?P<viewname>[^)]*)\):\s+query:\s+"
    r"(?P<qname>\S+)\s+(?P<qclass>\S+)\s+(?P<qtype>\S+)"
)

_MONTHS = {
    "Jan": 1,
    "Feb": 2,
    "Mar": 3,
    "Apr": 4,
    "May": 5,
    "Jun": 6,
    "Jul": 7,
    "Aug": 8,
    "Sep": 9,
    "Oct": 10,
    "Nov": 11,
    "Dec": 12,
}


@dataclass(frozen=True)
class QueryEvent:
    when: datetime  # always timezone-aware UTC
    client: str
    qname: str
    qclass: str
    qtype: str
    raw: str


def _parse_local_bind_ts(text: str, local_tz: ZoneInfo) -> Optional[datetime]:
    # dd-Mmm-yyyy HH:MM:SS[.fff]
    try:
        day_s, mon_s, rest = text.split("-", 2)
        year_s, time_s = rest.split(None, 1)
        mon = _MONTHS.get(mon_s[:1].upper() + mon_s[1:3].lower())
        if mon is None:
            return None
        if "." in time_s:
            hms, frac = time_s.split(".", 1)
            micro = int((frac + "000000")[:6])
        else:
            hms = time_s
            micro = 0
        hour, minute, second = (int(x) for x in hms.split(":"))
        dt = datetime(
            int(year_s),
            mon,
            int(day_s),
            hour,
            minute,
            second,
            micro,
            tzinfo=local_tz,
        )
        return dt.astimezone(timezone.utc)
    except (ValueError, IndexError):
        return None


def _parse_iso_ts(text: str, local_tz: ZoneInfo) -> Optional[datetime]:
    s = text.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    # Allow +0800 → +08:00
    if re.search(r"[+-]\d{4}$", s):
        s = s[:-2] + ":" + s[-2:]
    try:
        if re.search(r"[+-]\d{2}:\d{2}$", s):
            dt = datetime.fromisoformat(s)
        else:
            dt = datetime.fromisoformat(s).replace(tzinfo=local_tz)
        return dt.astimezone(timezone.utc)
    except ValueError:
        return None


def parse_timestamp(line: str, local_tz: Optional[ZoneInfo] = None) -> Optional[datetime]:
    """Return UTC datetime for the leading timestamp on a log line, if any."""
    tz = local_tz or ZoneInfo("UTC")
    m = _ISO_TS.match(line)
    if m:
        return _parse_iso_ts(m.group("ts"), tz)
    m = _LOCAL_TS.match(line)
    if m:
        return _parse_local_bind_ts(m.group("ts"), tz)
    return None


def utc_date(when: datetime) -> date:
    return when.astimezone(timezone.utc).date()


def archive_relpath(d: date, compressed: bool = False) -> str:
    name = f"{d.isoformat()}.log"
    if compressed:
        name += ".zst"
    return f"{d.year:04d}/{d.year:04d}-{d.month:02d}/{name}"


def parse_query_fields(line: str) -> Optional[tuple[str, str, str, str]]:
    """Return (client, qname, qclass, qtype) if the line looks like a BIND query."""
    m = _QUERY.search(line)
    if not m:
        return None
    return (
        m.group("client"),
        m.group("qname").rstrip("."),
        m.group("qclass"),
        m.group("qtype"),
    )


def is_query_line(line: str) -> bool:
    return parse_query_fields(line) is not None


def parse_query(
    line: str,
    local_tz: Optional[ZoneInfo] = None,
    *,
    fallback_when: Optional[datetime] = None,
) -> Optional[QueryEvent]:
    """Parse a query line. Use fallback_when when the line has no timestamp."""
    when = parse_timestamp(line, local_tz)
    if when is None:
        when = fallback_when
    if when is None:
        return None
    fields = parse_query_fields(line)
    if fields is None:
        return None
    client, qname, qclass, qtype = fields
    return QueryEvent(
        when=when,
        client=client,
        qname=qname,
        qclass=qclass,
        qtype=qtype,
        raw=line if line.endswith("\n") else line + "\n",
    )


def midnight_utc(d: date) -> datetime:
    return datetime(d.year, d.month, d.day, tzinfo=timezone.utc)


def parse_year_range(text: Optional[str]) -> Optional[tuple[int, int]]:
    """Parse YEAR or YEAR-YEAR. None means all years."""
    if text is None or text.strip() == "" or text.strip().lower() == "all":
        return None
    text = text.strip()
    if "-" in text:
        a, b = text.split("-", 1)
        lo, hi = int(a), int(b)
    else:
        lo = hi = int(text)
    if lo > hi:
        lo, hi = hi, lo
    return lo, hi


def parse_month_range(text: Optional[str]) -> Optional[tuple[int, int]]:
    """Parse MO or MO-MO (1–12). None means all months."""
    if text is None or text.strip() == "" or text.strip().lower() == "all":
        return None
    text = text.strip()
    if "-" in text:
        a, b = text.split("-", 1)
        lo, hi = int(a), int(b)
    else:
        lo = hi = int(text)
    if not (1 <= lo <= 12 and 1 <= hi <= 12):
        raise ValueError(f"month out of range: {text}")
    if lo > hi:
        lo, hi = hi, lo
    return lo, hi


def in_year_month(
    d: date,
    years: Optional[tuple[int, int]],
    months: Optional[tuple[int, int]],
) -> bool:
    if years is not None and not (years[0] <= d.year <= years[1]):
        return False
    if months is not None and not (months[0] <= d.month <= months[1]):
        return False
    return True
