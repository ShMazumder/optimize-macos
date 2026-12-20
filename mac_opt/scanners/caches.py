import os
import time
from typing import List, Tuple
from mac_opt.models import CleanableItem, CleanableCategory, RiskLevel, format_bytes
from mac_opt.utils import get_path_size


def _trash_old_stats(trash_path: str, days: int = 30) -> Tuple[int, int]:
    """Return (count, allocated_bytes) of non-symlink Trash entries older than days."""
    if not os.path.isdir(trash_path):
        return 0, 0
    cutoff = time.time() - (days * 86400)
    old_count = 0
    old_bytes = 0
    try:
        with os.scandir(trash_path) as it:
            for entry in it:
                if entry.is_symlink():
                    continue
                try:
                    if entry.stat(follow_symlinks=False).st_mtime <= cutoff:
                        old_count += 1
                        old_bytes += get_path_size(entry.path)
                except OSError:
                    continue
    except OSError:
        return 0, 0
    return old_count, old_bytes


def scan_quick_caches() -> List[CleanableItem]:
    """Scan all safe-to-clean temporary caches."""
    home = os.path.expanduser("~")
    items: List[CleanableItem] = []

    targets = [
        {
            "id": "cache_chrome_web",
            "title": "Google Chrome Web Cache",
            "desc": "Cached web images, stylesheets, and scripts (does not log you out)",
            "path": os.path.join(home, "Library", "Caches", "Google"),
            "risk": RiskLevel.SAFE,
            "empty_contents": True,
        },
        {
            "id": "cache_uv",
            "title": "Python UV Package Cache",
            "desc": "Cached Python wheels and tool runtimes downloaded by uv",
            "path": os.path.join(home, ".cache", "uv"),
            "risk": RiskLevel.SAFE,
            "custom_action": "uv",
        },
        {
            "id": "cache_npm",
            "title": "Node NPM Package Cache",
            "desc": "Cached tarballs and metadata from npm install",
            "path": os.path.join(home, ".npm"),
            "risk": RiskLevel.SAFE,
            "custom_action": "npm",
        },
        {
            "id": "cache_pip",
            "title": "Python Pip Cache",
            "desc": "Downloaded python wheel packages from pip install",
            "path": os.path.join(home, "Library", "Caches", "pip"),
            "risk": RiskLevel.SAFE,
        },
        {
            "id": "cache_brew",
            "title": "Homebrew Download Cache",
            "desc": "Downloaded bottles and tarballs from brew install",
            "path": os.path.join(home, "Library", "Caches", "Homebrew"),
            "risk": RiskLevel.SAFE,
            "custom_action": "brew",
        },
        {
            "id": "cache_dart",
            "title": "Dart Language Analyzer Cache",
            "desc": "Analysis server indices generated for Flutter and Dart projects",
            "path": os.path.join(home, ".dartServer"),
            "risk": RiskLevel.SAFE,
        },
        {
            "id": "trash_bin",
            "title": "macOS Trash",
            "desc": "Files waiting in the Trash bin waiting to be permanently erased",
            "path": os.path.join(home, ".Trash"),
            "risk": RiskLevel.SAFE,
            "empty_contents": True,
        },
        {
            "id": "cache_google_updater_crx",
            "title": "Google Updater Extension CRX Cache",
            "desc": "Downloaded .crx archive updates for Chrome extensions",
            "path": os.path.join(home, "Library", "Application Support", "Google", "GoogleUpdater", "crx_cache"),
            "risk": RiskLevel.SAFE,
        },
        {
            "id": "cache_chrome_component_crx",
            "title": "Chrome Component Extension Cache",
            "desc": "Temporary unpack directories for built-in browser components",
            "path": os.path.join(home, "Library", "Application Support", "Google", "Chrome", "component_crx_cache"),
            "risk": RiskLevel.SAFE,
        },
        {
            "id": "logs_user",
            "title": "User Application Logs",
            "desc": "Crash reports and diagnostics logs in ~/Library/Logs",
            "path": os.path.join(home, "Library", "Logs"),
            "risk": RiskLevel.SAFE,
            "empty_contents": True,
        },
    ]

    for t in targets:
        size = get_path_size(t["path"])
        if t["id"] == "trash_bin":
            old_count, old_bytes = _trash_old_stats(t["path"], days=30)
            if old_count > 0:
                recent_bytes = max(0, size - old_bytes)
                items.append(
                    CleanableItem(
                        id="trash_older_30d",
                        title="macOS Trash (Older than 30 Days)",
                        description=f"{old_count} item(s) older than 30 days ({format_bytes(old_bytes)}) ready to purge",
                        path=t["path"],
                        category=CleanableCategory.QUICK_CLEAN,
                        risk=RiskLevel.SAFE,
                        size_bytes=old_bytes,
                        selected=(old_bytes > 0),
                        custom_action="trash_older_than",
                        details={"days": 30, "count": old_count},
                    )
                )
                items.append(
                    CleanableItem(
                        id="trash_bin",
                        title="macOS Trash (Recent <= 30 Days)",
                        description=(
                            f"Recent Trash items (<=30 days old). "
                            f"{old_count} older item(s) ({format_bytes(old_bytes)}) listed separately."
                        ),
                        path=t["path"],
                        category=CleanableCategory.QUICK_CLEAN,
                        risk=t["risk"],
                        size_bytes=recent_bytes,
                        selected=(recent_bytes > 0),
                        custom_action="trash_newer_than",
                        details={"days": 30},
                    )
                )
                continue

        # Even if 0 or small, show it so the user can verify
        items.append(
            CleanableItem(
                id=t["id"],
                title=t["title"],
                description=t["desc"],
                path=t["path"],
                category=CleanableCategory.QUICK_CLEAN,
                risk=t["risk"],
                size_bytes=size,
                selected=(t["risk"] == RiskLevel.SAFE and size > 0),
                custom_action=t.get("custom_action"),
                empty_contents=t.get("empty_contents", False),
            )
        )

    return items
