"""
Main CLI interface for Better DNF.
"""

# NOTE: cli.py intentionally does NOT use `from __future__ import annotations`.
# typer resolves command signatures at runtime via typing.get_type_hints(), so
# these annotations must be eagerly evaluable on Python 3.9 - PEP 604 unions
# (`str | None`) would raise TypeError there, hence Optional[str].
import sys
from typing import List, Optional  # noqa: UP035

import typer
from rich import box
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from .analyzer import UpdateAnalyzer
from .install import dnf_copy, rpm_package, rpm_version
from .models import UpdateCategory, UpdateImportance
from .selector import UpdateSelector
from .snapshot import SnapshotManager
from .updater import UpdateApplier

# Create CLI app
app = typer.Typer(
    name="better-dnf",
    help="""🛡️  Better DNF - A smarter package update tool for Fedora

A safer alternative to 'sudo dnf upgrade' that gives you full control
over which packages to update. Perfect for old hardware where blind
updates might cause black screens, freezes, or driver issues.

✨ KEY FEATURES:
  📊 Smart categorization  - Updates grouped by type (security, kernel, drivers, etc.)
  🔍 Importance analysis   - CVE and changelog-based risk assessment
  🎯 Selective updates     - Choose exactly what to install
  📸 Snapshot protection   - Btrfs snapshots for safe rollback
  🚫 No blind upgrades    - Prevents accidental system-breaking updates

🎯 PERFECT FOR:
  • Old hardware that might break with major updates
  • Systems with custom drivers (NVIDIA, AMD, etc.)
  • Servers that need careful update management
  • Anyone who wants control over their system updates

📋 QUICK START:
  better-dnf analyze              # Interactive update analysis
  better-dnf security             # Show security updates
  better-dnf list-updates         # List all available updates
  better-dnf                    # Interactive main menu (no command needed)
  better-dnf snapshot list        # View system snapshots

🔗 MORE INFO:
  GitHub: https://github.com/snap-star/better-dnf""",
    add_completion=True,
)

console = Console()


def _is_interactive() -> bool:
    """True when both stdin and stdout are terminals (menus can be shown)."""
    try:
        return bool(sys.stdin.isatty() and sys.stdout.isatty())
    except Exception:  # noqa: BLE001 - odd stdio replacements must not crash the CLI
        return False


def _ask_confirm(message: str, default: bool = False) -> bool:
    """Yes/no prompt where a closed input stream (EOF) means "no"."""
    from questionary import confirm

    try:
        return bool(confirm(message, default=default).ask())
    except (EOFError, KeyboardInterrupt):
        return False


def _prompt_choice(message: str, choices: list) -> Optional[str]:  # noqa: FA100
    """Single-choice menu; EOF/Ctrl+C cancels (returns None)."""
    from questionary import select

    try:
        result: Optional[str] = select(  # noqa: FA100
            message, choices=choices, use_arrow_keys=True
        ).ask()
        return result
    except (EOFError, KeyboardInterrupt):
        return None


def _prompt_multi_choice(message: str, choices: list) -> Optional[list]:  # noqa: FA100
    """Multi-choice (checkbox) menu; EOF/Ctrl+C cancels (returns None)."""
    from questionary import checkbox

    try:
        picked: Optional[list] = checkbox(message, choices=choices).ask()  # noqa: FA100
        return picked
    except (EOFError, KeyboardInterrupt):
        return None


def _snapshot_choice_label(snap: dict) -> str:
    """Short 'id · date · type · description' label for snapshot pickers."""
    parts = [f"#{snap.get('id', snap.get('name', ''))}"]
    for key in ("type", "date", "description"):
        value = str(snap.get(key, "")).strip()
        if value:
            parts.append(value)
    return " · ".join(parts)


def _snapshot_choices() -> list:
    """questionary choices for every listable snapshot (skips unusable rows)."""
    import questionary

    choices = []
    for snap in SnapshotManager.list_snapshots():
        value = str(snap.get("id") or snap.get("name") or "")
        if value:
            choices.append(
                questionary.Choice(title=_snapshot_choice_label(snap), value=value)
            )
    return choices


def _pick_snapshot_id(single: bool = True) -> Optional[str]:  # noqa: FA100
    """Pick one snapshot interactively (rollback without an ID argument)."""
    choices = _snapshot_choices()
    if not choices:
        console.print("[dim]No snapshots found.[/dim]")
        return None
    return _prompt_choice("Which snapshot do you want to roll back to?", choices)


def _pick_snapshot_ids() -> Optional[list]:  # noqa: FA100
    """Pick one or more snapshots interactively (bulk delete without IDs)."""
    choices = _snapshot_choices()
    if not choices:
        console.print("[dim]No snapshots found.[/dim]")
        return None
    picked = _prompt_multi_choice(
        "Select snapshot(s) to delete (space toggles, a=all, enter confirms):",
        choices,
    )
    if picked is None:
        return None
    return [str(p) for p in picked]


