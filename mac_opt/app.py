import argparse
import os
import sys
from typing import List, Dict, Optional
from textual import work
from textual.app import App, ComposeResult
from textual.containers import Vertical
from textual.widgets import (
    Footer,
    Static,
    TabbedContent,
    TabPane,
    SelectionList,
)
from textual.binding import Binding
from textual.widgets.selection_list import Selection

from mac_opt import __version__
from mac_opt.config import filter_ignored_items, load_ignore_paths
from mac_opt.report import render_audit_json, render_audit_markdown
from mac_opt.models import CleanableItem, CleanableCategory, RiskLevel, format_bytes
from mac_opt.scanners.system import get_disk_stats
from mac_opt.scanners.caches import scan_quick_caches
from mac_opt.scanners.developer import scan_developer_tools
from mac_opt.scanners.docker import scan_docker
from mac_opt.scanners.node_modules import scan_orphaned_node_modules
from mac_opt.scanners.chrome import scan_chrome_profiles
from mac_opt.scanners.ai_ide import scan_ai_and_ides
from mac_opt.scanners.large_files import scan_large_files
from mac_opt.cleaner import clean_items, compress_items, is_compressible_file
from mac_opt.widgets.disk_gauge import DiskGaugeWidget
from mac_opt.widgets.confirm_modal import ConfirmCleanModal, CleanResultModal, is_error_log


