"""Cross-format structural diff engine for JSON, YAML, and CSV data."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from fnmatch import fnmatch
from typing import Any, Optional


@dataclass(frozen=True)
class DiffEntry:
    kind: str  # "added" | "removed" | "changed"
    path: str
    old: Any = None
    new: Any = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _is_ignored(path: str, patterns: tuple[str, ...]) -> bool:
    return any(path == pattern or fnmatch(path, pattern) for pattern in patterns)


def _join_path(prefix: str, key: str) -> str:
    return f"{prefix}.{key}" if prefix else key


def _canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, ensure_ascii=False)


def _diff_lists_by_key(
    left: list[Any],
    right: list[Any],
    prefix: str,
    key_field: str,
    ignore_order: bool,
    ignore_paths: tuple[str, ...],
) -> list[DiffEntry]:
    left_map = {str(item[key_field]): item for item in left}
    right_map = {str(item[key_field]): item for item in right}
    entries: list[DiffEntry] = []

    all_keys = sorted(set(left_map.keys()) | set(right_map.keys()))
    for item_key in all_keys:
        path = f"{prefix}[{key_field}={item_key}]"
        if _is_ignored(path, ignore_paths):
            continue
        if item_key not in left_map:
            entries.append(DiffEntry(kind="added", path=path, new=right_map[item_key]))
        elif item_key not in right_map:
            entries.append(DiffEntry(kind="removed", path=path, old=left_map[item_key]))
        else:
            entries.extend(
                compute_diff(
                    left_map[item_key],
                    right_map[item_key],
                    _prefix=path,
                    ignore_order=ignore_order,
                    ignore_paths=ignore_paths,
                    list_key=key_field,
                )
            )
    return entries


def compute_diff(
    left: Any,
    right: Any,
    _prefix: str = "",
    ignore_order: bool = False,
    ignore_paths: tuple[str, ...] = (),
    list_key: Optional[str] = None,
) -> list[DiffEntry]:
    """Compute structural differences between two parsed values."""
    if _prefix and _is_ignored(_prefix, ignore_paths):
        return []

    if type(left) is bool or type(right) is bool:
        if type(left) is not type(right) or left != right:
            return [DiffEntry(kind="changed", path=_prefix or "$", old=left, new=right)]
        return []

    if isinstance(left, dict) and isinstance(right, dict):
        entries: list[DiffEntry] = []
        for key in sorted(set(left.keys()) | set(right.keys()), key=str):
            path = _join_path(_prefix, str(key))
            if _is_ignored(path, ignore_paths):
                continue
            if key not in left:
                entries.append(DiffEntry(kind="added", path=path, new=right[key]))
            elif key not in right:
                entries.append(DiffEntry(kind="removed", path=path, old=left[key]))
            else:
                entries.extend(
                    compute_diff(
                        left[key],
                        right[key],
                        _prefix=path,
                        ignore_order=ignore_order,
                        ignore_paths=ignore_paths,
                        list_key=list_key,
                    )
                )
        return entries

    if isinstance(left, list) and isinstance(right, list):
        if list_key and all(
            isinstance(item, dict) and list_key in item for item in left + right
        ):
            return _diff_lists_by_key(left, right, _prefix or "$", list_key, ignore_order, ignore_paths)

        if ignore_order:
            left_sorted = sorted(left, key=_canonical_json)
            right_sorted = sorted(right, key=_canonical_json)
            if [_canonical_json(x) for x in left_sorted] == [_canonical_json(x) for x in right_sorted]:
                return []
            left_set = {_canonical_json(x): x for x in left}
            right_set = {_canonical_json(x): x for x in right}
            entries = []
            for k in sorted(set(left_set) - set(right_set)):
                entries.append(DiffEntry(kind="removed", path=_prefix or "$", old=left_set[k]))
            for k in sorted(set(right_set) - set(left_set)):
                entries.append(DiffEntry(kind="added", path=_prefix or "$", new=right_set[k]))
            return entries

        entries = []
        max_len = max(len(left), len(right))
        for idx in range(max_len):
            path = f"{_prefix}[{idx}]" if _prefix else f"[{idx}]"
            if _is_ignored(path, ignore_paths):
                continue
            if idx >= len(left):
                entries.append(DiffEntry(kind="added", path=path, new=right[idx]))
            elif idx >= len(right):
                entries.append(DiffEntry(kind="removed", path=path, old=left[idx]))
            else:
                entries.extend(
                    compute_diff(
                        left[idx],
                        right[idx],
                        _prefix=path,
                        ignore_order=ignore_order,
                        ignore_paths=ignore_paths,
                        list_key=list_key,
                    )
                )
        return entries

    if left != right:
        return [DiffEntry(kind="changed", path=_prefix or "$", old=left, new=right)]
    return []


def _fmt_val(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def format_diff_text(entries: list[DiffEntry], use_color: bool = False) -> str:
    """Render diff entries as clean human-readable terminal text."""
    if not entries:
        return "No differences found.\n"

    green = "\033[32m" if use_color else ""
    red = "\033[31m" if use_color else ""
    yellow = "\033[33m" if use_color else ""
    reset = "\033[0m" if use_color else ""

    lines: list[str] = []
    for entry in entries:
        if entry.kind == "added":
            lines.append(f"{green}+ {entry.path}: {_fmt_val(entry.new)}{reset}")
        elif entry.kind == "removed":
            lines.append(f"{red}- {entry.path}: {_fmt_val(entry.old)}{reset}")
        else:
            lines.append(
                f"{yellow}~ {entry.path}: {_fmt_val(entry.old)} -> {_fmt_val(entry.new)}{reset}"
            )
    added = sum(1 for e in entries if e.kind == "added")
    removed = sum(1 for e in entries if e.kind == "removed")
    changed = sum(1 for e in entries if e.kind == "changed")
    lines.append(f"\nSummary: {added} added, {removed} removed, {changed} changed.")
    return "\n".join(lines) + "\n"


def format_diff_json(entries: list[DiffEntry]) -> str:
    """Render diff entries as machine-readable JSON."""
    payload = {
        "hasDifferences": bool(entries),
        "summary": {
            "added": sum(1 for e in entries if e.kind == "added"),
            "removed": sum(1 for e in entries if e.kind == "removed"),
            "changed": sum(1 for e in entries if e.kind == "changed"),
        },
        "differences": [entry.to_dict() for entry in entries],
    }
    return json.dumps(payload, indent=2, ensure_ascii=False) + "\n"


def format_diff_markdown(entries: list[DiffEntry]) -> str:
    """Render diff entries as a Markdown table suitable for PR comments."""
    if not entries:
        return "No differences found.\n"

    lines = [
        "| Change | Path | Old | New |",
        "| --- | --- | --- | --- |",
    ]
    for entry in entries:
        old_str = f"`{_fmt_val(entry.old)}`" if entry.kind in ("removed", "changed") else "—"
        new_str = f"`{_fmt_val(entry.new)}`" if entry.kind in ("added", "changed") else "—"
        lines.append(f"| `{entry.kind}` | `{entry.path}` | {old_str} | {new_str} |")
    return "\n".join(lines) + "\n"
