import gzip
import os
import re
import shutil
import subprocess
import sys
import time
from typing import List, Tuple
from mac_opt.config import is_path_ignored, load_ignore_paths
from mac_opt.models import CleanableItem, format_bytes
from mac_opt.scanners.docker import parse_docker_size
from mac_opt.utils import get_path_size


def _dir_scratch_size(brain_root: str) -> int:
    total = 0
    if not os.path.exists(brain_root):
        return 0
    try:
        with os.scandir(brain_root) as it:
            for entry in it:
                if entry.is_dir():
                    s_path = os.path.join(entry.path, "scratch")
                    if os.path.exists(s_path):
                        total += get_path_size(s_path)
    except OSError:
        pass
    return total


def _run_command(cmd: List[str], timeout: int) -> Tuple[bool, str]:
    """Run a CLI command safely and return (success, error_message)."""
    res = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if res.returncode != 0:
        err = (res.stderr or res.stdout or f"exit code {res.returncode}").strip()
        return False, err
    return True, res.stdout


def _extract_docker_reclaimed(output: str) -> int:
    match = re.search(r"Total reclaimed space:\s*([^\n]+)", output, re.IGNORECASE)
    if not match:
        return 0
    return parse_docker_size(match.group(1))


def _remove_tree_collect_errors(path: str) -> List[str]:
    errors: List[str] = []

    if sys.version_info >= (3, 12):
        def on_exc(_func, failed_path, exc):
            errors.append(f"{failed_path}: {exc}")

        shutil.rmtree(path, onexc=on_exc)
    else:
        def on_error(_func, failed_path, exc_info):
            errors.append(f"{failed_path}: {exc_info[1]}")

        shutil.rmtree(path, onerror=on_error)
    return errors


