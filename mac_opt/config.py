import json
import os
from typing import List, Optional

from mac_opt.models import CleanableItem

DEFAULT_IGNORE_PATH = os.path.join("~", ".config", "mac-opt", "ignore.json")


def _normalize(path: str) -> str:
    return os.path.normpath(os.path.abspath(os.path.expanduser(path)))


def load_ignore_paths(config_path: Optional[str] = None) -> List[str]:
    """Load normalized exclusion paths from ~/.config/mac-opt/ignore.json."""
    target = os.path.expanduser(config_path or DEFAULT_IGNORE_PATH)
    if not os.path.exists(target):
        return []
    try:
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError):
        return []

    if not isinstance(data, dict):
        return []

    raw_paths = data.get("paths", [])
    if not isinstance(raw_paths, list):
        return []

    return [_normalize(p) for p in raw_paths if isinstance(p, str) and p.strip()]


def is_path_ignored(path: str, ignored_paths: List[str]) -> bool:
    """Return True if path equals or resides inside any ignored directory."""
    if not path or not ignored_paths:
        return False
    if not os.path.isabs(path) and not path.startswith("~"):
        return False

    candidate = _normalize(path)
    for ignored in ignored_paths:
        try:
            if os.path.commonpath([candidate, ignored]) == ignored:
                return True
        except ValueError:
            continue
    return False


def filter_ignored_items(
    items: List[CleanableItem],
    ignored_paths: Optional[List[str]] = None,
) -> List[CleanableItem]:
    """Exclude items whose path matches the user's ignore list."""
    patterns = load_ignore_paths() if ignored_paths is None else ignored_paths
    if not patterns:
        return items
    return [item for item in items if not is_path_ignored(item.path, patterns)]
