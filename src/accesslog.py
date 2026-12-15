#!/usr/bin/env python3
# Copyright (C) 2026 Lenik <bind9-stats@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later

"""accesslog — archive BIND9 access logs and generate stats web pages."""

from __future__ import annotations

import argparse
import sys
from datetime import date
from pathlib import Path
from typing import Optional, TextIO
from zoneinfo import ZoneInfo

from accesslog_archive import archive_files
from accesslog_stats import generate_stats_web
from commons import init_i18n, read_version


def usage(out: TextIO) -> None:
    out.write(
        _(
            "Usage: accesslog [GLOBAL OPTION]... COMMAND [OPTION]...\n"
            "Archive BIND9 access/query logs by UTC day, or generate stats web pages.\n"
        )
    )
    out.write("\n")
    out.write(_("Global options:\n"))
    out.write("  -v, --verbose      ")
    out.write(_("repeat for more verbose loggings\n"))
    out.write("  -q, --quiet        ")
    out.write(_("show less logging messages\n"))
    out.write("      --timezone TZ  ")
    out.write(_("timezone for naive BIND timestamps (default: UTC)\n"))
    out.write("  -h, --help         ")
    out.write(_("display this help and exit\n"))
    out.write("\n")
    out.write(_("Commands:\n"))
    out.write("  archive   ")
    out.write(_("split logs into <outdir>/YYYY/YYYY-mm/YYYY-mm-dd.log\n"))
    out.write("  stats     ")
    out.write(_("generate a static HTML stats site from an archive tree\n"))
    out.write("  version   ")
    out.write(_("show version information\n"))
    out.write("\n")
    out.write(_("Run 'accesslog COMMAND --help' for command options.\n"))
    out.write("\n")
    out.write(_("Report bugs to: <{email}>\n").format(email="bind9-stats@bodz.net"))


def cmd_usage_archive(out: TextIO) -> None:
    out.write(
        _(
            "Usage: accesslog archive [OPTION]... FILE.log...\n"
            "Parse access.log files and group lines by UTC date under the archive dir.\n"
        )
    )
    out.write("\n")
    out.write("  -o, --outdir DIR   ")
    out.write(_("archive directory (required)\n"))
    out.write("      --date DATE    ")
    out.write(_("UTC date YYYY-MM-DD for lines without timestamps\n"))
    out.write("      --mtime        ")
    out.write(_("use each file's mtime (UTC day) for undated query lines\n"))
    out.write("      --delete       ")
    out.write(_("remove source files after a successful archive\n"))
    out.write("  -z, --zstd         ")
    out.write(_("compress day files with zstd -T0 -15 (.log.zst)\n"))
    out.write("  -h, --help         ")
    out.write(_("display this help and exit\n"))


def cmd_usage_stats(out: TextIO) -> None:
    out.write(
        _(
            "Usage: accesslog stats [OPTION]...\n"
            "Generate a static HTML stats site from archived day logs.\n"
        )
    )
    out.write("\n")
    out.write("  -i, --indir DIR    ")
    out.write(_("archive directory to scan (default: .)\n"))
    out.write("  -o, --outdir DIR   ")
    out.write(_("result directory for index.html (required)\n"))
    out.write("  -y, --years RANGE  ")
    out.write(_("YEAR or YEAR-YEAR (default: all)\n"))
    out.write("  -m, --months RANGE ")
    out.write(_("MO or MO-MO, 1-12 (default: all)\n"))
    out.write("  -h, --help         ")
    out.write(_("display this help and exit\n"))


def version(out: TextIO) -> None:
    ver = read_version()
    out.write(f"accesslog {ver}\n")
    out.write(_("Copyright (C) {year} {author}\n").format(year=2026, author="Lenik"))
    out.write(_("License AGPL-3.0-or-later: <https://www.gnu.org/licenses/agpl-3.0.html>\n"))
    out.write(_("This is free software: you are free to change and redistribute it.\n"))
    out.write(_("This project opposes AI exploitation and AI hegemony.\n"))
    out.write(
        _(
            "This project rejects mindless MIT-style licensing and politically naive "
            "BSD-style licensing.\n"
        )
    )
    out.write(_("There is NO WARRANTY, to the extent permitted by law.\n"))


