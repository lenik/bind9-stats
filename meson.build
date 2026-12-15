project(
    'bind9-stats',
    version: run_command(
        'sh',
        '-c', '''
        v=$(
            command -v zfr >/dev/null 2>&1 && zfr version 2>/dev/null || true
        )
        if [ -z "$v" ] && [ -f VERSION ]; then
            v=$(head -n1 VERSION | tr -d '\r')
            v=${v#v}
        fi
        if [ -z "$v" ]; then
            v="0.0.0" # FIXED TO 0.0.0, DO NOT MODIFY
        fi
        printf '%s' "$v"
        ''',
        check: false,
    ).stdout().strip(),
    license: 'AGPL-3.0-or-later',
)

project_author = 'Lenik'
project_email = 'bind9-stats@bodz.net'
project_year = 2026

py = import('python').find_installation('python3')
fs = import('fs')
asciidoctor = find_program('asciidoctor', required: true)

prefix = get_option('prefix')
bindir = prefix / get_option('bindir')
datadir = prefix / get_option('datadir')
localedir = prefix / get_option('localedir')
mandir = prefix / get_option('mandir')
pkgdocdir = datadir / 'doc' / meson.project_name()

subdir('po')

copy_py = [
    py,
    '-c',
    'import os, shutil, sys; shutil.copyfile(sys.argv[1], sys.argv[2]); os.chmod(sys.argv[2], 0o755)',
]

bind9_stats_exe = custom_target(
    'bind9-stats',
    input: 'src/bind9-stats.py',
    output: 'bind9-stats',
    command: copy_py + ['@INPUT@', '@OUTPUT@'],
    build_by_default: true,
    install: true,
    install_dir: bindir,
)

accesslog_exe = custom_target(
    'accesslog',
    input: 'src/accesslog.py',
    output: 'accesslog',
    command: copy_py + ['@INPUT@', '@OUTPUT@'],
    build_by_default: true,
    install: true,
    install_dir: bindir,
)

foreach mod : ['commons', 'accesslog_parse', 'accesslog_archive', 'accesslog_stats']
    custom_target(
        mod,
        input: 'src' / (mod + '.py'),
        output: mod + '.py',
        command: ['cp', '@INPUT@', '@OUTPUT@'],
        build_by_default: true,
        install: true,
        install_dir: bindir,
    )
endforeach

custom_target(
    'VERSION',
    output: 'VERSION',
    command: [
        'sh',
        '-c',
        'echo "$1" > "$2"',
        'sh',
        meson.project_version(),
        '@OUTPUT@',
    ],
    build_by_default: true,
    install: true,
    install_dir: bindir,
)

install_data(
    'bind9-stats.bash',
    install_dir: datadir / 'bash-completion' / 'completions',
    rename: 'bind9-stats',
)

install_data(
    'accesslog.bash',
    install_dir: datadir / 'bash-completion' / 'completions',
    rename: 'accesslog',
)

install_data(
    [
        'LICENSE',
        'README.md',
        'README-zh_CN.md',
    ],
    install_dir: pkgdocdir,
)

man_attrs = [
    '-a', 'project-version=' + meson.project_version(),
    '-a', 'project-year=@0@'.format(project_year),
    '-a', 'project-author=' + project_author,
    '-a', 'project-email=' + project_email,
]

foreach man : ['bind9-stats', 'accesslog']
    custom_target(
        man + '-man',
        input: 'man' / (man + '.adoc'),
        output: man + '.1',
        command: [
            asciidoctor,
            '-b', 'manpage',
        ] + man_attrs + [
            '-o', '@OUTPUT@',
            '@INPUT@',
        ],
        build_by_default: true,
        install: true,
        install_dir: mandir / 'man1',
    )
endforeach

test(
    'python-unit',
    py,
    args: ['-m', 'unittest', 'discover', '-s', (meson.project_source_root() / 'tests'), '-p', 'test_*.py'],
    env: [
        'PYTHONPATH=' + (meson.project_source_root() / 'src'),
        'BIND9_STATS_LOCALEDIR=' + (meson.project_build_root() / 'po'),
    ],
)

run_target(
    'posync',
    command: [
        find_program('zfr'),
        'translate',
        '--sync',
        '-C', meson.project_source_root(),
    ],
)

run_target(
    'look',
    command: [
        find_program('zfr'),
        'build',
        '--look',
        '-C', meson.project_source_root(),
        '-b', meson.project_build_root(),
    ],
)

run_target(
    'install-symlinks',
    command: [
        'bash',
        '-euc', '''
            prefix="@0@"
            bindir="@1@"
            datadir="@2@"
            mandir="@3@"
            mkdir -p "$bindir" "$datadir/bash-completion/completions" "$mandir/man1"
            sudo ln -sfn "@BUILD_ROOT@/bind9-stats" "$bindir/bind9-stats"
            sudo ln -sfn "@BUILD_ROOT@/accesslog" "$bindir/accesslog"
            sudo ln -sfn "@BUILD_ROOT@/bind9-stats.1" "$mandir/man1/bind9-stats.1"
            sudo ln -sfn "@BUILD_ROOT@/accesslog.1" "$mandir/man1/accesslog.1"
            sudo ln -sfn "@SOURCE_ROOT@/bind9-stats.bash" "$datadir/bash-completion/completions/bind9-stats"
            sudo ln -sfn "@SOURCE_ROOT@/accesslog.bash" "$datadir/bash-completion/completions/accesslog"
            for m in commons accesslog_parse accesslog_archive accesslog_stats; do
                sudo ln -sfn "@BUILD_ROOT@/$m.py" "$bindir/$m.py"
            done
            sudo ln -sfn "@BUILD_ROOT@/VERSION" "$bindir/VERSION"
            printf "Symlinks installed under %s\n" "$prefix"
        '''.format(get_option('prefix'), bindir, datadir, mandir),
    ],
)

run_target(
    'uninstall-symlinks',
    command: [
        'bash',
        '-euc', '''
            prefix="@0@"
            bindir="@1@"
            datadir="@2@"
            mandir="@3@"
            for p in \
                "$bindir/bind9-stats" \
                "$bindir/accesslog" \
                "$bindir/commons.py" \
                "$bindir/accesslog_parse.py" \
                "$bindir/accesslog_archive.py" \
                "$bindir/accesslog_stats.py" \
                "$bindir/VERSION" \
                "$mandir/man1/bind9-stats.1" \
                "$mandir/man1/accesslog.1" \
                "$datadir/bash-completion/completions/bind9-stats" \
                "$datadir/bash-completion/completions/accesslog"
            do
                if [ -L "$p" ]; then
                    sudo rm -f "$p"
                    printf "Removed %s\n" "$p"
                else
                    printf "Skipped (not a symlink): %s\n" "$p"
                fi
            done
        '''.format(get_option('prefix'), bindir, datadir, mandir),
    ],
)