def clean_items(items: List[CleanableItem], dry_run: bool = False) -> Tuple[int, List[str]]:
    """
    Executes cleaning for selected items.
    Returns: (total_bytes_freed, list_of_log_messages)
    """
    total_freed = 0
    logs: List[str] = []
    ignored_paths = load_ignore_paths()

    for item in items:
        if not item.selected:
            continue

        if is_path_ignored(item.path, ignored_paths):
            logs.append(f"Skipped ignored path: {item.title} ({item.path})")
            continue

        if dry_run:
            total_freed += item.size_bytes
            logs.append(f"[DRY-RUN] Would clean '{item.title}' ({item.size_human})")
            continue

        freed = 0
        try:
            if item.custom_action == "simctl_runtime":
                runtime_id = item.details.get("runtime_id")
                if not runtime_id:
                    logs.append(f"Error cleaning {item.title}: missing runtime_id")
                else:
                    ok, err = _run_command(
                        ["xcrun", "simctl", "runtime", "delete", runtime_id],
                        timeout=30,
                    )
                    if ok:
                        freed = item.size_bytes
                        logs.append(f"Deleted simulator runtime: {item.title}")
                    else:
                        logs.append(f"Error deleting runtime {item.title}: {err}")

            elif item.custom_action == "simctl_erase":
                before = get_path_size(item.path)
                ok_del, err_del = _run_command(
                    ["xcrun", "simctl", "delete", "unavailable"],
                    timeout=15,
                )
                ok_erase, err_erase = _run_command(
                    ["xcrun", "simctl", "erase", "all"],
                    timeout=30,
                )
                after = get_path_size(item.path)
                freed = max(0, before - after)
                if ok_del and ok_erase:
                    logs.append(f"Erased iOS simulator devices and caches ({format_bytes(freed)} freed)")
                else:
                    errs = [e for ok, e in ((ok_del, err_del), (ok_erase, err_erase)) if not ok and e]
                    logs.append(f"Error erasing simulators ({'; '.join(errs)})")

            elif item.custom_action == "uv":
                before = get_path_size(item.path)
                ok, err = _run_command(["uv", "cache", "clean"], timeout=30)
                rm_errors: List[str] = []
                if ok and os.path.exists(item.path):
                    rm_errors = _remove_tree_collect_errors(item.path)
                after = get_path_size(item.path)
                freed = max(0, before - after)
                if ok and not rm_errors:
                    logs.append(f"Purged Python UV package cache ({format_bytes(freed)} freed)")
                elif not ok:
                    logs.append(f"Error cleaning UV cache: {err}")
                else:
                    logs.append(f"Partial error cleaning UV cache: {len(rm_errors)} path(s) failed")

            elif item.custom_action == "npm":
                before = get_path_size(item.path)
                ok, err = _run_command(["npm", "cache", "clean", "--force"], timeout=30)
                rm_errors = []
                if ok and os.path.exists(item.path):
                    rm_errors = _remove_tree_collect_errors(item.path)
                after = get_path_size(item.path)
                freed = max(0, before - after)
                if ok and not rm_errors:
                    logs.append(f"Purged Node NPM cache ({format_bytes(freed)} freed)")
                elif not ok:
                    logs.append(f"Error cleaning NPM cache: {err}")
                else:
                    logs.append(f"Partial error cleaning NPM cache: {len(rm_errors)} path(s) failed")

            elif item.custom_action == "brew":
                before = get_path_size(item.path)
                ok, err = _run_command(["brew", "cleanup", "-s"], timeout=60)
                after = get_path_size(item.path)
                freed = max(0, before - after)
                if ok:
                    logs.append(f"Cleaned Homebrew download bottles ({format_bytes(freed)} freed)")
                else:
                    logs.append(f"Error cleaning Homebrew cache: {err}")

            elif item.custom_action in (
                "docker_image_prune",
                "docker_container_prune",
                "docker_builder_prune",
            ):
                docker_cmds = {
                    "docker_image_prune": ["docker", "image", "prune", "-f"],
                    "docker_container_prune": ["docker", "container", "prune", "-f"],
                    "docker_builder_prune": ["docker", "builder", "prune", "-f"],
                }
                ok, output = _run_command(docker_cmds[item.custom_action], timeout=60)
                if ok:
                    freed = _extract_docker_reclaimed(output)
                    logs.append(f"Cleaned {item.title} ({format_bytes(freed)} freed)")
                else:
                    logs.append(f"Error cleaning {item.title}: {output}")

            elif item.custom_action == "docker_vm_info":
                logs.append(
                    f"Skipped {item.title}: manage Docker.raw inside Docker Desktop to protect volumes."
                )

            elif item.custom_action in ("trash_older_than", "trash_newer_than"):
                p = item.path
                days = int(item.details.get("days", 30))
                cutoff = time.time() - (days * 86400)
                only_old = item.custom_action == "trash_older_than"
                if os.path.isdir(p):
                    before = get_path_size(p)
                    rm_errors = []
                    removed_count = 0
                    with os.scandir(p) as it:
                        for child in it:
                            if child.is_symlink() or os.path.islink(child.path):
                                continue
                            try:
                                mtime = child.stat(follow_symlinks=False).st_mtime
                                matches = (mtime <= cutoff) if only_old else (mtime > cutoff)
                                if not matches:
                                    continue
                                if child.is_dir(follow_symlinks=False):
                                    rm_errors.extend(_remove_tree_collect_errors(child.path))
                                else:
                                    os.remove(child.path)
                                removed_count += 1
                            except Exception as child_err:
                                rm_errors.append(f"{child.path}: {child_err}")
                    after = get_path_size(p)
                    freed = max(0, before - after)
                    if rm_errors:
                        logs.append(
                            f"Partial error cleaning {item.title}: {len(rm_errors)} path(s) failed "
                            f"({format_bytes(freed)} freed)"
                        )
                    else:
                        logs.append(
                            f"Cleaned {removed_count} item(s) from {item.title} ({format_bytes(freed)} freed)"
                        )
                else:
                    logs.append(f"Already clean: {item.title}")

            elif item.custom_action == "antigravity_scratch":
                brain_root = item.path
                before = _dir_scratch_size(brain_root)
                rm_errors = []
                if os.path.exists(brain_root):
                    with os.scandir(brain_root) as it:
                        for entry in it:
                            if entry.is_dir():
                                s_path = os.path.join(entry.path, "scratch")
                                if os.path.exists(s_path):
                                    rm_errors.extend(_remove_tree_collect_errors(s_path))
                after = _dir_scratch_size(brain_root)
                freed = max(0, before - after)
                if rm_errors:
                    logs.append(f"Partial error cleaning Antigravity scratch: {len(rm_errors)} path(s) failed")
                else:
                    logs.append(f"Cleaned Antigravity scratch scripts ({format_bytes(freed)} freed)")

            else:
                p = item.path
                if os.path.exists(p):
                    before = get_path_size(p)
                    rm_errors = []
                    if os.path.isdir(p):
                        if item.empty_contents:
                            with os.scandir(p) as it:
                                for child in it:
                                    try:
                                        if child.is_symlink() or os.path.islink(child.path):
                                            continue
                                        if child.is_dir(follow_symlinks=False):
                                            rm_errors.extend(_remove_tree_collect_errors(child.path))
                                        else:
                                            os.remove(child.path)
                                    except Exception as child_err:
                                        rm_errors.append(f"{child.path}: {child_err}")
                        else:
                            rm_errors = _remove_tree_collect_errors(p)
                    else:
                        os.remove(p)
                    after = get_path_size(p)
                    freed = max(0, before - after)
                    if rm_errors:
                        logs.append(
                            f"Partial error cleaning {item.title}: {len(rm_errors)} path(s) failed "
                            f"({format_bytes(freed)} freed)"
                        )
                    else:
                        logs.append(f"Cleaned {item.title} ({format_bytes(freed)} freed)")
                else:
                    logs.append(f"Already clean: {item.title}")

        except FileNotFoundError as e:
            logs.append(f"Error cleaning {item.title}: command not found ({e.filename})")
        except subprocess.TimeoutExpired:
            logs.append(f"Error cleaning {item.title}: command timed out")
        except Exception as e:
            logs.append(f"Error cleaning {item.title}: {e}")

        total_freed += freed

    return total_freed, logs