def _run_main_menu() -> None:
    """Interactive top-level menu for a bare ``better-dnf`` invocation."""
    while True:
        action = UpdateSelector.select_main_action()
        if action is None or action == "quit":
            console.print("[yellow]Operation cancelled by user.[/yellow]")
            return
        try:
            if action == "analyze":
                analyze(no_snapshot=False, strategy=None)
            elif action == "list":
                list_updates(category=None, importance=None)
            elif action == "security":
                security(apply=False)
            elif action == "snapshot":
                snapshot(
                    action=None,
                    snapshot_ids=[],
                    snapshot_type=None,
                    pre_number=None,
                    description=None,
                    yes=False,
                )
            elif action == "history":
                history(limit=5)
            elif action == "version":
                version()
            elif action == "upgrade":
                upgrade()
            else:
                console.print(f"[red]Unknown action: {action}[/red]")
                return
        except typer.Exit:
            # The command already reported why it exited; show the menu again.
            continue
        except KeyboardInterrupt:
            console.print("\n[yellow]Operation cancelled by user.[/yellow]")
            return


@app.callback(invoke_without_command=True)
def main(
    ctx: typer.Context,
    show_version: bool = typer.Option(
        False,
        "--version",
        "-V",
        help="Show the better-dnf version and exit",
    ),
) -> None:
    """Better DNF entry point: bare invocation opens the main menu."""
    if show_version:
        from . import __version__

        console.print(f"[bold cyan]Better DNF[/bold cyan] v{__version__}")
        raise typer.Exit()

    if ctx.invoked_subcommand is not None:
        return

    if _is_interactive():
        _run_main_menu()
        return

    # No terminal to show a menu in (pipe, script, CI): show help instead of
    # crashing inside prompt_toolkit with an EOFError traceback.
    try:
        console.print(ctx.get_help())
    except Exception:  # noqa: BLE001 - fall back to a short hint
        console.print(
            "Run 'better-dnf --help' for usage, or run better-dnf in an "
            "interactive terminal to open the main menu."
        )


