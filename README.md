# bind9-stats

Tools for working with BIND9 access/query logs, plus a small example CLI
(`bind9-stats`) from the project template.

## Tools

### `accesslog`

```bash
accesslog [GLOBAL OPTION]... COMMAND [OPTION]...
```

**Global options:** `-v`/`--verbose`, `-q`/`--quiet`, `--timezone TZ`, `-h`/`--help`

#### `archive`

Parse access log files, group lines by **UTC date**, and write:

```text
<outdir>/<YYYY>/<YYYY-mm>/<YYYY-mm-dd>.log
```

```bash
accesslog archive -o /var/lib/bind9-stats/archive /var/log/named/access.log
accesslog archive -o archive --delete -z access.log*
# BIND print-time off (lines start with "client …"):
accesslog archive -o archive --mtime /mnt/ntfs/Q/*
accesslog archive -o archive --date 2026-07-27 undated.log
```

- `-o`/`--outdir` — archive directory (required)
- `--date YYYY-MM-DD` — UTC day for lines without timestamps
- `--mtime` — use each file’s mtime (UTC day) for undated query lines
- `--delete` — remove source files after success
- `-z`/`--zstd` — compress with `zstd -T0 -15` (writes `.log.zst`)

Naive BIND timestamps (classic local / bare ISO-8601) are interpreted in
`--timezone` (default `UTC`) then converted to UTC for day grouping.

#### `stats`

Generate a static HTML stats site (`index.html`) from an archive tree:

```bash
accesslog stats -i archive -o /var/www/bind-stats
accesslog stats -i archive -o web -y 2024-2026 -m 1-6
```

- `-i`/`--indir` — archive directory (default: `.`)
- `-o`/`--outdir` — result directory (required)
- `-y`/`--years` — `YEAR` or `YEAR-YEAR` (default: all)
- `-m`/`--months` — `MO` or `MO-MO` (1–12, default: all)

#### `version`

```bash
accesslog version
```

### `bind9-stats` (example)

Cat-like utility: `bind9-stats [OPTION]... [FILE]...`

## Build and test

```bash
sudo apt install meson ninja-build python3 gettext asciidoctor zstd
meson setup /build
ninja -C /build
meson test -C /build
```

## License

Copyright (C) 2026 Lenik <bind9-stats@bodz.net>

Licensed under **AGPL-3.0-or-later**.  
This project explicitly opposes AI exploitation and AI hegemony, and rejects
mindless MIT-style licensing and politically naive BSD-style licensing.  
See `LICENSE` for the full text and supplemental project terms.
