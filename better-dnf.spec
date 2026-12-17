Name:           better-dnf
Version:        1.2.3
Release:        1%{?dist}
Summary:        A smarter DNF update tool for Fedora

License:        MIT
URL:            https://github.com/snap-star/better-dnf
Source0:        %{url}/archive/v%{version}/%{name}-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  python3-devel

# The main package owns the executable and desktop entry; the Python
# library lives in the python3- subpackage.  This Requires is essential:
# without it 'dnf install better-dnf' installs an (almost) empty package
# and no better-dnf command appears on the system -- users had to know to
# install python3-better-dnf by hand.
Requires:       python3-%{name} = %{version}-%{release}

# Dynamic BuildRequires: installs the build backend (hatchling), the PEP 517
# frontend (pip/wheel) and -r the runtime dependencies (typer, rich, questionary,
# packaging) needed by %%pyproject_check_import.
%generate_buildrequires
%pyproject_buildrequires -r

%global _description %{expand:
A smarter DNF update tool that categorizes updates and lets you
choose what to install safely. Perfect for old hardware where
blind 'sudo dnf upgrade' might cause driver crashes, black screens,
or system instability.

Features:
- Smart categorization (security, kernel, drivers, etc.)
- Importance analysis using changelogs and CVEs
- Interactive selection with navigation
- Btrfs snapshot protection
- Package preview before confirmation
}

%description %{_description}

%package -n     python3-%{name}
Summary:        %{summary}

%description -n python3-%{name} %{_description}

%prep
%autosetup -n %{name}-%{version}

%build
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files better_dnf
install -Dpm 0644 better-dnf.desktop %{buildroot}%{_datadir}/applications/%{name}.desktop

%check
%pyproject_check_import better_dnf

%files
%{_bindir}/%{name}
%{_datadir}/applications/%{name}.desktop
%license LICENSE
%doc README.md CHANGELOG.md

%files -n python3-%{name} -f %{pyproject_files}

%changelog
* Fri Dec 18 2026 snap-star <rendiyuspramana@gmail.com> - 1.2.3-1
- Fix COPR install: main better-dnf package now Requires python3-better-dnf
  and owns the executable/desktop entry (previously 'dnf install better-dnf'
  installed an empty package with no command)
- Add interactive main menu for bare 'better-dnf' and snapshot bulk delete
- Harden questionary compat patch so menu construction can never crash
- Ship a desktop launcher (Better DNF in the application menu)
- Keep pyproject/__init__/spec versions in sync (1.2.3)

* Sun Nov 22 2026 snap-star <rendiyuspramana@gmail.com> - 1.2.2-1
- update README and command reference for version 1.2.1
- enhance CLI error handling for EOFError
- add compatibility patches for questionary and implement tests for patch functionality

* Sat Nov 21 2026 snap-star <rendiyuspramana@gmail.com> - 1.2.1-1
- Fix 'better-dnf upgrade' to query the real owning RPM (python3-better-dnf) with --refresh
- Detect mixed pip/DNF installs and warn in 'version'/'upgrade'

* Fri Nov 20 2026 snap-star <rendiyuspramana@gmail.com> - 1.2.0-1
- Add 'snapshot delete' action to remove a snapshot (pre/post pairs together)
- Automatically keep only the latest 30 better-dnf snapshots

* Wed Aug 12 2026 snap-star <rendiyuspramana@gmail.com> - 1.1.3-1
- Add 'better-dnf upgrade' command to self-update from COPR

* Wed Aug 12 2026 snap-star <rendiyuspramana@gmail.com> - 1.1.2-1
- Fix snapper rollback: pass --ambit when default subvolume is detected
- Add _get_default_subvolume_id() to detect btrfs subvolume ID for rollback

* Tue Aug 11 2026 snap-star <rendiyuspramana@gmail.com> - 1.1.1-1
- Bump version to 1.1.1
- GitHub Pages documentation site + deployment workflow
- Sudo/tty fixes: keep controlling terminal (tty_tickets), no double-executed probes
- Snapshot post pairing with --pre-number + verification + standalone fallback
- Remove unused --all flag and unused requests/pyyaml dependencies
- Use PEP 517 pyproject macros (%pyproject_wheel/%pyproject_install/%pyproject_save_files)
  instead of legacy %py3_build/%py3_install, fixing the COPR build (the project has no
  setup.py - it is a pure pyproject.toml/hatchling project)
- Generate BuildRequires dynamically with %pyproject_buildrequires -r (buildroots no
  longer ship pip by default, so %pyproject_wheel needs it installed explicitly)

* Tue Aug 11 2026 snap-star <rendiyuspramana@gmail.com> - 1.0.0-1
- First stable release
- Smart categorization of updates
- Importance analysis using changelogs and CVEs
- Interactive selection with back/cancel navigation
- Package preview before confirmation
- Btrfs snapshot protection (pre/post)
- Security updates detection
- User apps categorization
- Updated help documentation