@app.command()
def analyze(
    no_snapshot: bool = typer.Option(
        False,
        "--no-snapshot",
        "-n",
        help="Skip creating a snapshot before updates",
    ),
    strategy: Optional[str] = typer.Option(  # noqa: FA100
        None,
        "--strategy",
        "-s",
        help="""🎯 Update strategy (skip interactive menu).

STRATEGIES:
  security     Only security patches (recommended for servers)
  kernel_drivers Kernel and driver updates (review carefully)
  official     Official Fedora repository packages only
  user_apps    User-installed applications only
  custom       Manual selection with category browsing
  all          Update everything (⚠️  not for old hardware)

💡 RECOMMENDATIONS:
  • Start with 'security' for critical fixes
  • Use 'user_apps' for application updates
  • Avoid 'all' on systems with custom drivers
  • Use 'custom' for fine-grained control

Example: better-dnf analyze -s security""",
    ),
) -> None:
    """
    🔍 Analyze available updates and help you choose what to install.

    This is the main command for safely updating your system.
    It provides a complete analysis workflow:

    📋 WORKFLOW:
    1. Fetch available updates from DNF repositories
    2. Categorize by type (security, kernel, drivers, system, apps)
    3. Analyze importance using changelogs and CVE databases
    4. Display risk assessment with recommendations
    5. Let you select packages interactively with preview
    6. Create pre/post snapshots for safe rollback
    7. Apply updates with progress tracking

    🎯 UPDATE STRATEGIES:
    ─────────────────────────────────────────────────
    security       Only security patches (critical for servers)
    kernel_drivers Kernel and driver updates (review carefully)
    official       Official Fedora repository packages only
    user_apps      User-installed applications only
    custom         Manual selection with category browsing
    all            Update everything (not recommended for old HW)
    ─────────────────────────────────────────────────

    📸 SNAPSHOT PROTECTION:
    By default, creates btrfs snapshots before/after updates.
    If something breaks, rollback with: better-dnf snapshot rollback <id>

    💡 TIPS:
    • Start with 'security' strategy for critical updates
    • Use 'custom' to cherry-pick specific packages
    • Add '-n' to skip snapshot creation (faster)
    • For old hardware, avoid 'kernel_drivers' unless needed

    Examples:
      better-dnf analyze                    # Interactive mode
      better-dnf analyze -s security        # Security updates only
      better-dnf analyze -s kernel_drivers  # Kernel & drivers only
      better-dnf analyze -s user_apps       # User apps only
      better-dnf analyze -n                 # Skip snapshot creation
      better-dnf analyze -s custom          # Custom selection
    """
    try:
        console.print(
            Panel(
                "[bold cyan]🔍 Better DNF[/bold cyan]\n"
                "[dim]Analyzing available updates...[/dim]",
                title="Starting Analysis",
                border_style="cyan",
            )
        )

        # Initialize analyzer
        analyzer = UpdateAnalyzer()

        # Analyze updates (fast mode - skip download sizes initially)
        with console.status("[bold green]Fetching updates...[/bold green]"):
            packages = analyzer.analyze_updates(fetch_sizes=False)

        if not packages:
            console.print(
                "[yellow]No updates available. Your system is up to date![/yellow]"
            )
            return

        # Display summary
        console.print("\n[bold cyan]📊 Update Summary[/bold cyan]")
        UpdateSelector.display_update_summary(packages)

        # Get risk assessment
        risk = analyzer.get_risk_assessment()

        # Display risk assessment
        risk_color = {
            "low": "green",
            "medium": "yellow",
            "high": "red",
        }.get(risk["risk_level"], "white")

        console.print(
            Panel(
                f"[{risk_color}]Risk Level: {risk['risk_level'].upper()}[/{risk_color}]\n"
                f"[dim]{risk['recommendation']}[/dim]\n\n"
                f"[bold]Risk Factors:[/bold]\n"
                + "\n".join(f"• {factor}" for factor in risk["risk_factors"]),
                title="⚠️  Risk Assessment",
                border_style=risk_color,
            )
        )

        # Select update strategy with loop for back navigation
        selected_packages = None
        selected_strategy: str | None = None

        # If strategy is provided via CLI flag, don't loop back to interactive menu
        if strategy:
            selected_strategy = strategy
            if selected_strategy == "custom":
                result = UpdateSelector.interactive_select_by_category(packages)
                if result is None:
                    console.print("[yellow]Operation cancelled by user.[/yellow]")
                    return
                selected_packages = result
            elif selected_strategy == "all":
                selected_packages = packages
            elif selected_strategy == "security":
                selected_packages = analyzer.get_security_updates()
            elif selected_strategy == "kernel_drivers":
                selected_packages = (
                    analyzer.get_kernel_updates() + analyzer.get_driver_updates()
                )
            elif selected_strategy == "official":
                selected_packages = analyzer.get_packages_by_category(
                    UpdateCategory.OFFICIAL
                )
            elif selected_strategy == "user_apps":
                selected_packages = analyzer.get_packages_by_category(
                    UpdateCategory.USER_APP
                )
            else:
                console.print(f"[red]Unknown strategy: {selected_strategy}[/red]")
                return
        else:
            # Interactive mode - allow looping back
            while selected_packages is None:
                selected_strategy = UpdateSelector.select_update_strategy()

                if selected_strategy is None or selected_strategy == "cancel":
                    console.print("[yellow]Operation cancelled by user.[/yellow]")
                    return

                # Filter packages based on strategy
                if selected_strategy == "all":
                    selected_packages = packages
                elif selected_strategy == "security":
                    selected_packages = analyzer.get_security_updates()
                elif selected_strategy == "kernel_drivers":
                    selected_packages = (
                        analyzer.get_kernel_updates() + analyzer.get_driver_updates()
                    )
                elif selected_strategy == "official":
                    selected_packages = analyzer.get_packages_by_category(
                        UpdateCategory.OFFICIAL
                    )
                elif selected_strategy == "user_apps":
                    selected_packages = analyzer.get_packages_by_category(
                        UpdateCategory.USER_APP
                    )
                elif selected_strategy == "custom":
                    result = UpdateSelector.interactive_select_by_category(packages)
                    if result is None:
                        # User went back to strategy menu
                        continue
                    selected_packages = result
                else:
                    console.print(f"[red]Unknown strategy: {selected_strategy}[/red]")
                    return

        if not selected_packages:
            console.print("[yellow]No packages selected for update.[/yellow]")
            return

        # Fetch download sizes for selected packages only (lazy loading)
        with console.status("[bold green]Fetching download sizes...[/bold green]"):
            analyzer.fetch_download_sizes(selected_packages)

        # Create update plan
        plan = UpdateSelector.create_update_plan(selected_packages)

        # Confirm update
        if not UpdateSelector.confirm_update(plan):
            console.print("[yellow]Update cancelled by user.[/yellow]")
            return

        # Apply updates
        console.print("\n[bold cyan]🚀 Applying Updates...[/bold cyan]")
        success, message = UpdateApplier.apply_updates(
            plan,
            create_snapshot=not no_snapshot,
        )

        if success:
            console.print(
                Panel(
                    f"[green]✓ {message}[/green]",
                    title="Update Complete",
                    border_style="green",
                )
            )

            # Show rollback info if snapshot was created
            if plan.snapshot_id:
                console.print(
                    f"\n[dim]Snapshot ID: {plan.snapshot_id}[/dim]\n"
                    f"[dim]To rollback: better-dnf snapshot rollback {plan.snapshot_id}[/dim]"
                )
        else:
            console.print(
                Panel(
                    f"[red]✗ {message}[/red]",
                    title="Update Failed",
                    border_style="red",
                )
            )

            # Offer rollback
            from questionary import confirm

            if confirm(
                "Would you like to rollback using the snapshot?", default=False
            ).ask():
                success, rollback_msg = UpdateApplier.rollback_updates(plan)
                if success:
                    console.print(f"[green]✓ {rollback_msg}[/green]")
                else:
                    console.print(f"[red]✗ {rollback_msg}[/red]")

    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user.[/yellow]")
        raise typer.Exit()
    except typer.Exit:
        raise
    except EOFError:
        console.print(
            "[red]Error: interactive input closed (no terminal?). "
            "Re-run this command in an interactive terminal, or skip the "
            "menu with a strategy, e.g. 'better-dnf analyze -s security' "
            "or 'better-dnf analyze -s all'.[/red]"
        )
        raise typer.Exit(1)
    except Exception as e:  # noqa: BLE001 - show any failure as a friendly CLI error
        console.print(f"[red]Error: {e!s}[/red]")
        raise typer.Exit(1)


