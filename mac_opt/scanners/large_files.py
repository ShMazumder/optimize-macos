import hashlib
import os
import time
from typing import List
from mac_opt.models import CleanableItem, CleanableCategory, RiskLevel


def _stable_file_id(path: str) -> str:
    digest = hashlib.blake2b(path.encode("utf-8", errors="surrogateescape"), digest_size=8).hexdigest()
    return f"large_file_{digest}"


def scan_large_files(min_size_mb: int = 100) -> List[CleanableItem]:
    """Scan user folders (Downloads, Documents, Desktop) for files larger than min_size_mb."""
    home = os.path.expanduser("~")
    search_dirs = [
        os.path.join(home, "Downloads"),
        os.path.join(home, "Documents"),
        os.path.join(home, "Desktop"),
    ]

    min_size_bytes = min_size_mb * 1024 * 1024
    items: List[CleanableItem] = []

    for sdir in search_dirs:
        if not os.path.exists(sdir):
            continue
        try:
            for root, dirs, files in os.walk(sdir):
                # Don't descend into hidden directories (including .git) or node_modules
                dirs[:] = [d for d in dirs if not d.startswith(".") and d != "node_modules"]

                for f in files:
                    if f.startswith("."):
                        continue
                    full_path = os.path.join(root, f)
                    if os.path.islink(full_path):
                        continue
                    try:
                        stat = os.lstat(full_path)
                        if stat.st_size >= min_size_bytes:
                            mtime = time.strftime("%Y-%m-%d", time.localtime(stat.st_mtime))
                            rel_folder = os.path.basename(root)

                            is_compressible = f.endswith((".sql", ".log", ".txt", ".csv", ".json", ".tar"))

                            desc = f"Folder: {rel_folder} | Modified: {mtime}"
                            if is_compressible:
                                desc += " | Gzip compressible (~80% saving)"

                            items.append(
                                CleanableItem(
                                    id=_stable_file_id(full_path),
                                    title=f,
                                    description=desc,
                                    path=full_path,
                                    category=CleanableCategory.LARGE_FILES,
                                    risk=RiskLevel.REVIEW,
                                    size_bytes=stat.st_size,
                                    selected=False,
                                    details={"compressible": is_compressible, "mtime": mtime}
                                )
                            )
                    except (OSError, PermissionError):
                        continue
        except (OSError, PermissionError):
            continue

    items.sort(key=lambda x: x.size_bytes, reverse=True)
    return items
