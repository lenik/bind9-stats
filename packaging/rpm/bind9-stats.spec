# Version is injected by packaging/rpm/Makefile via `zfr version`.
# RPM Version cannot contain '-'; use `zfr version -r` (hyphens → '_').
# srcversion is the unsanitized Meson/git version and names the tarball.
%{!?version:%global version 0.0.0}
%{!?srcversion:%global srcversion %{version}}

# Script-only package: no native objects / debuginfo.
BuildArch:      noarch
%global debug_package %{nil}

Name:           bind9-stats
Version:        %{version}
Release:        1%{?dist}
Summary:        BIND9 access-log archive and stats tools

License:        AGPL-3.0-or-later
URL:            https://github.com/lenik/bind9-stats
Packager:       Lenik <bind9-stats@bodz.net>
Source0:        %{name}-%{srcversion}.tar.xz

BuildRequires:  meson
BuildRequires:  ninja-build
BuildRequires:  python3
BuildRequires:  gettext
BuildRequires:  asciidoctor

Requires:       python3
Recommends:     zstd

%description
Tools for BIND9 access/query logs: accesslog archives logs by UTC day
and generates a static HTML stats site; bind9-stats remains available as
a small example utility. Includes man pages, bash completion, and
Python unit tests.

%prep
%setup -q -n %{name}-%{srcversion}

%build
meson setup build \
    --prefix=%{_prefix} \
    --bindir=%{_bindir} \
    --datadir=%{_datadir} \
    --mandir=%{_mandir} \
    --sysconfdir=%{_sysconfdir} \
    --localstatedir=%{_localstatedir} \
    --buildtype=plain
meson compile -C build

%install
meson install -C build --destdir=%{buildroot}

%files
%{_bindir}/bind9-stats
%{_bindir}/accesslog
%{_bindir}/commons.py
%{_bindir}/accesslog_parse.py
%{_bindir}/accesslog_archive.py
%{_bindir}/accesslog_stats.py
%{_bindir}/VERSION
%{_datadir}/bash-completion/completions/bind9-stats
%{_datadir}/bash-completion/completions/accesslog
%{_mandir}/man1/bind9-stats.1*
%{_mandir}/man1/accesslog.1*
%{_datadir}/doc/%{name}/
%{_datadir}/locale/*/LC_MESSAGES/bind9-stats.mo

%changelog
* Tue Dec 15 2026 Lenik <bind9-stats@bodz.net>
- Ship accesslog tool; sync %files with Meson installs; noarch script package.
* Thu Aug 20 2026 Lenik <bind9-stats@bodz.net>
- Align spec with debian/control (Meson, AGPL-3.0-or-later).
- Version comes from `zfr version`, the same method meson.build uses.