@app.command("list-updates")
def list_updates(
    category: Optional[str] = typer.Option(  # noqa: FA100
        None,
        "--category",
        "-c",
        help="""📊 Filter by update category.

CATEGORIES:
  security  Security vulnerability patches (CVE fixes)
  kernel    Linux kernel and related packages
  driver    Hardware drivers (NVIDIA, Mesa, etc.)
  system    Core system components (systemd, glibc)
  official  Standard Fedora repository packages
  user_app  User-installed applications
  other     Miscellaneous packages

Example: better-dnf list-updates -c kernel""",
    ),
    importance: Optional[str] = typer.Option(  # noqa: FA100
        None,
        "--importance",
        "-i",
        help="""🎯 Filter by importance level.

LEVELS:
  critical  Must install immediately (active exploits)
  high      Should install soon (crash fixes, stability)
  medium    Recommended (bug fixes, improvements)
  low       Optional (cosmetic, minor fixes)

💡 TIP: Combine with -c for focused updates
Example: better-dnf list-updates -c security -i critical""",
    ),
) -> None:
    """
    📋 List available updates with optional filtering.

    Displays a formatted table of available updates showing:
    • Package name and current/new versions
    • Update category (security, kernel, driver, system, etc.)
    • Importance level (critical, high, medium, low)
    • Risk assessment for each package

    📊 CATEGORIES:
    ─────────────────────────────────────────────────
    security  Security vulnerability patches (CVE fixes)
    kernel    Linux kernel and related packages
    driver    Hardware drivers (NVIDIA, Mesa, etc.)
    system    Core system components (systemd, glibc, etc.)
    official  Standard Fedora repository packages
    user_app  User-installed applications
    other     Miscellaneous packages
    ─────────────────────────────────────────────────

    🎯 IMPORTANCE LEVELS:
    ─────────────────────────────────────────────────
    critical  Must install immediately (active exploits)
    high      Should install soon (crash fixes, stability)
    medium    Recommended (bug fixes, improvements)
    low       Optional (cosmetic, minor fixes)
    ─────────────────────────────────────────────────

    💡 TIPS:
    • Combine filters: -c security -i critical
    • Run without filters to see grouped categories

    Examples:
      better-dnf list-updates                    # Show all updates
      better-dnf list-updates -c kernel          # Kernel updates only
      better-dnf list-updates -c driver          # Driver updates only
      better-dnf list-updates -i critical        # Critical updates only
      better-dnf list-updates -c security -i high # Security + High priority
      better-dnf list-updates -c user_app        # User applications only
    """
    try:
        console.print("[bold cyan]📋 Listing Available Updates[/bold cyan]\n")

        # Initialize analyzer
        analyzer = UpdateAnalyzer()

        # Analyze updates
        with console.status("[bold green]Fetching updates...[/bold green]"):
            packages = analyzer.analyze_updates()

        if not packages:
            console.print("[yellow]No updates available.[/yellow]")
            return

        # Apply filters
        if category:
            try:
                cat_enum = UpdateCategory(category)
                packages = [p for p in packages if p.category == cat_enum]
            except ValueError:
                console.print(f"[red]Invalid category: {category}[/red]")
                return

        if importance:
            try:
                imp_enum = UpdateImportance(importance)
                packages = [p for p in packages if p.importance == imp_enum]
            except ValueError:
                console.print(f"[red]Invalid importance: {importance}[/red]")
                return

        if not packages:
            console.print("[yellow]No updates match the specified filters.[/yellow]")
            return

        # Display packages
        if category:
            try:
                cat_enum = UpdateCategory(category)
                UpdateSelector.display_packages_by_category(packages, cat_enum)
            except ValueError:
                # Display all
                for cat in UpdateCategory:
                    cat_packages = [p for p in packages if p.category == cat]
                    if cat_packages:
                        UpdateSelector.display_packages_by_category(cat_packages, cat)
        else:
            # Group by category
            for cat in UpdateCategory:
                cat_packages = [p for p in packages if p.category == cat]
                if cat_packages:
                    UpdateSelector.display_packages_by_category(cat_packages, cat)

    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user.[/yellow]")
        raise typer.Exit()
    except typer.Exit:
        raise
    except EOFError:
        console.print(
            "[red]Error: interactive input closed (no terminal?). "
            "Re-run this command in an interactive terminal.[/red]"
        )
        raise typer.Exit(1)
    except Exception as e:  # noqa: BLE001 - show any failure as a friendly CLI error
        console.print(f"[red]Error: {e!s}[/red]")
        raise typer.Exit(1)


