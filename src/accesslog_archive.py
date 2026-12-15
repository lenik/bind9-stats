#!/usr/bin/env python3
# Copyright (C) 2026 Lenik <bind9-stats@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""Archive BIND9 access logs into UTC day files."""

from __future__ import annotations

import gzip
import io
import subprocess
import sys
from collections import defaultdict
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Iterable, Optional, TextIO
from zoneinfo import ZoneInfo

from accesslog_parse import archive_relpath, is_query_line, parse_timestamp, utc_date

_ZSTD_ARGS = ["zstd", "-T0", "-15", "-c", "--stdout"]


def _open_text_log(path: Path) -> TextIO:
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


def _zstd_compress(data: bytes) -> bytes:
    try:
        proc = subprocess.run(
            _ZSTD_ARGS,
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
    except FileNotFoundError as e:
        raise RuntimeError("zstd is required for --zstd; install the zstd package") from e
    except subprocess.CalledProcessError as e:
        err = e.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"zstd failed: {err or e}") from e
    return proc.stdout


def _append_bytes(dest: Path, payload: bytes) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("ab") as fh:
        fh.write(payload)


def _file_mtime_utc_date(path: Path) -> date:
    ts = path.stat().st_mtime
    return datetime.fromtimestamp(ts, tz=timezone.utc).date()


def archive_files(
    files: Iterable[str],
    outdir: Path,
    *,
    delete: bool = False,
    zstd: bool = False,
    fallback_date: Optional[date] = None,
    use_mtime: bool = False,
    local_tz: Optional[ZoneInfo] = None,
    verbose: int = 0,
    prog: str = "accesslog",
) -> int:
    """Split access logs by UTC date under outdir. Return process exit code."""
    if fallback_date is not None and use_mtime:
        print(f"{prog}: use only one of --date and --mtime", file=sys.stderr)
        return 1

    tz = local_tz or ZoneInfo("UTC")
    totals_lines = 0
    totals_skipped = 0
    totals_undated = 0
    written_days: set[str] = set()

    for src in files:
        path = Path(src)
        if not path.is_file():
            print(f"{prog}: not a file: {src}", file=sys.stderr)
            return 1
        if verbose > 0:
            print(f"{prog}: reading {path}", file=sys.stderr)

        file_fallback: Optional[date] = None
        if use_mtime:
            try:
                file_fallback = _file_mtime_utc_date(path)
            except OSError as e:
                print(f"{prog}: {e}", file=sys.stderr)
                return 1
            if verbose > 0:
                print(f"{prog}: undated lines -> {file_fallback} (mtime)", file=sys.stderr)
        elif fallback_date is not None:
            file_fallback = fallback_date

        buckets: dict[str, list[str]] = defaultdict(list)
        skipped = 0
        undated = 0
        try:
            with _open_text_log(path) as fh:
                for line in fh:
                    when = parse_timestamp(line, tz)
                    if when is not None:
                        d = utc_date(when)
                    elif file_fallback is not None and is_query_line(line):
                        d = file_fallback
                        undated += 1
                    else:
                        skipped += 1
                        if verbose > 1:
                            print(f"{prog}: skip (no timestamp): {line[:80]!r}", file=sys.stderr)
                        continue
                    rel = archive_relpath(d, compressed=False)
                    buckets[rel].append(line if line.endswith("\n") else line + "\n")
        except OSError as e:
            print(f"{prog}: {e}", file=sys.stderr)
            return 1
        except RuntimeError as e:
            print(f"{prog}: {e}", file=sys.stderr)
            return 1

        for rel, lines in sorted(buckets.items()):
            text = "".join(lines).encode("utf-8")
            if zstd:
                dest_rel = rel + ".zst"
                try:
                    payload = _zstd_compress(text)
                except RuntimeError as e:
                    print(f"{prog}: {e}", file=sys.stderr)
                    return 1
            else:
                dest_rel = rel
                payload = text
            dest = outdir / dest_rel
            try:
                _append_bytes(dest, payload)
            except OSError as e:
                print(f"{prog}: {e}", file=sys.stderr)
                return 1
            written_days.add(dest_rel)
            totals_lines += len(lines)
            if verbose > 0:
                print(f"{prog}: wrote {len(lines)} lines -> {dest}", file=sys.stderr)

        totals_skipped += skipped
        totals_undated += undated
        if delete:
            try:
                path.unlink()
                if verbose > 0:
                    print(f"{prog}: deleted {path}", file=sys.stderr)
            except OSError as e:
                print(f"{prog}: failed to delete {path}: {e}", file=sys.stderr)
                return 1

    if verbose >= 0:
        extra = []
        if totals_undated:
            extra.append(f"undated {totals_undated}")
        if totals_skipped:
            extra.append(f"skipped {totals_skipped}")
        print(
            f"{prog}: archived {totals_lines} lines into {len(written_days)} day file(s)"
            + (f", {', '.join(extra)}" if extra else ""),
            file=sys.stderr,
        )

    if totals_lines == 0 and totals_skipped > 0:
        print(
            f"{prog}: no timestamps in input (BIND print-time is probably off); "
            f"re-run with --mtime or --date YYYY-MM-DD for undated query lines",
            file=sys.stderr,
        )
        return 1
    return 0
