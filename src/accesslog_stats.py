#!/usr/bin/env python3
# Copyright (C) 2026 Lenik <bind9-stats@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Generate a static HTML stats site from archived access logs."""

from __future__ import annotations

import html
import gzip
import io
import json
import subprocess
import sys
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Iterator, Optional, TextIO
from zoneinfo import ZoneInfo

from accesslog_parse import (
    QueryEvent,
    in_year_month,
    midnight_utc,
    parse_month_range,
    parse_query,
    parse_year_range,
    utc_date,
)


@dataclass
class Stats:
    total: int = 0
    by_day: Counter[str] = field(default_factory=Counter)
    by_month: Counter[str] = field(default_factory=Counter)
    by_year: Counter[str] = field(default_factory=Counter)
    by_qtype: Counter[str] = field(default_factory=Counter)
    by_client: Counter[str] = field(default_factory=Counter)
    by_qname: Counter[str] = field(default_factory=Counter)

    def add(self, ev: QueryEvent) -> None:
        d = utc_date(ev.when)
        self.total += 1
        self.by_day[d.isoformat()] += 1
        self.by_month[f"{d.year:04d}-{d.month:02d}"] += 1
        self.by_year[f"{d.year:04d}"] += 1
        self.by_qtype[ev.qtype] += 1
        self.by_client[ev.client] += 1
        self.by_qname[ev.qname.lower()] += 1


def _open_archived(path: Path) -> TextIO:
    name = path.name.lower()
    if name.endswith(".gz"):
        return io.TextIOWrapper(gzip.open(path, "rb"), encoding="utf-8", errors="replace")
    if name.endswith(".zst") or name.endswith(".zstd"):
        try:
            raw = subprocess.check_output(
                ["zstd", "-dc", "--stdout", str(path)],
                stderr=subprocess.PIPE,
            )
        except FileNotFoundError as e:
            raise RuntimeError("zstd is required to read .zst logs") from e
        except subprocess.CalledProcessError as e:
            err = e.stderr.decode("utf-8", errors="replace").strip()
            raise RuntimeError(f"zstd decompress failed: {err or e}") from e
        return io.StringIO(raw.decode("utf-8", errors="replace"))
    return path.open("r", encoding="utf-8", errors="replace")


def iter_archive_files(
    indir: Path,
    years: Optional[tuple[int, int]],
    months: Optional[tuple[int, int]],
) -> Iterator[tuple[Path, date]]:
    if not indir.is_dir():
        return
    for path in sorted(indir.rglob("*")):
        if not path.is_file():
            continue
        name = path.name
        # Expect YYYY-mm-dd.log or .log.zst / .log.gz
        stem = name
        for suf in (".zst", ".zstd", ".gz"):
            if stem.lower().endswith(suf):
                stem = stem[: -len(suf)]
                break
        if not stem.endswith(".log"):
            continue
        day_s = stem[: -len(".log")]
        try:
            d = date.fromisoformat(day_s)
        except ValueError:
            continue
        if not in_year_month(d, years, months):
            continue
        yield path, d


def collect_stats(
    indir: Path,
    *,
    years: Optional[tuple[int, int]] = None,
    months: Optional[tuple[int, int]] = None,
    local_tz: Optional[ZoneInfo] = None,
    verbose: int = 0,
    prog: str = "accesslog",
) -> Stats:
    tz = local_tz or ZoneInfo("UTC")
    stats = Stats()
    files = list(iter_archive_files(indir, years, months))
    if verbose > 0:
        print(f"{prog}: scanning {len(files)} archive file(s) under {indir}", file=sys.stderr)
    for path, file_day in files:
        if verbose > 1:
            print(f"{prog}: parse {path}", file=sys.stderr)
        fallback = midnight_utc(file_day)
        try:
            with _open_archived(path) as fh:
                for line in fh:
                    ev = parse_query(line, tz, fallback_when=fallback)
                    if ev is None:
                        continue
                    d = utc_date(ev.when)
                    if not in_year_month(d, years, months):
                        continue
                    stats.add(ev)
        except (OSError, RuntimeError) as e:
            print(f"{prog}: {e}", file=sys.stderr)
    return stats