@app.command()
def security(
    apply: bool = typer.Option(
        False,
        "--apply",
        "-a",
        help="Apply security updates after listing",
    ),
) -> None:
    """
    🔒 Show and optionally apply security updates only.

    Security updates fix known vulnerabilities (CVEs) and should
    be applied promptly to protect your system from exploits.

    🛡️  WHAT ARE SECURITY UPDATES?
    ─────────────────────────────────────────────────
    • Fixes for CVE (Common Vulnerabilities and Exposures)
    • Patches for actively exploited vulnerabilities
    • Critical fixes for authentication, permissions, etc.
    • Kernel security patches
    ─────────────────────────────────────────────────

    📋 WORKFLOW:
    1. Fetch and display all available security updates
    2. Show importance levels (critical, high, medium)
    3. Create snapshot before applying (with -a flag)
    4. Apply updates with confirmation
    5. Create post-update snapshot for rollback

    ⚠️  RECOMMENDATION:
    Apply security updates regularly! Critical vulnerabilities
    can be exploited within hours of disclosure.

    💡 TIPS:
    • Run 'better-dnf security' weekly to check for updates
    • Use '-a' flag to apply immediately after listing
    • Security updates are generally safe to apply
    • Check 'better-dnf history' after applying

    Examples:
      better-dnf security        # List security updates
      better-dnf security -a     # List and apply security updates
    """
    try:
        console.print("[bold red]🔒 Security Updates[/bold red]\n")

        # Initialize analyzer
        analyzer = UpdateAnalyzer()

        # Analyze updates (fast mode - skip download sizes initially)
        with console.status("[bold green]Fetching security updates...[/bold green]"):
            analyzer.analyze_updates(fetch_sizes=False)

        security_packages = analyzer.get_security_updates()

        if not security_packages:
            console.print("[green]No security updates available.[/green]")
            return

        # Display security updates
        UpdateSelector.display_packages_by_category(
            security_packages, UpdateCategory.SECURITY
        )

        if apply:
            # Fetch download sizes for selected packages only
            with console.status("[bold green]Fetching download sizes...[/bold green]"):
                analyzer.fetch_download_sizes(security_packages)

            # Create update plan
            plan = UpdateSelector.create_update_plan(security_packages)

            if UpdateSelector.confirm_update(plan):
                success, message = UpdateApplier.apply_updates(plan)
                if success:
                    console.print(f"[green]✓ {message}[/green]")
                else:
                    console.print(f"[red]✗ {message}[/red]")

    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user.[/yellow]")
        raise typer.Exit()
    except typer.Exit:
        raise
    except EOFError:
        console.print(
            "[red]Error: interactive input closed (no terminal?). "
            "Re-run this command in an interactive terminal.[/red]"
        )
        raise typer.Exit(1)
    except Exception as e:  # noqa: BLE001 - show any failure as a friendly CLI error
        console.print(f"[red]Error: {e!s}[/red]")
        raise typer.Exit(1)


