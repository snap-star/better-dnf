# Better DNF

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.9+](https://img.shields.io/badge/python-3.9+-blue.svg)](https://www.python.org/downloads/)
[![Fedora](https://img.shields.io/badge/Fedora-43+-294172.svg)](https://getfedora.org/)
[![Version](https://img.shields.io/badge/version-1.2.3-blue.svg)](https://github.com/snap-star/better-dnf)

A smarter DNF update tool that categorizes updates and lets you choose what to install safely. Perfect for old hardware where blind `sudo dnf upgrade` might cause driver crashes, black screens, or system instability.

## 📚 Documentation

The full docs live in [`docs/`](docs/) (an [MkDocs](https://www.mkdocs.org/) site) — this README is the landing page:

| Page | Contents |
|------|----------|
| [User Guide](docs/user-guide.md) | The `analyze` workflow, update strategies, custom selection, snapshots, rollback, safety model, troubleshooting |
| [Command Reference](docs/command-reference.md) | Every command with all options and examples (verified against the CLI) |
| [Index](docs/index.md) | Overview, installation, quick start |

Serve it locally with `mkdocs serve` (or `make docs`).

## 🎯 Why Better DNF?

When you run `sudo dnf upgrade` on an old device, you risk:

| Risk | Consequence |
|------|-------------|
| 🔧 **Driver crashes** | Black screens, freezes, display issues |
| 🐧 **Kernel updates** | Breaking compatibility with legacy hardware |
| 🔒 **Security + Features mixed** | No way to separate critical fixes from experiments |
| ❓ **No visibility** | Can't tell which updates are critical vs. optional |

**Better DNF** solves this by:

1. **Categorizing updates** by type (security, kernel, drivers, etc.)
2. **Analyzing importance** using changelogs and CVE databases
3. **Selective updates** - Choose exactly what to install
4. **Snapshot protection** - Btrfs snapshots for safe rollback
5. **No blind upgrades** - Prevents accidental system-breaking updates

## Features

### Smart Categorization

Updates are automatically grouped by type for easy decision-making:

| Category | Icon | Description |
|----------|------|-------------|
| Security | 🔒 | Critical vulnerability patches (CVE fixes) |
| Kernel | 🐧 | Linux kernel and related packages |
| Driver | 🔧 | Hardware drivers (NVIDIA, Mesa, etc.) |
| System | ⚙️ | Core system components (systemd, glibc) |
| Official | 📦 | Standard Fedora repository packages |
| User Apps | 📱 | User-installed applications |
| Other | ❓ | Miscellaneous packages |

### Importance Analysis

Analyzes changelogs and CVEs to determine update priority:

| Level | Icon | When to Install |
|-------|------|-----------------|
| Critical | 🔴 | Immediately (active exploits, vulnerabilities) |
| High | 🟠 | Soon (crash fixes, stability improvements) |
| Medium | 🟡 | Recommended (bug fixes, improvements) |
| Low | 🟢 | Optional (cosmetic changes, minor fixes) |

### Interactive Selection with Navigation

Just run **`better-dnf`** with no arguments to open the main menu (Analyze / List / Security / Snapshots / History / Version / Upgrade) — no command to memorize. `better-dnf --version` prints the version, and `--install-completion` adds shell completion. The COPR package also ships a **"Better DNF" desktop launcher**, so the menu is one click away from your application grid.

Full navigation support for easy menu traversal:

```
Strategy Menu
├── 🔒 Security Updates Only
├── 🐧 Kernel & Drivers Only
├── 📦 Official Fedora Packages Only
├── 📱 User Applications Only
├── 🎯 Custom Selection ──────────► Category Selection
├── ✅ Update All                      ├── 📋 Security (10)
└── ❌ Cancel                          ├── 📋 Kernel (5)
                                       ├── 📋 Drivers (8)
                                       ├── ⬅️ Back to Strategy Menu
                                       └── ❌ Cancel
```

- ⬅️ **Back** - Return to previous menu
- ❌ **Cancel** - Exit without changes
- **Pre-selected** - Critical and High importance updates
- **Package preview** - See what will be installed before confirming

### Safe Updates with Snapshots

Complete pre/post snapshot protection:

| Snapshot Type | Created When | Purpose |
|---------------|--------------|---------|
| `pre` | Before update | System state before changes |
| `post` | After update | System state after changes |
| `single` | Manual/Timeline | Standalone backup |

- 🔄 **Pre/Post pairs** - Complete before/after comparison; post snapshots are linked to their pre via `--pre-number`
- 🔙 **One-click rollback** - Restore if something breaks
- 🔗 **Snapper integration** - Works with existing snapper setups
- 🧩 **Manual completion** - `better-dnf snapshot create post` pairs with the latest pre snapshot if one is missing

## 🚀 Installation

### Option 1: Fedora COPR (Recommended)

```bash
# Enable the repository
sudo dnf copr enable snap-star/better-dnf

# Install better-dnf (installs the command; the library package
# python3-better-dnf is pulled in automatically as a dependency)
sudo dnf install better-dnf
```

> Builds before 1.2.3 had a packaging bug: the `better-dnf` RPM contained no files, so you had to install `python3-better-dnf` directly. That is fixed — `sudo dnf install better-dnf` now gives you the `better-dnf` command (and a desktop launcher) on its own. If an old empty `better-dnf` package is installed, `sudo dnf upgrade better-dnf` replaces it.

### Option 2: From Source

```bash
# Clone the repository
git clone https://github.com/snap-star/better-dnf.git
cd better-dnf

# Install in development mode (editable)
pip install -e .

# Or install globally
pip install .
```

### Quick Install

```bash
# One-liner install
git clone https://github.com/snap-star/better-dnf.git && cd better-dnf && pip install -e .
```

### Dependencies

Automatically installed with pip:

| Package | Purpose |
|---------|---------|
| `typer` | CLI framework with rich help text |
| `rich` | Beautiful terminal output and tables |
| `questionary` | Interactive prompts and menus |
| `packaging` | Version parsing and comparison |

### System Requirements

- **OS**: Fedora 43 or later (COPR packages; older releases may still work when run from source)
- **Python**: 3.9 or later
- **Optional**: `snapper` for advanced snapshot management
- **Optional**: `btrfs` for native snapshot support

## Usage

### Main Command: `analyze`

The primary command for safely updating your system:

```bash
# Interactive mode - full menu navigation
better-dnf analyze

# Skip snapshot creation (faster)
better-dnf analyze --no-snapshot

# Direct strategy (skip interactive menu)
better-dnf analyze --strategy security
better-dnf analyze --strategy kernel_drivers
better-dnf analyze --strategy user_apps
better-dnf analyze --strategy official
better-dnf analyze --strategy custom
better-dnf analyze --strategy all
```

### List Updates

```bash
# List all updates grouped by category
better-dnf list-updates

# Filter by category
better-dnf list-updates --category security
better-dnf list-updates --category kernel
better-dnf list-updates --category driver
better-dnf list-updates --category user_app

# Filter by importance
better-dnf list-updates --importance critical
better-dnf list-updates --importance high

# Combine filters
better-dnf list-updates --category security --importance critical
```

### Security Updates

```bash
# List security updates
better-dnf security

# List and apply security updates
better-dnf security --apply
```

### Snapshot Management

```bash
# Create a new 'pre' snapshot (default)
better-dnf snapshot create

# Create a 'post' snapshot (pairs with the latest pre snapshot)
better-dnf snapshot create post

# Pair with a specific pre snapshot
better-dnf snapshot create post --pre-number 307

# Create a standalone snapshot
better-dnf snapshot create single

# Create with a custom description
better-dnf snapshot create post --description "after kernel update"

# List all snapshots
better-dnf snapshot list

# Rollback to a specific snapshot
better-dnf snapshot rollback <snapshot-id>

# Delete a specific snapshot
better-dnf snapshot delete <snapshot-id>

# Bulk delete several snapshots at once (one confirmation)
better-dnf snapshot delete 290 291 292

# Interactive bulk delete: pick snapshots from a checkbox list
better-dnf snapshot delete

# Interactive snapshot menu (create / list / rollback / delete)
better-dnf snapshot
```

Deleting several snapshots at once runs a single snapper call; pre/post pairs are removed together and de-duplicated, and every snapshot that could not be deleted is reported by ID. Long package lists in the interactive menus also support type-to-filter search, so hundreds of updates stay reachable on small terminals.

Only the latest 30 better-dnf snapshots are kept: when a new snapshot is created, older better-dnf snapshots are deleted automatically, so they never pile up if you forget to clean up. Snapper timeline snapshots and snapshots you create by hand are never removed automatically.

Better-dnf automatically creates the `post` snapshot after a successful update, linked to the `pre` snapshot it was paired with (snapper requires `--pre-number` for post snapshots). If an update fails or the post snapshot is missing, you can complete the pair manually with `better-dnf snapshot create post`.

Before pairing, better-dnf verifies the pre snapshot exists, is type `pre`, and isn't already paired — so you get a clear message instead of snapper's cryptic "Illegal snapshot" error. If snapper still refuses the pair, a standalone `single` snapshot is created as a fallback so a backup always exists.

### Update History

```bash
# Show last 5 transactions (default)
better-dnf history

# Show more history
better-dnf history --limit 10
better-dnf history --limit 20
```

### Version Info

```bash
# Show version
better-dnf version
```

### Upgrade

```bash
# Check for a newer better-dnf release and install it from COPR
better-dnf upgrade
```

## Navigation Guide

Running `better-dnf` with **no arguments** opens the main menu:

```
? Better DNF — what would you like to do?
  🔍 Analyze Updates (interactive)
  📋 List Available Updates
  🔒 Security Updates
  📸 Snapshots (create / list / rollback / delete)
  📜 Update History
  ℹ️  Version
  ⬆️  Upgrade better-dnf (from COPR)
  ❌ Quit
```

`better-dnf snapshot` with no action likewise opens the snapshot menu. With no terminal attached (scripts, pipes), bare `better-dnf` prints the help text instead of a menu, and interactive prompts treat a closed input stream as "cancel" rather than crashing.

When using interactive mode, you can navigate through menus:

| Key | Action |
|-----|--------|
| `↑` `↓` | Move between options |
| `Space` | Toggle selection (checkbox mode) |
| `Enter` | Confirm selection |
| `Esc` | Cancel and exit |

### Menu Flow

```
better-dnf analyze
    │
    ▼
┌─────────────────────────────────────┐
│  How would you like to select?      │
│  ├── 🔒 Security Updates Only       │
│  ├── 🐧 Kernel & Drivers Only       │
│  ├── 📦 Official Fedora Packages    │
│  ├── 📱 User Applications Only      │
│  ├── 🎯 Custom Selection ───────────┼──► ┌──────────────────────┐
│  ├── ✅ Update All                  │    │  Select Category      │
│  └── ❌ Cancel                      │    │  ├── 📋 Security (10) │
└─────────────────────────────────────┘    │  ├── 📋 Kernel (5)    │
                                           │  ├── ⬅️ Back          │
                                           │  └── ❌ Cancel        │
                                           └──────────────────────┘
```

## 🛡️ Safety Features

### 🔐 Sudo & Permissions

| Operation | Sudo Required | Description |
|-----------|---------------|-------------|
| `better-dnf analyze` | ❌ | Analyze updates (read-only) |
| `better-dnf list-updates` | ❌ | List available updates |
| `better-dnf security` | ❌ | Show security updates |
| `better-dnf snapshot list` | ✅ | List system snapshots |
| `better-dnf snapshot create` | ✅ | Create new snapshot (pre/post/single) |
| `better-dnf snapshot rollback` | ✅ | Rollback system state |
| `better-dnf snapshot delete` | ✅ | Delete a snapshot |
| `better-dnf history` | ✅ | View update history |

When sudo is needed, your system will prompt for your password.

Sudo handling is built to work without a terminal: credentials are checked with `sudo -n -v` (runs nothing, so commands are never double-executed as "probes"), and when a password is required it's collected via a masked prompt and fed through `sudo -S`. During updates the `dnf` child runs in its own process group but **keeps the controlling terminal**, so Fedora's default `tty_tickets` credential cache stays visible — eliminating the old "a terminal is required to read the password" failure.

### ⚠️ Risk Assessment

The tool automatically assesses the risk of applying updates:

```
⚠️  Risk Assessment
─────────────────────────────────────────
Risk Level: HIGH

Risk Factors:
• 18 critical updates
• 9 kernel updates
• 12 driver updates

Recommendation: Consider creating a snapshot and updating in batches
─────────────────────────────────────────
```

### Update Strategies

| Strategy | Command | Description | Best For |
|----------|---------|-------------|----------|
| Security | `-s security` | Only security patches | Servers, critical systems |
| Kernel/Drivers | `-s kernel_drivers` | Kernel + driver updates | Hardware stability |
| Official | `-s official` | Official Fedora packages | Standard maintenance |
| User Apps | `-s user_apps` | User-installed apps | Desktop updates |
| Custom | `-s custom` | Manual selection | Full control |
| All | `-s all` | Everything | Complete update |

### 🔄 Rollback Support

If an update causes issues, you have two options:

**Option 1: Btrfs Snapshot (Recommended)**
```bash
# List available snapshots
better-dnf snapshot list

# Rollback to a specific snapshot
better-dnf snapshot rollback <snapshot-id>
```

**Option 2: DNF History**
```bash
# List recent transactions
better-dnf history

# Undo a specific transaction
sudo dnf history undo <transaction-id>
```

### 🛡️ Safety Guarantees

| Feature | Status | Description |
|---------|--------|-------------|
| No auto-apply | ✅ | Updates require explicit confirmation |
| Pre-update snapshot | ✅ | Creates snapshot before changes |
| Post-update snapshot | ✅ | Creates snapshot after success, paired with the pre snapshot |
| Manual post snapshot | ✅ | `better-dnf snapshot create post` completes a missing pair |
| Package preview | ✅ | See what will be installed |
| Navigation support | ✅ | Back/Cancel in all menus |
| Read-only analysis | ✅ | Analysis commands don't modify system |

## ⚙️ Configuration

Create a configuration file at `~/.config/better-dnf/config.yaml`:

```yaml
# Default update strategy
# Options: security, kernel_drivers, official, user_apps, custom, all
default_strategy: custom

# Categories to always include
always_include:
  - security
  - kernel

# Categories to always exclude
always_exclude: []

# Create snapshots by default
create_snapshot: true

# Show detailed output
verbose: false

# Importance thresholds
# Options: critical, high, medium, low
importance_threshold: medium
```

## Examples

### Example: Safe Update on Old Hardware

```bash
$ better-dnf analyze

╭──────────────────────────────────────────── Starting Analysis ─────────────────────────────────────────────╮
│ 🔍 Better DNF                                                                                             │
│ Analyzing available updates...                                                                              │
╰─────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

📊 Update Summary
          📋 Update Summary           
╭──────────────┬───────┬────────────╮
│ Category     │ Count │   Status   │
├──────────────┼───────┼────────────┤
│ 🐧 Kernel    │     9 │ ⚠  Review  │
│ 🔧 Drivers   │    12 │ ⚠  Review  │
│ ⚙  System   │    33 │  ✅ Safe   │
│ 📱 User Apps │    25 │  ✅ Safe   │
│ 📦 Official  │   300 │  ✅ Safe   │
╰──────────────┴───────┴────────────╯

Update Importance:
  🔴 Critical: 18
  🟠 High: 28
  🟡 Medium: 309

╭──────────────────────────────────────────── Risk Assessment ──────────────────────────────────────────────╮
│ Risk Level: HIGH                                                                                          │
│ Consider creating a snapshot and updating in batches                                                      │
╰─────────────────────────────────────────────────────────────────────────────────────────────────────────────╯

? How would you like to select updates?
❯ 🔒 Security Updates Only
  🐧 Kernel & Drivers Only
  📦 Official Fedora Packages Only
  📱 User Applications Only
  🎯 Custom Selection
  ✅ Update All
  ❌ Cancel
```

### Package Preview Before Confirmation

```
📦 Packages to be Updated
╭──────────────────────┬─────────────────┬─────────────────┬─────────────┬──────────╮
│ Package              │ Current Version │ New Version     │ Importance  │ Category │
├──────────────────────┼─────────────────┼─────────────────┼─────────────┼──────────┤
│ kernel               │ 6.14.10         │ 6.14.11         │ 🔴 Critical │ 🐧 Kernel │
│ nvidia-modprobe      │ 580.173.02      │ 580.173.02      │ 🔴 Critical │ 🔧 Drivers│
│ abrt                 │ 2.17.8          │ 2.17.9          │ 🔴 Critical │ 📦 Official│
│ firefox              │ 153.0.1         │ 153.0.2         │ 🟠 High     │ 📱 User Apps│
╰──────────────────────┴─────────────────┴─────────────────┴─────────────┴──────────╯

? Ready to update 21 packages? (y/N)
```

## 🧪 Testing

Better DNF ships with a comprehensive test suite (**290 tests**, all passing) covering every module and CLI command.

### Test Coverage by Module

| Test File | Tests | Covers |
|-----------|-------|--------|
| `test_cli.py` | 75 | All CLI commands: analyze flow, list-updates, security, snapshot (incl. bulk/interactive delete), history, version, upgrade, main menu |
| `test_snapshot.py` | 68 | Snapshot create/list/rollback/delete incl. bulk delete, pre/post pairing + validation, standalone fallback, snapper & btrfs backends, parsing |
| `test_selector.py` | 31 | Interactive menus: strategy selection, back/cancel navigation, EOF-as-cancel, large-list search filter, confirmation |
| `test_updater.py` | 16 | apply_updates flow: sudo password feed, Ctrl+C, timeout, snapshots, controlling-terminal regression |
| `test_sudo.py` | 15 | Sudo credential handling: cached creds, retry, cancel, NOPASSWD, no side-effect probing |
| `test_analyzer.py` | 15 | Importance analysis, categorization, risk assessment |
| `test_parser.py` | 64 | DNF output parsing, categorization, command helpers, enrichment pipeline |

### Key Test Coverage Highlights

- 🧭 **Navigation** - Back/cancel options and menu looping in all interactive flows
- 🔑 **Sudo without terminal** - Masked password prompt, `sudo -S` stdin feed, 3-attempt retry, NOPASSWD awareness, commands never run as probes, update child keeps the controlling terminal (Fedora `tty_tickets` cache works)
- ⚡ **Ctrl+C safety** - Graceful process-group termination during updates
- 📊 **CLI flows** - Every command tested end-to-end via `typer.testing.CliRunner`
- 🧱 **Snapshot parsing** - CSV, pipe, and btrfs output formats
- 📦 **Parser at 100%** - Full command-helper, categorization, and enrichment-pipeline coverage

### Running Tests

```bash
# Install dev dependencies
pip install -e ".[dev]"

# Run the full test suite
pytest

# Run a single module's tests
pytest tests/test_sudo.py
pytest tests/test_cli.py

# Run a single test
pytest tests/test_updater.py::TestApplyUpdatesInterrupts::test_keyboard_interrupt_kills_process_group

# Show collected tests without running
pytest --collect-only
```

All tests mock subprocess/interactive prompts, so no root access or live package repositories are needed.

> 💡 `make test` and `make test-cov` run pytest with `PYTHONPATH=src`, so they always test the source tree — even if a stale copy of `better-dnf` happens to be pip-installed in site-packages.

### 📈 Coverage Reporting

The project uses [`pytest-cov`](https://pytest-cov.readthedocs.io/) to measure line coverage module-by-module. The `[tool.coverage]` settings live in `pyproject.toml`.

```bash
# Terminal report only (shows each module's % + missing lines, enforces the fail_under gate)
pytest --cov=better_dnf

# Terminal + HTML + XML reports (recommended)
make test-cov

# Terminal report with missing lines
pytest tests/ --cov=better_dnf --cov-report=term-missing
```

Reports generated by `make test-cov`:

| File/Dir | Description |
|----------|-------------|
| terminal output | Per-module line coverage, sorted weakest-first, with missing line numbers |
| `htmlcov/index.html` | Interactive browsable report (open in a browser) |
| `coverage.xml` | Machine-readable report used by CI / Codecov |

#### Module Coverage (baseline at 1.2.1)

| Module | Coverage | Notes |
|--------|----------|-------|
| `__init__.py` | 100% | |
| `parser.py` | 100% | DNF output parsing, categorization, enrichment pipeline |
| `snapshot.py` | 90% | Snapper + btrfs backends, pre/post pairing + validation, header-based parsing |
| `models.py` | 89% | Data models |
| `sudo.py` | 86% | Credential handling, retry, NOPASSWD, side-effect-free probing |
| `install.py` | 82% | Install-method detection (DNF vs pip) |
| `cli.py` | 81% | CLI commands and flows |
| `analyzer.py` | 79% | Importance & risk analysis |
| `updater.py` | 72% | Update application, interrupts, snapshots |
| `selector.py` | 61% | Interactive menus |
| **Total** | **83%** | `fail_under` gate: 80% |

> 💡 The `fail_under = 80` gate in `pyproject.toml` makes the test command exit non-zero if coverage drops below 80% — this protects the suite in CI. Raise it as coverage improves.

## 🤝 Contributing

Contributions are welcome! Please see [CONTRIBUTING.md](CONTRIBUTING.md) for guidelines.

### Development Setup

```bash
# Clone the repo
git clone https://github.com/snap-star/better-dnf.git
cd better-dnf

# Create virtual environment
python -m venv venv
source venv/bin/activate

# Install in development mode (with test dependencies)
pip install -e ".[dev]"

# Run tests
pytest

# Run linter
ruff check .

# Format code
black .
```

### Project Structure

```
better-dnf/
├── .github/
│   └── workflows/
│       ├── ci.yml           # Lint + test matrix (3.9–3.13) + wheel build
│       ├── copr-build.yml   # COPR auto-build (SCM from GitHub tag)
│       ├── docs.yml         # Build & deploy docs to GitHub Pages
│       └── release.yml      # Release automation (version-consistency checked)
├── better-dnf.desktop       # Desktop launcher (opened by the main menu)
├── src/
│   └── better_dnf/
│       ├── __init__.py      # Package initialization
│       ├── cli.py           # Main CLI commands
│       ├── analyzer.py      # Update analysis logic
│       ├── selector.py      # Interactive selection
│       ├── parser.py        # DNF output parsing
│       ├── updater.py       # Update application
│       ├── snapshot.py      # Snapshot management
│       ├── sudo.py          # Sudo credential handling
│       ├── install.py       # Install-method detection (DNF vs pip)
│       └── models.py        # Data models
├── tests/
│   ├── test_analyzer.py     # 15 tests
│   ├── test_cli.py          # 75 tests
│   ├── test_parser.py       # 64 tests
│   ├── test_selector.py     # 31 tests
│   ├── test_snapshot.py     # 68 tests
│   ├── test_sudo.py         # 15 tests
│   └── test_updater.py      # 16 tests
├── better-dnf.spec          # RPM spec file
├── CHANGELOG.md             # Version history
├── CONTRIBUTING.md          # Contribution guidelines
├── Makefile                 # Dev commands (test/lint/format/check)
├── PUBLISHING.md            # Publishing guide
├── README.md
├── LICENSE
├── pyproject.toml
├── scripts/                 # COPR / SRPM / setup helper scripts
├── docs/                    # MkDocs documentation site
│   ├── index.md             #   Overview, install, quick start
│   ├── user-guide.md        #   Workflows, snapshots, troubleshooting
│   └── command-reference.md #   Every command + option
└── mkdocs.yml               # Docs site config (nav, theme)
```


## 📞 Support

| Channel | Link |
|---------|------|
| 🐛 Issues | [GitHub Issues](https://github.com/snap-star/better-dnf/issues) |
| 💬 Discussions | [GitHub Discussions](https://github.com/snap-star/better-dnf/discussions) |

---

**Made with ❤️ for the Fedora community** | [GitHub](https://github.com/snap-star/better-dnf)