class MacStorageOptimizerApp(App):
    """Modern macOS Storage Optimizer Terminal UI."""

    CSS_PATH = "styles.tcss"
    TITLE = f"mac-opt 🚀 macOS Storage Optimizer (v{__version__})"

    BINDINGS = [
        Binding("a", "select_all_safe", "Select Safe", show=True),
        Binding("n", "deselect_all", "Deselect All", show=True),
        Binding("d", "dry_run", "Dry Run", show=True),
        Binding("c", "clean_selected", "Clean Selected", show=True),
        Binding("z", "compress_selected", "Gzip", show=True),
        Binding("r", "refresh_scan", "Rescan", show=True),
        Binding("q", "quit", "Quit", show=True),
    ]

    def __init__(self):
        super().__init__()
        self.disk_stats = get_disk_stats()
        self.items_by_id: Dict[str, CleanableItem] = {}
        self.category_items: Dict[CleanableCategory, List[CleanableItem]] = {
            cat: [] for cat in CleanableCategory
        }
        self._is_busy = False

    def compose(self) -> ComposeResult:
        with Vertical(id="header_container"):
            yield Static(f"🚀 [bold #38bdf8]mac-opt[/bold #38bdf8] [bold dim]v{__version__}[/bold dim] — [dim]macOS Storage Audit & Optimizer[/dim]", id="header_title")
            yield DiskGaugeWidget(self.disk_stats, id="disk_gauge")

        with TabbedContent(id="tabs"):
            with TabPane("⚡ Quick Clean", id="tab_quick"):
                yield SelectionList[str](id="list_quick")
            with TabPane("🛠️ Developer", id="tab_dev"):
                yield SelectionList[str](id="list_dev")
            with TabPane("🌐 Chrome Profiles", id="tab_chrome"):
                yield SelectionList[str](id="list_chrome")
            with TabPane("🤖 AI & IDEs", id="tab_ai"):
                yield SelectionList[str](id="list_ai")
            with TabPane("📁 Large Files (>100M)", id="tab_large"):
                yield SelectionList[str](id="list_large")

        yield Static("Scanning storage targets...", id="footer_summary")
        yield Footer()

    def on_mount(self) -> None:
        self.run_full_scan()

    def run_full_scan(self) -> None:
        """Start an asynchronous scan of all storage targets."""
        if self._is_busy:
            return
        self._is_busy = True
        self.query_one("#footer_summary", Static).update("⏳ Scanning directories and calculating sizes...")
        self._scan_worker()

    @work(thread=True, exclusive=True, group="storage_op")
    def _scan_worker(self) -> None:
        try:
            ignored = load_ignore_paths()
            stats = get_disk_stats()
            quick_items = filter_ignored_items(scan_quick_caches(), ignored)
            dev_items = filter_ignored_items(
                scan_developer_tools() + scan_docker() + scan_orphaned_node_modules(),
                ignored,
            )
            chrome_items = filter_ignored_items(scan_chrome_profiles(), ignored)
            ai_items = filter_ignored_items(scan_ai_and_ides(), ignored)
            large_items = filter_ignored_items(scan_large_files(min_size_mb=100), ignored)
        except Exception as exc:
            self.call_from_thread(self._on_scan_error, str(exc))
            return

        self.call_from_thread(
            self._apply_scan_results,
            stats,
            quick_items,
            dev_items,
            chrome_items,
            ai_items,
            large_items,
        )

    def _on_scan_error(self, message: str) -> None:
        self._is_busy = False
        self.notify(f"Scan failed: {message}", severity="error")
        self.query_one("#footer_summary", Static).update(f"[bold red]Scan failed:[/bold red] {message}")

    def _apply_scan_results(
        self,
        stats,
        quick_items: List[CleanableItem],
        dev_items: List[CleanableItem],
        chrome_items: List[CleanableItem],
        ai_items: List[CleanableItem],
        large_items: List[CleanableItem],
    ) -> None:
        self.disk_stats = stats
        gauge = self.query_one("#disk_gauge", DiskGaugeWidget)
        gauge.update_stats(self.disk_stats)

        self.category_items[CleanableCategory.QUICK_CLEAN] = quick_items
        self.category_items[CleanableCategory.DEVELOPER] = dev_items
        self.category_items[CleanableCategory.CHROME_PROFILES] = chrome_items
        self.category_items[CleanableCategory.AI_IDE] = ai_items
        self.category_items[CleanableCategory.LARGE_FILES] = large_items

        self.items_by_id.clear()
        for cat_list in self.category_items.values():
            for item in cat_list:
                self.items_by_id[item.id] = item

        self.populate_list("list_quick", quick_items)
        self.populate_list("list_dev", dev_items)
        self.populate_list("list_chrome", chrome_items)
        self.populate_list("list_ai", ai_items)
        self.populate_list("list_large", large_items)

        self._is_busy = False
        self.update_summary()

    def populate_list(self, list_id: str, items: List[CleanableItem]) -> None:
        sel_list = self.query_one(f"#{list_id}", SelectionList)
        sel_list.clear_options()

        selections = []
        for item in items:
            badge = item.risk.badge
            size_badge = f"[bold cyan]{item.size_human:>8}[/bold cyan]"
            label = f"{size_badge}  {badge}  [bold]{item.title}[/bold]\n         [dim]{item.description}[/dim]"
            
            # Default select only SAFE items with size > 0
            is_checked = (item.risk == RiskLevel.SAFE and item.size_bytes > 0)
            item.selected = is_checked

            selections.append(Selection(label, item.id, initial_state=is_checked))

        sel_list.add_options(selections)

    def on_selection_list_selected_changed(self, event: SelectionList.SelectedChanged) -> None:
        """Handle checkbox state toggles using public SelectionList API."""
        selected_ids = set(event.selection_list.selected)
        for opt in event.selection_list.options:
            item = self.items_by_id.get(opt.value)
            if item is not None:
                item.selected = opt.value in selected_ids

        self.update_summary()

    def update_summary(self) -> None:
        selected = [item for item in self.items_by_id.values() if item.selected]
        reclaimable_bytes = sum(item.size_bytes for item in selected)
        
        text = (
            f"[bold cyan]Selected:[/bold cyan] [bold yellow]{len(selected)} items[/bold yellow]  │  "
            f"[bold cyan]Reclaimable Space:[/bold cyan] [bold green]{format_bytes(reclaimable_bytes)}[/bold green]  │  "
            f"[dim]Press [bold]C[/bold] to Clean, [bold]D[/bold] for Dry Run, [bold]A[/bold] to Select Safe[/dim]"
        )
        self.query_one("#footer_summary", Static).update(text)

    def action_select_all_safe(self) -> None:
        """Select only items marked SAFE with size > 0."""
        list_categories = [
            ("list_quick", CleanableCategory.QUICK_CLEAN),
            ("list_dev", CleanableCategory.DEVELOPER),
            ("list_chrome", CleanableCategory.CHROME_PROFILES),
            ("list_ai", CleanableCategory.AI_IDE),
            ("list_large", CleanableCategory.LARGE_FILES),
        ]

        for list_id, category in list_categories:
            items = self.category_items.get(category, [])
            for item in items:
                item.selected = (item.risk == RiskLevel.SAFE and item.size_bytes > 0)

            try:
                sel_list = self.query_one(f"#{list_id}", SelectionList)
                with sel_list.prevent(SelectionList.SelectedChanged):
                    sel_list.deselect_all()
                    for item in items:
                        if item.selected:
                            sel_list.select(item.id)
            except Exception:
                pass

        self.update_summary()

    def action_deselect_all(self) -> None:
        """Deselect all items across all tabs."""
        for item in self.items_by_id.values():
            item.selected = False

        for list_id in ["list_quick", "list_dev", "list_chrome", "list_ai", "list_large"]:
            try:
                sel_list = self.query_one(f"#{list_id}", SelectionList)
                sel_list.deselect_all()
            except Exception:
                pass

        self.update_summary()

    def action_dry_run(self) -> None:
        """Run a dry-run preview on selected items."""
        if self._is_busy:
            self.notify("Operation in progress, please wait...", severity="warning")
            return
        selected = [item for item in self.items_by_id.values() if item.selected]
        if not selected:
            self.notify("No items selected for dry run!", severity="warning")
            return

        def handle_dry_run(confirmed: bool) -> None:
            if confirmed:
                self._is_busy = True
                self.query_one("#footer_summary", Static).update("⏳ Running dry-run preview...")
                self._clean_worker(list(selected), dry_run=True)

        self.push_screen(ConfirmCleanModal(selected, dry_run=True), handle_dry_run)

    def action_clean_selected(self) -> None:
        """Prompt confirmation and execute cleaning."""
        if self._is_busy:
            self.notify("Operation in progress, please wait...", severity="warning")
            return
        selected = [item for item in self.items_by_id.values() if item.selected]
        if not selected:
            self.notify("No items selected to clean!", severity="warning")
            return

        def handle_confirm(confirmed: bool) -> None:
            if confirmed:
                self._is_busy = True
                self.notify("Executing cleanup...", severity="information")
                self.query_one("#footer_summary", Static).update("⏳ Cleaning selected items...")
                self._clean_worker(list(selected), dry_run=False)

        self.push_screen(ConfirmCleanModal(selected, dry_run=False), handle_confirm)

    @work(thread=True, exclusive=True, group="storage_op")
    def _clean_worker(self, selected: List[CleanableItem], dry_run: bool) -> None:
        try:
            freed, logs = clean_items(selected, dry_run=dry_run)
        except Exception as exc:
            freed, logs = 0, [f"Error executing cleanup: {exc}"]
        self.call_from_thread(self._apply_clean_results, freed, logs, dry_run)

    def _apply_clean_results(self, freed: int, logs: List[str], dry_run: bool) -> None:
        self._is_busy = False
        if not dry_run:
            has_errors = any(is_error_log(line) for line in logs)
            if has_errors:
                self.notify(
                    f"Cleanup finished with errors. Reclaimed {format_bytes(freed)}",
                    severity="warning",
                    timeout=6,
                )
            else:
                self.notify(
                    f"Cleaned successfully! Reclaimed {format_bytes(freed)}",
                    severity="information",
                    timeout=6,
                )
        self.push_screen(CleanResultModal(freed, logs, dry_run=dry_run))
        if dry_run:
            self.update_summary()
        else:
            self.run_full_scan()

    def action_compress_selected(self) -> None:
        """Gzip-compress selected compressible large files."""
        if self._is_busy:
            self.notify("Operation in progress, please wait...", severity="warning")
            return
        targets = [
            item
            for item in self.items_by_id.values()
            if item.selected
            and item.category == CleanableCategory.LARGE_FILES
            and is_compressible_file(item)
        ]
        if not targets:
            self.notify(
                "No compressible Large Files selected (.sql, .log, .txt, .csv, .json, .tar).",
                severity="warning",
            )
            return

        def handle_confirm(confirmed: bool) -> None:
            if confirmed:
                self._is_busy = True
                self.notify("Compressing selected files...", severity="information")
                self.query_one("#footer_summary", Static).update("⏳ Compressing selected files with gzip...")
                self._compress_worker(list(targets))

        self.push_screen(
            ConfirmCleanModal(
                targets,
                dry_run=False,
                title_override="🗜️ Confirm Gzip Compression",
                button_label="Compress",
            ),
            handle_confirm,
        )

    @work(thread=True, exclusive=True, group="storage_op")
    def _compress_worker(self, targets: List[CleanableItem]) -> None:
        try:
            saved, logs = compress_items(targets)
        except Exception as exc:
            saved, logs = 0, [f"Error compressing files: {exc}"]
        self.call_from_thread(self._apply_clean_results, saved, logs, False)

    def action_refresh_scan(self) -> None:
        """Rescan all storage targets."""
        if self._is_busy:
            self.notify("Operation in progress, please wait...", severity="warning")
            return
        self.notify("Refreshing scan...", severity="information")
        self.run_full_scan()