@app.command()
def snapshot(
    action: Optional[str] = typer.Argument(  # noqa: FA100
        None,
        help="""Action to perform (omit in an interactive terminal for a menu):

  create   - Create a new snapshot (default: pre; use 'post' after updates)
  list     - List all available snapshots
  rollback - Rollback to a specific snapshot (requires snapshot-id)
  delete   - Delete one or more snapshots (bulk delete; interactive picker
             when no ID is given)""",
    ),
    snapshot_ids: List[str] = typer.Argument(  # noqa: UP006, B008
        None,
        help="""Snapshot ID(s): exactly one for 'rollback', one or more for
'delete' (e.g. 'snapshot delete 41 42 43'), or the snapshot type for
'create' (pre, post, single). Default type is 'pre'.""",
    ),
    snapshot_type: Optional[str] = typer.Option(  # noqa: FA100
        None,
        "--type",
        "-t",
        help="""Snapshot type for 'create' (overrides positional type).

TYPES:
  pre    BEFORE an update (system state before changes)
  post   AFTER an update (system state after changes)
  single Standalone snapshot (timeline/manual)""",
    ),
    pre_number: Optional[str] = typer.Option(  # noqa: FA100
        None,
        "--pre-number",
        help="""Pre snapshot number to pair a 'post' snapshot with.

Defaults to the most recent 'pre' snapshot. Useful when you want to
complete a specific pre/post pair (e.g. --pre-number 307).

Example: better-dnf snapshot create post --pre-number 307""",
    ),
    description: Optional[str] = typer.Option(  # noqa: FA100
        None,
        "--description",
        "-d",
        help="Optional description for the new snapshot",
    ),
    yes: bool = typer.Option(
        False,
        "--yes",
        "-y",
        help="Skip the confirmation prompt when deleting a snapshot",
    ),
) -> None:
    """
    📸 Manage btrfs snapshots for safe system recovery.

    Snapshots are point-in-time backups of your system that allow
    you to restore to a working state if an update causes problems.

    📸 SNAPSHOT TYPES:
    ─────────────────────────────────────────────────
    pre   Created BEFORE an update (system state before changes)
    post  Created AFTER an update (system state after changes)
    single  Standalone snapshot (created by timeline/manual)
    ─────────────────────────────────────────────────

    🔄 PRE/POST WORKFLOW:
    1. 'pre' snapshot = System state BEFORE update
    2. Apply update
    3. 'post' snapshot = System state AFTER update

    This gives you complete before/after comparison. Better-dnf
    creates the 'post' snapshot automatically after a successful
    update, and 'post' snapshots are linked to their 'pre' pair
    (snapper requires --pre-number for post snapshots).

    💡 COMMON COMMANDS:
    ─────────────────────────────────────────────────
    better-dnf snapshot create              # Create new pre-update snapshot
    better-dnf snapshot create post         # Post-update snapshot (pairs with latest pre)
    better-dnf snapshot create post --pre-number 307   # Pair with a specific pre
    better-dnf snapshot create single       # Standalone snapshot
    better-dnf snapshot create --type post --description "after kernel"
    better-dnf snapshot list                # View all available snapshots
    better-dnf snapshot rollback <id>       # Restore to specific snapshot
    better-dnf snapshot delete <id>         # Delete a specific snapshot
    better-dnf snapshot delete <id> <id>…   # Bulk delete several snapshots
    better-dnf snapshot delete              # Interactive bulk-delete picker
    better-dnf snapshot                     # Interactive snapshot menu
    ─────────────────────────────────────────────────

    🧹 AUTOMATIC CLEANUP:
    Only the latest 30 better-dnf snapshots are kept. After each new
    snapshot is created, older better-dnf snapshots are deleted
    automatically so they never pile up. Snapper timeline snapshots and
    snapshots created by hand are never removed automatically.

    ⚠️  IMPORTANT NOTES:
    • Requires sudo privileges for snapshot operations
    • Rollback will restore entire system state
    • Timeline snapshots are created automatically by snapper
    • Keep important snapshots (like before major updates)

    🔧 SNAPPER vs BETTER-DNF:
    • Better-dnf creates 'pre' snapshots before updates
    • Better-dnf creates 'post' snapshots after successful updates
    • 'single' snapshots are created by snapper timeline/manual

    Examples:
      better-dnf snapshot create                # Create new 'pre' snapshot
      better-dnf snapshot create post           # Create 'post' snapshot
      better-dnf snapshot create post --pre-number 307   # Pair with pre #307
      better-dnf snapshot create -t single      # Create standalone snapshot
      better-dnf snapshot list                  # List all snapshots
      better-dnf snapshot rollback 307          # Rollback to snapshot #307
      better-dnf snapshot delete 307            # Delete snapshot #307
      better-dnf snapshot delete 307 308 309    # Bulk delete several snapshots
      better-dnf snapshot delete                # Pick snapshots to delete (interactive)
    """
    try:
        snapshot_ids = list(snapshot_ids or [])
        snapshot_id = snapshot_ids[0] if snapshot_ids else None

        if action is None:
            if not _is_interactive():
                console.print(
                    "[yellow]No snapshot action given. Available actions: "
                    "create, list, rollback, delete "
                    "(e.g. 'better-dnf snapshot list'). Run in an "
                    "interactive terminal for a menu, or pass an action.[/yellow]"
                )
                return
            chosen = UpdateSelector.select_snapshot_action()
            if chosen is None or chosen == "quit":
                console.print("[yellow]Operation cancelled by user.[/yellow]")
                return
            action = chosen

        if action == "create":
            if len(snapshot_ids) > 1:
                console.print(
                    "[red]'create' takes at most one snapshot type "
                    "(pre, post, single).[/red]"
                )
                return
            # Resolve the snapshot type: --type flag wins, then the
            # positional (snapshot_id), then the default 'pre'.
            if snapshot_type is not None:
                snap_type = snapshot_type
            elif snapshot_id in ("pre", "post", "single"):
                snap_type = snapshot_id
            elif snapshot_id is not None:
                snap_type = snapshot_id  # e.g. 'snapshot create bogus' -> error below
            else:
                snap_type = "pre"

            if snap_type not in ("pre", "post", "single"):
                console.print(f"[red]Invalid snapshot type: {snap_type}[/red]")
                console.print("[dim]Valid types: pre, post, single[/dim]")
                return

            console.print("[bold cyan]📸 Creating Snapshot[/bold cyan]\n")
            if snap_type == "post":
                success, _snap_id, message = SnapshotManager.create_post_snapshot(
                    description=description,
                    pre_number=pre_number,
                )
            else:
                success, _snap_id, message = SnapshotManager.create_snapshot(
                    description=description,
                    snapshot_type=snap_type,
                )
            if success:
                console.print(f"[green]✓ {message}[/green]")
                # Keep the snapshot archive bounded: drop the oldest
                # better-dnf snapshots so users who forget to clean up
                # never accumulate an unbounded pile.
                _removed, cleanup_msg = SnapshotManager.cleanup_old_snapshots()
                if cleanup_msg:
                    console.print(f"[dim]🧹 {cleanup_msg}[/dim]")
            else:
                console.print(f"[red]✗ {message}[/red]")

        elif action == "list":
            SnapshotManager.display_snapshots()

        elif action == "rollback":
            if len(snapshot_ids) > 1:
                console.print(
                    "[red]'rollback' accepts a single snapshot ID. "
                    "Use 'snapshot list' to pick one.[/red]"
                )
                return

            if not snapshot_id and _is_interactive():
                snapshot_id = _pick_snapshot_id(single=True)

            if not snapshot_id:
                console.print("[red]Please provide a snapshot ID for rollback.[/red]")
                return

            success, message = SnapshotManager.rollback_snapshot(snapshot_id)
            if success:
                console.print(f"[green]✓ {message}[/green]")
            else:
                console.print(f"[red]✗ {message}[/red]")

        elif action == "delete":
            if not snapshot_ids and _is_interactive():
                snapshot_ids = _pick_snapshot_ids() or []

            if not snapshot_ids:
                console.print(
                    "[red]Please provide at least one snapshot ID to delete, "
                    "e.g. 'better-dnf snapshot delete 41 42 43', or run in "
                    "an interactive terminal to pick snapshots from a list.[/red]"
                )
                return

            if len(snapshot_ids) == 1:
                if not yes and not _ask_confirm(
                    f"Delete snapshot {snapshot_ids[0]}? This cannot be undone."
                ):
                    console.print("[yellow]Delete cancelled by user.[/yellow]")
                    return

                success, message = SnapshotManager.delete_snapshot(snapshot_ids[0])
                if success:
                    console.print(f"[green]✓ {message}[/green]")
                else:
                    console.print(f"[red]✗ {message}[/red]")
            else:
                joined = ", ".join(snapshot_ids)
                if not yes and not _ask_confirm(
                    f"Delete {len(snapshot_ids)} snapshots ({joined})? "
                    "This cannot be undone."
                ):
                    console.print("[yellow]Delete cancelled by user.[/yellow]")
                    return

                deleted, failures = SnapshotManager.delete_snapshots(snapshot_ids)
                if deleted:
                    console.print(
                        f"[green]✓ Deleted snapshot(s): {', '.join(deleted)}[/green]"
                    )
                for failed_id, error in failures:
                    if error.startswith("Snapshot "):
                        console.print(f"[red]✗ {error}[/red]")
                    else:
                        console.print(
                            f"[red]✗ Failed to delete snapshot {failed_id}: {error}[/red]"
                        )

        else:
            console.print(f"[red]Unknown action: {action}[/red]")
            console.print(
                "[dim]Available actions: create, list, rollback, delete[/dim]"
            )

    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user.[/yellow]")
        raise typer.Exit()
    except typer.Exit:
        raise
    except EOFError:
        console.print(
            "[red]Error: interactive input closed (no terminal?). "
            "Re-run this command in an interactive terminal.[/red]"
        )
        raise typer.Exit(1)
    except Exception as e:  # noqa: BLE001 - show any failure as a friendly CLI error
        console.print(f"[red]Error: {e!s}[/red]")
        raise typer.Exit(1)


