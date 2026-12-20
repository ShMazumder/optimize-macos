from typing import List
from rich.markup import escape
from textual.app import ComposeResult
from textual.screen import ModalScreen
from textual.widgets import Button, Static
from textual.containers import Vertical, Horizontal, VerticalScroll
from mac_opt.models import CleanableItem, format_bytes, RiskLevel


def is_error_log(line: str) -> bool:
    lower = line.lower()
    return lower.startswith("error") or lower.startswith("partial error") or lower.startswith("failed")


class ConfirmCleanModal(ModalScreen[bool]):
    """Modal dialog to confirm deletions with a scrollable list of targets."""

    BINDINGS = [("escape", "cancel", "Cancel")]

    def __init__(
        self,
        selected_items: List[CleanableItem],
        dry_run: bool = False,
        title_override: str | None = None,
        button_label: str | None = None,
    ):
        super().__init__()
        self.selected_items = selected_items
        self.dry_run = dry_run
        self.title_override = title_override
        self.button_label = button_label

    def compose(self) -> ComposeResult:
        total_size = sum(item.size_bytes for item in self.selected_items)
        has_review = any(item.risk == RiskLevel.REVIEW for item in self.selected_items)
        has_caution = any(item.risk == RiskLevel.CAUTION for item in self.selected_items)

        title = self.title_override or ("🔍 Dry Run Preview" if self.dry_run else "⚠️ Confirm Deletion")
        btn_label = self.button_label or ("Proceed" if self.dry_run else "Confirm & Clean")
        btn_variant = "primary" if (self.dry_run or self.title_override) else "error"

        header_lines = [
            f"[bold cyan]{title}[/bold cyan]\n",
            f"Items selected: [bold yellow]{len(self.selected_items)}[/bold yellow]",
            f"Current size: [bold green]{format_bytes(total_size)}[/bold green]\n"
            if self.title_override
            else f"Space to reclaim: [bold green]{format_bytes(total_size)}[/bold green]\n",
        ]

        if not self.dry_run and not self.title_override:
            if has_caution:
                header_lines.append("[bold red]🚨 Warning: Includes CAUTION items. Please verify paths carefully.[/bold red]")
            elif has_review:
                header_lines.append("[bold yellow]⚠️ Note: Includes items that may require re-downloading or profile data.[/bold yellow]")

        header_lines.append("\n[bold]Selected Targets:[/bold]")

        target_lines = [
            f"  • {item.risk.badge} {escape(item.title)} ([bold]{item.size_human}[/bold])"
            for item in self.selected_items
        ]

        with Vertical(id="modal_dialog"):
            yield Static("\n".join(header_lines), id="modal_content")
            with VerticalScroll(id="modal_scroll"):
                yield Static("\n".join(target_lines), id="modal_list")
            with Horizontal(id="modal_buttons"):
                yield Button(btn_label, variant=btn_variant, id="btn_confirm")
                yield Button("Cancel", variant="default", id="btn_cancel")

    def action_cancel(self) -> None:
        self.dismiss(False)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        if event.button.id == "btn_confirm":
            self.dismiss(True)
        else:
            self.dismiss(False)


class CleanResultModal(ModalScreen[None]):
    """Modal dialog showing dry-run or cleanup summary and per-item logs."""

    BINDINGS = [("escape", "close", "Close"), ("enter", "close", "Close")]

    def __init__(self, freed_bytes: int, logs: List[str], dry_run: bool = False):
        super().__init__()
        self.freed_bytes = freed_bytes
        self.logs = logs
        self.dry_run = dry_run

    def compose(self) -> ComposeResult:
        error_count = sum(1 for line in self.logs if is_error_log(line))

        if self.dry_run:
            title = "🔍 Dry Run Results"
            space_label = "Would reclaim"
        elif error_count:
            title = f"⚠️ Cleanup Finished ({error_count} issue(s))"
            space_label = "Reclaimed"
        else:
            title = "✅ Cleanup Complete"
            space_label = "Reclaimed"

        header_lines = [
            f"[bold cyan]{title}[/bold cyan]\n",
            f"{space_label}: [bold green]{format_bytes(self.freed_bytes)}[/bold green]",
            f"Operations logged: [bold yellow]{len(self.logs)}[/bold yellow]",
            "\n[bold]Log Output:[/bold]",
        ]

        formatted_logs = []
        for line in self.logs:
            safe_line = escape(line)
            if line.lower().startswith("partial error"):
                formatted_logs.append(f"  [bold yellow]• {safe_line}[/bold yellow]")
            elif is_error_log(line):
                formatted_logs.append(f"  [bold red]• {safe_line}[/bold red]")
            else:
                formatted_logs.append(f"  [green]•[/green] {safe_line}")

        with Vertical(id="modal_dialog"):
            yield Static("\n".join(header_lines), id="modal_content")
            with VerticalScroll(id="modal_scroll"):
                yield Static("\n".join(formatted_logs) or "  [dim]No actions logged.[/dim]", id="modal_list")
            with Horizontal(id="modal_buttons"):
                yield Button("Close", variant="primary", id="btn_close")

    def action_close(self) -> None:
        self.dismiss(None)

    def on_button_pressed(self, event: Button.Pressed) -> None:
        self.dismiss(None)