def run_clean_safe_cli(dry_run: bool = False, assume_yes: bool = False) -> int:
    """Scan and clean only RiskLevel.SAFE items with size > 0 without starting the TUI."""
    all_items: List[CleanableItem] = []
    all_items.extend(scan_quick_caches())
    all_items.extend(scan_developer_tools())
    all_items.extend(scan_docker())
    all_items.extend(scan_orphaned_node_modules())
    all_items.extend(scan_chrome_profiles())
    all_items.extend(scan_ai_and_ides())
    all_items.extend(scan_large_files(min_size_mb=100))

    all_items = filter_ignored_items(all_items, load_ignore_paths())

    safe_items: List[CleanableItem] = []
    for item in all_items:
        is_safe = item.risk == RiskLevel.SAFE and item.size_bytes > 0
        item.selected = is_safe
        if is_safe:
            safe_items.append(item)

    if not safe_items:
        print("Nothing safe to clean.")
        return 0

    total_bytes = sum(item.size_bytes for item in safe_items)
    mode = "Dry run" if dry_run else "Safe cleanup targets"
    print(f"{mode} ({len(safe_items)} item(s), {format_bytes(total_bytes)}):")
    for item in safe_items:
        print(f"  - {item.size_human:>8}  {item.title} ({item.path})")

    if dry_run:
        freed, logs = clean_items(safe_items, dry_run=True)
        for line in logs:
            print(line)
        print(f"Dry run complete: would reclaim {format_bytes(freed)}.")
        return 0

    if not assume_yes:
        if not sys.stdin.isatty():
            print("Aborted: non-interactive stdin. Pass -y/--yes or --dry-run.")
            return 1
        answer = input("Proceed with cleaning? [y/N]: ").strip().lower()
        if answer not in ("y", "yes"):
            print("Aborted.")
            return 0

    freed, logs = clean_items(safe_items, dry_run=False)
    for line in logs:
        print(line)
    print(f"Cleanup complete: reclaimed {format_bytes(freed)}.")
    return 1 if any(is_error_log(line) for line in logs) else 0