@app.command()
def history(
    limit: int = typer.Option(
        5,
        "--limit",
        "-l",
        help="Number of recent transactions to show (default: 5)",
    ),
) -> None:
    """
    📜 Show recent DNF update history.

    Displays a formatted table of recent DNF transactions to help
    you track what changes were made to your system.

    📋 TRANSACTION INFO:
    ─────────────────────────────────────────────────
    ID        Transaction identifier (use with 'dnf history undo')
    Date      When the transaction occurred
    Action    What was done (install, update, remove)
    Packages  Number of packages affected
    ─────────────────────────────────────────────────

    🔄 UNDOING UPDATES:
    If an update caused problems, you can undo it:
      sudo dnf history undo <transaction-id>

    💡 TIPS:
    • Use this to verify recent better-dnf operations
    • Check history before rolling back to identify issues
    • Default shows 5 recent transactions
    • Increase with -l flag for more history

    Examples:
      better-dnf history          # Show last 5 transactions
      better-dnf history -l 10    # Show last 10 transactions
      better-dnf history -l 20    # Show last 20 transactions
    """
    try:
        console.print("[bold cyan]📜 Update History[/bold cyan]\n")

        transactions = UpdateApplier.get_update_history(limit)

        if not transactions:
            console.print("[dim]No update history found.[/dim]")
            return

        table = Table(
            title="Recent Transactions",
            box=box.ROUNDED,
            show_header=True,
            header_style="bold cyan",
        )
        table.add_column("ID", style="bold")
        table.add_column("Date")
        table.add_column("Action")
        table.add_column("Packages")

        for tx in transactions:
            table.add_row(
                tx["id"],
                tx["date"],
                tx["action"],
                tx["packages"],
            )

        console.print(table)

    except KeyboardInterrupt:
        console.print("\n[yellow]Operation cancelled by user.[/yellow]")
        raise typer.Exit()
    except typer.Exit:
        raise
    except EOFError:
        console.print(
            "[red]Error: interactive input closed (no terminal?). "
            "Re-run this command in an interactive terminal.[/red]"
        )
        raise typer.Exit(1)
    except Exception as e:  # noqa: BLE001 - show any failure as a friendly CLI error
        console.print(f"[red]Error: {e!s}[/red]")
        raise typer.Exit(1)


@app.command()
def version() -> None:
    """
    ℹ️  Show version information.

    Displays the current version of better-dnf.
    Useful for bug reports and checking for updates.

    Example: better-dnf version
    """
    from . import __version__

    console.print(f"[bold cyan]Better DNF[/bold cyan] v{__version__}")

    # Tell the user which copy they are actually running: a DNF install can
    # coexist with a pip install, and `sudo better-dnf` picks whichever one
    # sudo's restricted PATH finds first.
    current = rpm_package()
    if current is not None:
        ver = rpm_version(current)
        console.print(
            f"[dim]Installed by DNF: {current}" + (f"-{ver}" if ver else "") + "[/dim]"
        )
    else:
        console.print("[dim]Installed by pip (not managed by DNF).[/dim]")
        system = dnf_copy()
        if system is not None:
            console.print(
                f"[yellow]⚠️  Also installed from DNF: {system[0]}-{system[1]} "
                f"(usually /usr/bin/better-dnf).  `sudo better-dnf` runs that "
                f"copy because sudo uses a restricted PATH, so its version "
                f"and commands can differ from this one.[/yellow]"
            )


