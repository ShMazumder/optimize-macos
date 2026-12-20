import json
from typing import Any, Dict, List

from mac_opt.models import CleanableItem, DiskStats, RiskLevel, format_bytes


def build_audit_dict(stats: DiskStats, items: List[CleanableItem]) -> Dict[str, Any]:
    """Build a structured JSON-serializable audit report."""
    total_reclaimable = sum(item.size_bytes for item in items)
    safe_reclaimable = sum(
        item.size_bytes for item in items if item.risk == RiskLevel.SAFE
    )
    return {
        "disk": {
            "container_name": stats.container_name,
            "total_bytes": stats.total_bytes,
            "used_bytes": stats.used_bytes,
            "free_bytes": stats.free_bytes,
            "percent_used": round(stats.percent_used, 2),
        },
        "summary": {
            "item_count": len(items),
            "total_reclaimable_bytes": total_reclaimable,
            "safe_reclaimable_bytes": safe_reclaimable,
        },
        "items": [
            {
                "id": item.id,
                "title": item.title,
                "category": item.category.value,
                "risk": item.risk.value,
                "path": item.path,
                "size_bytes": item.size_bytes,
                "size_human": item.size_human,
                "description": item.description,
            }
            for item in items
        ],
    }


def render_audit_json(stats: DiskStats, items: List[CleanableItem]) -> str:
    """Render audit report as formatted JSON."""
    return json.dumps(build_audit_dict(stats, items), indent=2)


def render_audit_markdown(stats: DiskStats, items: List[CleanableItem]) -> str:
    """Render audit report as Markdown."""
    total_reclaimable = sum(item.size_bytes for item in items)
    safe_reclaimable = sum(
        item.size_bytes for item in items if item.risk == RiskLevel.SAFE
    )
    lines = [
        "# mac-opt Storage Audit Report",
        "",
        "## Disk Status",
        f"- **Container:** {stats.container_name}",
        f"- **Used:** {stats.used_human} / {stats.total_human} ({stats.percent_used:.1f}%)",
        f"- **Free:** {stats.free_human}",
        f"- **Total Reclaimable:** {format_bytes(total_reclaimable)}",
        f"- **Safe Reclaimable:** {format_bytes(safe_reclaimable)}",
        "",
        "## Findings",
        "| Size | Risk | Category | Title | Path |",
        "| ---: | :--- | :--- | :--- | :--- |",
    ]
    for item in sorted(items, key=lambda x: x.size_bytes, reverse=True):
        safe_title = item.title.replace("|", "\\|")
        safe_path = item.path.replace("|", "\\|")
        lines.append(
            f"| {item.size_human} | {item.risk.value} | {item.category.value} | {safe_title} | `{safe_path}` |"
        )
    if not items:
        lines.append("| 0 B | - | - | No items found | - |")
    return "\n".join(lines) + "\n"