def run_audit_cli(as_json: bool = False, output_path: Optional[str] = None) -> int:
    """Export a non-destructive storage audit report in Markdown or JSON."""
    ignored = load_ignore_paths()
    stats = get_disk_stats()
    all_items: List[CleanableItem] = []
    all_items.extend(scan_quick_caches())
    all_items.extend(scan_developer_tools())
    all_items.extend(scan_docker())
    all_items.extend(scan_orphaned_node_modules())
    all_items.extend(scan_chrome_profiles())
    all_items.extend(scan_ai_and_ides())
    all_items.extend(scan_large_files(min_size_mb=100))
    all_items = filter_ignored_items(all_items, ignored)

    content = render_audit_json(stats, all_items) if as_json else render_audit_markdown(stats, all_items)

    if output_path:
        dest = os.path.expanduser(output_path)
        parent = os.path.dirname(dest)
        if parent:
            os.makedirs(parent, exist_ok=True)
        with open(dest, "w", encoding="utf-8") as f:
            f.write(content)
        print(f"Audit report written to {dest}")
    else:
        print(content, end="" if content.endswith("\n") else "\n")
    return 0


def main():
    parser = argparse.ArgumentParser(
        prog="mac-opt",
        description="mac-opt: Modern macOS Storage Audit & Optimizer TUI",
    )
    parser.add_argument(
        "-v", "--version",
        action="version",
        version=f"%(prog)s {__version__}",
        help="Show program's version number and exit",
    )
    parser.add_argument(
        "--clean-safe",
        action="store_true",
        help="Run headless cleanup on SAFE items with size > 0 without opening the TUI",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview items without deleting (use with --clean-safe)",
    )
    parser.add_argument(
        "-y", "--yes",
        action="store_true",
        help="Skip confirmation prompt (use with --clean-safe)",
    )
    parser.add_argument(
        "--audit",
        action="store_true",
        help="Print a non-destructive storage audit report without opening the TUI",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Format --audit output as JSON",
    )
    parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Write --audit report to a file path instead of stdout",
    )
    args = parser.parse_args()

    if args.audit and args.clean_safe:
        parser.error("--audit and --clean-safe cannot be used together")
    if (args.dry_run or args.yes) and not args.clean_safe:
        parser.error("--dry-run and -y/--yes require --clean-safe")
    if (args.json or args.output) and not args.audit:
        parser.error("--json and --output require --audit")

    if args.audit:
        raise SystemExit(run_audit_cli(as_json=args.json, output_path=args.output))

    if args.clean_safe:
        raise SystemExit(run_clean_safe_cli(dry_run=args.dry_run, assume_yes=args.yes))

    app = MacStorageOptimizerApp()
    app.run()


if __name__ == "__main__":
    main()
