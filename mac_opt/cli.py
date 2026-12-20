"""Zero-dependency headless CLI bridge for mac-opt (used by the native SwiftUI app)."""

import argparse
import json
import sys
from typing import List, Optional

from mac_opt import __version__
from mac_opt.cleaner import clean_items, compress_items, is_compressible_file
from mac_opt.config import filter_ignored_items, load_ignore_paths
from mac_opt.models import CleanableItem
from mac_opt.report import render_audit_json, render_audit_markdown
from mac_opt.scanners.ai_ide import scan_ai_and_ides
from mac_opt.scanners.caches import scan_quick_caches
from mac_opt.scanners.chrome import scan_chrome_profiles
from mac_opt.scanners.developer import scan_developer_tools
from mac_opt.scanners.docker import scan_docker
from mac_opt.scanners.large_files import scan_large_files
from mac_opt.scanners.node_modules import scan_orphaned_node_modules
from mac_opt.scanners.system import get_disk_stats


def _is_error_log(line: str) -> bool:
    lower = line.lower()
    return (
        lower.startswith("error")
        or lower.startswith("partial error")
        or lower.startswith("failed")
    )


def scan_all_items(ignored: Optional[List[str]] = None) -> List[CleanableItem]:
    """Scan all registered targets and apply ignore.json filtering."""
    patterns = load_ignore_paths() if ignored is None else ignored
    items: List[CleanableItem] = []
    items.extend(scan_quick_caches())
    items.extend(scan_developer_tools())
    items.extend(scan_docker())
    items.extend(scan_orphaned_node_modules())
    items.extend(scan_chrome_profiles())
    items.extend(scan_ai_and_ides())
    items.extend(scan_large_files(min_size_mb=100))
    return filter_ignored_items(items, patterns)


def _parse_id_list(raw: str) -> List[str]:
    return [part.strip() for part in raw.split(",") if part.strip()]


def _emit_json(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload, indent=2) + "\n")


def run_bridge_audit(as_json: bool = True) -> int:
    stats = get_disk_stats()
    items = scan_all_items()
    output = render_audit_json(stats, items) if as_json else render_audit_markdown(stats, items)
    sys.stdout.write(output if output.endswith("\n") else output + "\n")
    return 0


def run_clean_ids(raw_ids: str, dry_run: bool = False, as_json: bool = True) -> int:
    wanted = set(_parse_id_list(raw_ids))
    if not wanted:
        if as_json:
            _emit_json({"freed_bytes": 0, "logs": ["Error: no item IDs provided"], "has_errors": True})
        else:
            print("Error: no item IDs provided")
        return 1

    all_items = scan_all_items()
    selected: List[CleanableItem] = []
    for item in all_items:
        if item.id in wanted:
            item.selected = True
            selected.append(item)

    missing = sorted(wanted - {item.id for item in selected})
    freed, logs = clean_items(selected, dry_run=dry_run) if selected else (0, [])
    for mid in missing:
        logs.append(f"Error: item not found or ignored ({mid})")

    has_errors = any(_is_error_log(line) for line in logs)
    if as_json:
        _emit_json({"freed_bytes": freed, "logs": logs, "has_errors": has_errors})
    else:
        for line in logs:
            print(line)
    return 1 if has_errors else 0


def run_compress_ids(raw_ids: str, as_json: bool = True) -> int:
    wanted = set(_parse_id_list(raw_ids))
    if not wanted:
        if as_json:
            _emit_json({"freed_bytes": 0, "logs": ["Error: no item IDs provided"], "has_errors": True})
        else:
            print("Error: no item IDs provided")
        return 1

    all_items = scan_all_items()
    targets: List[CleanableItem] = []
    logs: List[str] = []
    for item in all_items:
        if item.id in wanted:
            if is_compressible_file(item):
                item.selected = True
                targets.append(item)
            else:
                logs.append(f"Skipped non-compressible file: {item.title}")

    missing = sorted(wanted - {item.id for item in all_items if item.id in wanted})
    saved, comp_logs = compress_items(targets) if targets else (0, [])
    logs.extend(comp_logs)
    for mid in missing:
        logs.append(f"Error: item not found or ignored ({mid})")

    has_errors = any(_is_error_log(line) for line in logs)
    if as_json:
        _emit_json({"freed_bytes": saved, "logs": logs, "has_errors": has_errors})
    else:
        for line in logs:
            print(line)
    return 1 if has_errors else 0


def main() -> None:
    parser = argparse.ArgumentParser(
        prog="mac-opt-cli",
        description="Zero-dependency JSON CLI bridge for mac-opt",
    )
    parser.add_argument("-v", "--version", action="version", version=f"mac-opt {__version__}")
    parser.add_argument("--audit", action="store_true", help="Output full storage audit")
    parser.add_argument("--clean-ids", type=str, default=None, help="Comma-separated item IDs to clean")
    parser.add_argument("--compress-ids", type=str, default=None, help="Comma-separated item IDs to gzip")
    parser.add_argument("--dry-run", action="store_true", help="Preview without deleting (with --clean-ids)")
    parser.add_argument("--json", action="store_true", help="Emit JSON output")
    args = parser.parse_args()

    selected_modes = sum(bool(x) for x in (args.audit, args.clean_ids is not None, args.compress_ids is not None))
    if selected_modes != 1:
        parser.error("Specify exactly one of --audit, --clean-ids, or --compress-ids")
    if args.dry_run and args.clean_ids is None:
        parser.error("--dry-run requires --clean-ids")

    if args.audit:
        raise SystemExit(run_bridge_audit(as_json=args.json))
    if args.clean_ids is not None:
        raise SystemExit(run_clean_ids(args.clean_ids, dry_run=args.dry_run, as_json=args.json))
    raise SystemExit(run_compress_ids(args.compress_ids, as_json=args.json))


if __name__ == "__main__":
    main()