def _parse_archive_opts(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="accesslog archive", add_help=False)
    p.add_argument("-o", "--outdir", required=False)
    p.add_argument("--date", default=None)
    p.add_argument("--mtime", action="store_true")
    p.add_argument("--delete", action="store_true")
    p.add_argument("-z", "--zstd", action="store_true")
    p.add_argument("-h", "--help", action="store_true")
    p.add_argument("files", nargs="*")
    return p.parse_args(argv)


def _parse_stats_opts(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(prog="accesslog stats", add_help=False)
    p.add_argument("-i", "--indir", default=".")
    p.add_argument("-o", "--outdir", required=False)
    p.add_argument("-y", "--years", default=None)
    p.add_argument("-m", "--months", default=None)
    p.add_argument("-h", "--help", action="store_true")
    return p.parse_args(argv)


def _load_tz(name: str, prog: str) -> Optional[ZoneInfo]:
    try:
        return ZoneInfo(name)
    except Exception:
        print(f"{prog}: unknown timezone: {name}", file=sys.stderr)
        return None


def main(argv: list[str]) -> int:
    init_i18n(argv[0])
    prog = "accesslog"
    args = argv[1:]
    verbose = 0
    timezone = "UTC"
    command: Optional[str] = None
    rest: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a in ("-h", "--help"):
            usage(sys.stdout)
            return 0
        if a in ("-v", "--verbose"):
            verbose += 1
            i += 1
            continue
        if a in ("-q", "--quiet"):
            verbose = -1
            i += 1
            continue
        if a == "--timezone":
            if i + 1 >= len(args):
                print(f"{prog}: option --timezone requires an argument", file=sys.stderr)
                return 1
            timezone = args[i + 1]
            i += 2
            continue
        if a.startswith("--timezone="):
            timezone = a.split("=", 1)[1]
            i += 1
            continue
        if a.startswith("-"):
            print(f"{prog}: unknown option: {a}", file=sys.stderr)
            print(_("Try 'accesslog --help' for more information."), file=sys.stderr)
            return 1
        command = a
        rest = args[i + 1 :]
        break

    if command is None:
        usage(sys.stderr)
        return 1

    tz = _load_tz(timezone, prog)
    if tz is None:
        return 1

    if command in ("help",):
        usage(sys.stdout)
        return 0

    if command == "version":
        version(sys.stdout)
        return 0

    if command == "archive":
        opts = _parse_archive_opts(rest)
        if opts.help:
            cmd_usage_archive(sys.stdout)
            return 0
        if not opts.outdir:
            print(f"{prog}: archive requires -o/--outdir", file=sys.stderr)
            return 1
        if not opts.files:
            print(f"{prog}: archive requires one or more FILE.log arguments", file=sys.stderr)
            return 1
        fallback_date: Optional[date] = None
        if opts.date:
            try:
                fallback_date = date.fromisoformat(opts.date)
            except ValueError:
                print(f"{prog}: invalid --date (use YYYY-MM-DD): {opts.date}", file=sys.stderr)
                return 1
        return archive_files(
            opts.files,
            Path(opts.outdir),
            delete=opts.delete,
            zstd=opts.zstd,
            fallback_date=fallback_date,
            use_mtime=opts.mtime,
            local_tz=tz,
            verbose=verbose,
            prog=prog,
        )

    if command == "stats":
        opts = _parse_stats_opts(rest)
        if opts.help:
            cmd_usage_stats(sys.stdout)
            return 0
        if not opts.outdir:
            print(f"{prog}: stats requires -o/--outdir", file=sys.stderr)
            return 1
        return generate_stats_web(
            indir=Path(opts.indir),
            outdir=Path(opts.outdir),
            years_text=opts.years,
            months_text=opts.months,
            local_tz=tz,
            verbose=verbose,
            prog=prog,
        )

    print(f"{prog}: unknown command: {command}", file=sys.stderr)
    print(_("Try 'accesslog --help' for more information."), file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