@app.command()
def upgrade() -> None:
    """
    ⬆️  Upgrade better-dnf to the latest version from COPR.

    Checks for a newer version of better-dnf in the configured
    COPR repository and installs it if available.

    💡 TIPS:
    • Run this after a new release to get the latest features
    • Requires sudo privileges to install the upgrade
    • Uses the same COPR repo that was set up during installation

    Examples:
      better-dnf upgrade          # Check and upgrade if available
    """
    from . import __version__
    from .sudo import run_sudo

    try:
        console.print("[bold cyan]⬆️  Checking for better-dnf updates...[/bold cyan]\n")

        # Check current version
        console.print(f"[dim]Current version: {__version__}[/dim]")

        # Only a DNF-installed copy can be upgraded with dnf.  A pip install
        # must be upgraded with pip; running `dnf upgrade better-dnf` would
        # either do nothing or upgrade a *different* (system) copy.
        current_pkg = rpm_package()
        if current_pkg is None:
            system = dnf_copy()
            lines = [
                (
                    "[red]✗ This copy of better-dnf was not installed by DNF "
                    "(pip/venv install), so the COPR upgrade does not apply.[/red]"
                ),
                "",
                "Upgrade it the way it was installed, e.g.:",
                "  python3 -m pip install --upgrade <path-or-git-url>",
                "",
                "Or switch to the supported COPR package:",
                "  python3 -m pip uninstall -y better-dnf",
                "  sudo dnf install better-dnf",
            ]
            console.print(
                Panel("\n".join(lines), title="Not a DNF install", border_style="red")
            )
            if system is not None:
                console.print(
                    f"[yellow]⚠️  Also installed from DNF: {system[0]}-{system[1]} "
                    f"(usually /usr/bin/better-dnf).  `sudo better-dnf` runs "
                    f"that copy because sudo uses a restricted PATH -- that "
                    f"is why the two report different versions/commands.[/yellow]"
                )
            raise typer.Exit(1)

        before_version = rpm_version(current_pkg)

        # `better-dnf` is not a real package name (no RPM provides that
        # capability), so query the actual owning package -- otherwise dnf
        # matches nothing and reports "already up to date".  --refresh forces
        # fresh COPR metadata so a just-published release is actually seen.
        with console.status("[bold green]Checking COPR repository...[/bold green]"):
            result = run_sudo(
                ["dnf", "check-update", "--refresh", current_pkg],
                timeout=60,
            )

        # dnf check-update returns 0 when no updates, 100 when updates available
        if result.returncode == 0:
            console.print("[green]✓ better-dnf is already up to date![/green]")
            return

        if result.returncode != 100:
            console.print(
                Panel(
                    f"[red]✗ Could not check for updates:[/red]\n"
                    f"{result.stderr or result.stdout}",
                    title="Update check failed",
                    border_style="red",
                )
            )
            raise typer.Exit(1)

        # Parse available update info from stdout.  check-update prints
        # "name.arch  version  repo" (or "name  version  repo"); the version
        # is the penultimate field.
        available_version: Optional[str] = None  # noqa: FA100
        lines = result.stdout.strip().split("\n")
        for line in lines:
            if "better-dnf" in line:
                parts = line.split()
                if len(parts) >= 2:
                    available_version = parts[-2]
                    console.print(
                        f"[yellow]📦 Update available: {available_version}[/yellow]"
                    )
                break

        # Confirm upgrade
        from questionary import confirm

        if not confirm("Upgrade better-dnf now?", default=True).ask():
            console.print("[yellow]Upgrade cancelled.[/yellow]")
            return

        # Perform upgrade
        console.print("\n[bold cyan]⬆️  Upgrading better-dnf...[/bold cyan]")
        upgrade_result = run_sudo(
            ["dnf", "upgrade", "-y", current_pkg],
            timeout=300,
        )

        if upgrade_result.returncode != 0:
            console.print(
                Panel(
                    f"[red]✗ Upgrade failed:[/red]\n{upgrade_result.stderr}",
                    title="Upgrade Failed",
                    border_style="red",
                )
            )
            return

        after_version = rpm_version(current_pkg)
        if before_version is not None and after_version == before_version:
            console.print(
                Panel(
                    f"[yellow]⚠️  dnf reported success but {current_pkg} is "
                    f"still {after_version}.  Another copy of better-dnf may "
                    f"be shadowing it (run `better-dnf version`).[/yellow]",
                    title="Upgrade Incomplete",
                    border_style="yellow",
                )
            )
            return

        console.print(
            Panel(
                "[green]✓ better-dnf upgraded successfully![/green]\n"
                + (
                    f"[dim]{before_version} → {after_version}[/dim]\n"
                    if before_version and after_version
                    else ""
                )
                + "[dim]Restart your shell or run 'hash -r' to use the new version.[/dim]",
                title="Upgrade Complete",
                border_style="green",
            )
        )

    except typer.Exit:
        raise
    except KeyboardInterrupt:
        console.print("\n[yellow]Upgrade cancelled by user.[/yellow]")
        raise typer.Exit()
    except EOFError:
        console.print("[red]Error: interactive input closed (no terminal?).[/red]")
        raise typer.Exit(1)
    except Exception as e:  # noqa: BLE001 - show any failure as a friendly CLI error
        console.print(f"[red]Error: {e!s}[/red]")
        raise typer.Exit(1)


if __name__ == "__main__":
    app()