COMPRESSIBLE_EXTENSIONS = (".sql", ".log", ".txt", ".csv", ".json", ".tar")


def is_compressible_file(item: CleanableItem) -> bool:
    """Return True if item points to a compressible non-.gz file."""
    lower = item.path.lower()
    if lower.endswith(".gz"):
        return False
    return bool(item.details.get("compressible")) or lower.endswith(COMPRESSIBLE_EXTENSIONS)


def compress_items(items: List[CleanableItem]) -> Tuple[int, List[str]]:
    """Atomically gzip-compress selected compressible files, returning (bytes_saved, logs)."""
    total_saved = 0
    logs: List[str] = []
    ignored_paths = load_ignore_paths()

    for item in items:
        if not item.selected:
            continue
        p = item.path
        if is_path_ignored(p, ignored_paths):
            logs.append(f"Skipped ignored path: {item.title} ({p})")
            continue
        if not is_compressible_file(item):
            logs.append(f"Skipped non-compressible file: {item.title}")
            continue
        if os.path.islink(p) or not os.path.isfile(p):
            logs.append(f"Error compressing {item.title}: not a regular file")
            continue

        gz_path = f"{p}.gz"
        tmp_path = f"{gz_path}.tmp"
        if os.path.exists(gz_path):
            logs.append(f"Error compressing {item.title}: destination already exists ({gz_path})")
            continue

        before = get_path_size(p)
        try:
            with open(p, "rb") as src, gzip.open(tmp_path, "wb") as dst:
                shutil.copyfileobj(src, dst)
            os.replace(tmp_path, gz_path)
            if not os.path.isfile(gz_path):
                raise OSError("compressed output missing after rename")
            after = get_path_size(gz_path)
            os.remove(p)
            saved = max(0, before - after)
            total_saved += saved
            logs.append(f"Compressed {item.title} -> {os.path.basename(gz_path)} ({format_bytes(saved)} saved)")
        except Exception as exc:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except OSError:
                    pass
            logs.append(f"Error compressing {item.title}: {exc}")

    return total_saved, logs
