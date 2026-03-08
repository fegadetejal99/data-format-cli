"""Helpers to flatten and unflatten nested mappings for tabular CSV export/import."""

from __future__ import annotations

from typing import Any


def flatten_dict(data: dict[str, Any], delimiter: str = ".", _prefix: str = "") -> dict[str, Any]:
    """Flatten a nested dict into single-level dot-separated keys.

    Lists of scalars or nested structures are stored cleanly under indexed keys
    only when not empty; empty dicts/lists remain empty values.
    """
    result: dict[str, Any] = {}
    for key, value in data.items():
        full_key = f"{_prefix}{delimiter}{key}" if _prefix else str(key)
        if isinstance(value, dict) and value:
            result.update(flatten_dict(value, delimiter=delimiter, _prefix=full_key))
        elif isinstance(value, list) and value:
            if all(not isinstance(item, (dict, list)) for item in value):
                result[full_key] = ",".join("" if item is None else str(item) for item in value)
            else:
                for idx, item in enumerate(value):
                    indexed_key = f"{full_key}{delimiter}{idx}"
                    if isinstance(item, dict) and item:
                        result.update(flatten_dict(item, delimiter=delimiter, _prefix=indexed_key))
                    else:
                        result[indexed_key] = item
        else:
            result[full_key] = value
    return result


def unflatten_dict(data: dict[str, Any], delimiter: str = ".") -> dict[str, Any]:
    """Rebuild nested dictionaries from delimiter-separated keys."""
    result: dict[str, Any] = {}
    for flat_key, value in data.items():
        parts = flat_key.split(delimiter)
        cursor = result
        for part in parts[:-1]:
            if part not in cursor or not isinstance(cursor[part], dict):
                cursor[part] = {}
            cursor = cursor[part]
        cursor[parts[-1]] = value
    return result


def normalize_for_csv(data: Any, flatten: bool = True, delimiter: str = ".") -> list[dict[str, Any]]:
    """Convert arbitrary JSON/YAML data into a list of flat row dictionaries for CSV."""
    if isinstance(data, dict):
        rows = [data]
    elif isinstance(data, list):
        rows = [item if isinstance(item, dict) else {"value": item} for item in data]
    else:
        rows = [{"value": data}]

    normalized: list[dict[str, Any]] = []
    for row in rows:
        if flatten:
            normalized.append(flatten_dict(row, delimiter=delimiter))
        else:
            normalized.append(row)
    return normalized
