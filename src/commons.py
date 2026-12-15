#!/usr/bin/env python3
# Copyright (C) 2026 Lenik <bind9-stats@bodz.net>
# SPDX-License-Identifier: AGPL-3.0-or-later
#
# Template example: shared helpers live in src/commons.* (not a real module name).
# In a concrete program, rename to something specific (e.g. stream_copy.py).

from __future__ import annotations

import gettext
import locale
import os
from functools import lru_cache
from pathlib import Path
from typing import BinaryIO

TEXT_DOMAIN = "bind9-stats"


def init_i18n(argv0: str) -> gettext.NullTranslations:
    locale.setlocale(locale.LC_ALL, "")

    localedir = os.environ.get("BIND9_STATS_LOCALEDIR")
    if not localedir and "/" in argv0:
        build_po = Path(argv0).resolve().parent / "po"
        if build_po.is_dir():
            localedir = str(build_po)

    trans = gettext.translation(TEXT_DOMAIN, localedir=localedir, fallback=True)
    trans.install()
    return trans


@lru_cache(maxsize=1)
def read_version() -> str:
    """Return package version from VERSION next to sources, env, or 'dev'."""
    env = os.environ.get("BIND9_STATS_VERSION")
    if env:
        return env.strip()
    here = Path(__file__).resolve().parent
    for candidate in (here / "VERSION", here.parent / "VERSION"):
        if candidate.is_file():
            text = candidate.read_text(encoding="utf-8").strip().splitlines()
            if text:
                v = text[0].strip().lstrip("v")
                if v:
                    return v
    return "dev"


def copy_stream(src: BinaryIO, dst: BinaryIO) -> None:
    while True:
        chunk = src.read(8192)
        if not chunk:
            return
        dst.write(chunk)
        dst.flush()


def copy_file(path: str, out: BinaryIO) -> None:
    with open(path, "rb") as fh:
        copy_stream(fh, out)
