import json
import os
import re
import subprocess
from typing import List

from mac_opt.models import CleanableCategory, CleanableItem, RiskLevel
from mac_opt.utils import get_path_size

_SIZE_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)\s*([KMGTP]?i?B)\s*$", re.IGNORECASE)

_UNIT_MULTIPLIERS = {
    "b": 1,
    "kb": 1000,
    "mb": 1000 ** 2,
    "gb": 1000 ** 3,
    "tb": 1000 ** 4,
    "pb": 1000 ** 5,
    "kib": 1024,
    "mib": 1024 ** 2,
    "gib": 1024 ** 3,
    "tib": 1024 ** 4,
    "pib": 1024 ** 5,
}


def parse_docker_size(raw: str) -> int:
    """Parse Docker size strings like '1.25GB', '420MiB', or '1.2GB (45%)' into bytes."""
    if not raw:
        return 0
    cleaned = raw.split("(", 1)[0].strip()
    match = _SIZE_RE.match(cleaned)
    if not match:
        return 0
    value = float(match.group(1))
    unit = match.group(2).lower()
    multiplier = _UNIT_MULTIPLIERS.get(unit, 1)
    return int(value * multiplier)


def scan_docker() -> List[CleanableItem]:
    """Scan Docker Desktop VM image and reclaimable Docker daemon resources."""
    home = os.path.expanduser("~")
    items: List[CleanableItem] = []

    vm_path = os.path.join(
        home, "Library", "Containers", "com.docker.docker", "Data", "vms", "0", "data", "Docker.raw"
    )
    if os.path.exists(vm_path):
        vm_size = get_path_size(vm_path)
        items.append(
            CleanableItem(
                id="docker_vm_disk",
                title="Docker Desktop VM Disk Image (Docker.raw)",
                description="Informational only: compact/reset inside Docker Desktop to avoid losing volumes.",
                path=vm_path,
                category=CleanableCategory.DEVELOPER,
                risk=RiskLevel.REVIEW,
                size_bytes=vm_size,
                selected=False,
                custom_action="docker_vm_info",
            )
        )

    try:
        res = subprocess.run(
            ["docker", "system", "df", "--format", "{{json .}}"],
            capture_output=True,
            text=True,
            timeout=10,
        )
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return items

    if res.returncode != 0:
        return items

    type_map = {
        "Images": (
            "docker_dangling_images",
            "Docker Dangling Images",
            "Unused/dangling images removable via 'docker image prune -f'",
            RiskLevel.SAFE,
            "docker_image_prune",
        ),
        "Containers": (
            "docker_stopped_containers",
            "Docker Stopped Containers",
            "Stopped containers removable via 'docker container prune -f'",
            RiskLevel.REVIEW,
            "docker_container_prune",
        ),
        "Build Cache": (
            "docker_builder_cache",
            "Docker Build Cache",
            "Cached build layers removable via 'docker builder prune -f'",
            RiskLevel.SAFE,
            "docker_builder_prune",
        ),
    }

    for line in res.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue

        row_type = row.get("Type")
        if row_type not in type_map:
            continue

        reclaim_bytes = parse_docker_size(str(row.get("Reclaimable", "")))
        if reclaim_bytes <= 0:
            continue

        item_id, title, desc, risk, action = type_map[row_type]
        items.append(
            CleanableItem(
                id=item_id,
                title=title,
                description=f"{desc} ({row.get('TotalCount', '?')} total)",
                path="docker",
                category=CleanableCategory.DEVELOPER,
                risk=risk,
                size_bytes=reclaim_bytes,
                selected=False,
                custom_action=action,
            )
        )

    return items