def _top(counter: Counter[str], n: int = 20) -> list[tuple[str, int]]:
    return counter.most_common(n)


def _bar_rows(items: list[tuple[str, int]], max_w: int = 320) -> str:
    if not items:
        return "<p class='empty'>No data</p>"
    peak = max(v for _, v in items) or 1
    rows = []
    for label, val in items:
        w = max(1, int(round(max_w * val / peak)))
        rows.append(
            "<tr>"
            f"<th scope='row'>{html.escape(label)}</th>"
            f"<td class='num'>{val:,}</td>"
            f"<td class='bar'><span style='width:{w}px'></span></td>"
            "</tr>"
        )
    return "<table class='bars'>\n" + "\n".join(rows) + "\n</table>"


def _series_svg(points: list[tuple[str, int]], width: int = 720, height: int = 160) -> str:
    if not points:
        return "<p class='empty'>No data</p>"
    vals = [v for _, v in points]
    peak = max(vals) or 1
    n = len(points)
    pad = 8
    usable_w = width - 2 * pad
    usable_h = height - 2 * pad
    step = usable_w / max(n - 1, 1)
    coords = []
    for i, v in enumerate(vals):
        x = pad + i * step
        y = pad + usable_h - (v / peak) * usable_h
        coords.append(f"{x:.1f},{y:.1f}")
    poly = " ".join(coords)
    # simple area fill
    area = f"{pad:.1f},{pad + usable_h:.1f} " + poly + f" {pad + (n - 1) * step:.1f},{pad + usable_h:.1f}"
    first = html.escape(points[0][0])
    last = html.escape(points[-1][0])
    return (
        f"<svg class='spark' viewBox='0 0 {width} {height}' role='img' "
        f"aria-label='Queries from {first} to {last}'>"
        f"<polygon points='{area}' class='area'/>"
        f"<polyline points='{poly}' class='line'/>"
        "</svg>"
        f"<p class='range'>{first} — {last}</p>"
    )


_CSS = """
:root {
  --bg: #f4f7f5;
  --ink: #1a2421;
  --muted: #5a6b64;
  --accent: #0b6e4f;
  --card: #ffffff;
  --line: #d5e0db;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font: 15px/1.45 "Segoe UI", "Helvetica Neue", sans-serif;
  color: var(--ink);
  background:
    radial-gradient(1200px 500px at 10% -10%, #d9efe6 0%, transparent 55%),
    radial-gradient(900px 400px at 100% 0%, #e7eef5 0%, transparent 50%),
    var(--bg);
}
header {
  padding: 2.2rem 1.5rem 1rem;
  max-width: 960px;
  margin: 0 auto;
}
header h1 {
  margin: 0 0 0.35rem;
  font-size: 1.85rem;
  letter-spacing: -0.02em;
  color: var(--accent);
}
header p { margin: 0; color: var(--muted); }
main {
  max-width: 960px;
  margin: 0 auto 3rem;
  padding: 0 1.5rem;
  display: grid;
  gap: 1.25rem;
}
section {
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 10px;
  padding: 1rem 1.15rem 1.2rem;
}
section h2 {
  margin: 0 0 0.75rem;
  font-size: 1.05rem;
}
.kpis {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 0.75rem;
}
.kpi {
  background: linear-gradient(180deg, #f7fbf9, #eef6f2);
  border: 1px solid var(--line);
  border-radius: 8px;
  padding: 0.85rem 1rem;
}
.kpi .label { color: var(--muted); font-size: 0.85rem; }
.kpi .value { font-size: 1.55rem; font-weight: 650; letter-spacing: -0.02em; }
table.bars { width: 100%; border-collapse: collapse; }
table.bars th, table.bars td { padding: 0.28rem 0.4rem; vertical-align: middle; }
table.bars th { text-align: left; font-weight: 550; max-width: 16rem; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
table.bars td.num { text-align: right; font-variant-numeric: tabular-nums; width: 5.5rem; color: var(--muted); }
table.bars td.bar span {
  display: inline-block; height: 0.55rem; border-radius: 99px;
  background: linear-gradient(90deg, #0b6e4f, #3aa882);
}
svg.spark { width: 100%; height: auto; display: block; }
svg.spark .area { fill: rgba(11, 110, 79, 0.15); }
svg.spark .line { fill: none; stroke: #0b6e4f; stroke-width: 2; }
.range { margin: 0.35rem 0 0; color: var(--muted); font-size: 0.85rem; }
.empty { color: var(--muted); margin: 0; }
footer { max-width: 960px; margin: 0 auto 2rem; padding: 0 1.5rem; color: var(--muted); font-size: 0.85rem; }
"""


