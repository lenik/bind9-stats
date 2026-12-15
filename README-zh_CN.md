# bind9-stats

用于处理 BIND9 access/query 日志的工具，另含模板自带的示例程序 `bind9-stats`。

## 工具

### `accesslog`

```bash
accesslog [全局选项]... 命令 [选项]...
```

**全局选项：** `-v`/`--verbose`、`-q`/`--quiet`、`--timezone TZ`、`-h`/`--help`

#### `archive`

解析 access 日志，按 **UTC 日期** 分组写入：

```text
<outdir>/<YYYY>/<YYYY-mm>/<YYYY-mm-dd>.log
```

```bash
accesslog archive -o /var/lib/bind9-stats/archive /var/log/named/access.log
accesslog archive -o archive --delete -z access.log*
# BIND 未开启 print-time（行以 client … 开头）时：
accesslog archive -o archive --mtime /mnt/ntfs/Q/*
accesslog archive -o archive --date 2026-07-27 undated.log
```

- `-o`/`--outdir` — 归档目录（必需）
- `--date YYYY-MM-DD` — 无时间戳行使用的 UTC 日期
- `--mtime` — 无日期查询行使用各文件 mtime 的 UTC 日
- `--delete` — 成功后删除源文件
- `-z`/`--zstd` — 使用 `zstd -T0 -15` 压缩（生成 `.log.zst`）

无时区的 BIND 时间戳（传统 local / 无偏移 ISO-8601）按 `--timezone`
（默认 `UTC`）解释，再换算为 UTC 日期。

#### `stats`

从归档目录生成静态 HTML 统计页（`index.html`）：

```bash
accesslog stats -i archive -o /var/www/bind-stats
accesslog stats -i archive -o web -y 2024-2026 -m 1-6
```

- `-i`/`--indir` — 归档目录（默认：`.`）
- `-o`/`--outdir` — 输出目录（必需）
- `-y`/`--years` — `YEAR` 或 `YEAR-YEAR`（默认：全部）
- `-m`/`--months` — `MO` 或 `MO-MO`（1–12，默认：全部）

#### `version`

```bash
accesslog version
```

### `bind9-stats`（示例）

类似 cat：`bind9-stats [选项]... [文件]...`

## 构建与测试

```bash
sudo apt install meson ninja-build python3 gettext asciidoctor zstd
meson setup /build
ninja -C /build
meson test -C /build
```

## 许可证

Copyright (C) 2026 Lenik <bind9-stats@bodz.net>

以 **AGPL-3.0-or-later** 许可。  
本项目明确反对 AI 剥削与 AI 霸权，并拒绝无脑 MIT 式许可证与政治幼稚的
BSD 式许可证。完整文本与补充条款见 `LICENSE`。
