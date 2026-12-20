import os


def _stat_allocated_bytes(st: os.stat_result) -> int:
    """Return actual allocated disk bytes (st_blocks * 512 on POSIX), falling back to st_size."""
    blocks = getattr(st, "st_blocks", None)
    if blocks is not None:
        return blocks * 512
    return st.st_size


def get_path_size(path: str) -> int:
    """Recursively calculate allocated disk size of a file or directory in bytes."""
    expanded = os.path.expanduser(path)
    if not os.path.exists(expanded):
        return 0

    if os.path.islink(expanded):
        return 0

    if os.path.isfile(expanded):
        try:
            return _stat_allocated_bytes(os.lstat(expanded))
        except OSError:
            return 0

    total = 0
    try:
        with os.scandir(expanded) as it:
            for entry in it:
                try:
                    if entry.is_symlink():
                        continue
                    if entry.is_file(follow_symlinks=False):
                        total += _stat_allocated_bytes(entry.stat(follow_symlinks=False))
                    elif entry.is_dir(follow_symlinks=False):
                        total += get_path_size(entry.path)
                except (OSError, PermissionError):
                    continue
    except (OSError, PermissionError):
        pass
    return total