def render_html(stats: Stats, *, title: str = "BIND9 access log stats") -> str:
    days = sorted(stats.by_day.items())
    months = sorted(stats.by_month.items())
    years = sorted(stats.by_year.items())
    qtypes = _top(stats.by_qtype, 30)
    clients = _top(stats.by_client, 25)
    names = _top(stats.by_qname, 25)

    day_span = f"{days[0][0]} … {days[-1][0]}" if days else "—"
    meta = {
        "total": stats.total,
        "days": len(stats.by_day),
        "months": len(stats.by_month),
        "years": len(stats.by_year),
    }

    body = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{html.escape(title)}</title>
<style>{_CSS}</style>
</head>
<body>
<header>
  <h1>{html.escape(title)}</h1>
  <p>UTC day grouping · {html.escape(day_span)}</p>
</header>
<main>
  <section>
    <h2>Overview</h2>
    <div class="kpis">
      <div class="kpi"><div class="label">Queries</div><div class="value">{stats.total:,}</div></div>
      <div class="kpi"><div class="label">Days</div><div class="value">{meta['days']:,}</div></div>
      <div class="kpi"><div class="label">Months</div><div class="value">{meta['months']:,}</div></div>
      <div class="kpi"><div class="label">Years</div><div class="value">{meta['years']:,}</div></div>
    </div>
  </section>
  <section>
    <h2>Queries per day</h2>
    {_series_svg(days)}
  </section>
  <section>
    <h2>Queries per month</h2>
    {_bar_rows(months)}
  </section>
  <section>
    <h2>Queries per year</h2>
    {_bar_rows(years)}
  </section>
  <section>
    <h2>Query types</h2>
    {_bar_rows(qtypes)}
  </section>
  <section>
    <h2>Top clients</h2>
    {_bar_rows(clients)}
  </section>
  <section>
    <h2>Top names</h2>
    {_bar_rows(names)}
  </section>
</main>
<footer>
  Generated by accesslog stats · data embedded below for reuse
  <script type="application/json" id="stats-json">{json.dumps({
      "total": stats.total,
      "by_day": dict(days),
      "by_month": dict(months),
      "by_year": dict(years),
      "by_qtype": dict(qtypes),
      "by_client": dict(clients),
      "by_qname": dict(names),
  }, ensure_ascii=False)}</script>
</footer>
</body>
</html>
"""
    return body


def generate_stats_web(
    *,
    indir: Path,
    outdir: Path,
    years_text: Optional[str] = None,
    months_text: Optional[str] = None,
    local_tz: Optional[ZoneInfo] = None,
    verbose: int = 0,
    prog: str = "accesslog",
) -> int:
    try:
        years = parse_year_range(years_text)
        months = parse_month_range(months_text)
    except ValueError as e:
        print(f"{prog}: {e}", file=sys.stderr)
        return 1

    if not indir.is_dir():
        print(f"{prog}: archive dir not found: {indir}", file=sys.stderr)
        return 1

    stats = collect_stats(
        indir,
        years=years,
        months=months,
        local_tz=local_tz,
        verbose=verbose,
        prog=prog,
    )
    outdir.mkdir(parents=True, exist_ok=True)
    index = outdir / "index.html"
    try:
        index.write_text(render_html(stats), encoding="utf-8")
    except OSError as e:
        print(f"{prog}: {e}", file=sys.stderr)
        return 1
    if verbose >= 0:
        print(f"{prog}: wrote {index} ({stats.total:,} queries)", file=sys.stderr)
    return 0
