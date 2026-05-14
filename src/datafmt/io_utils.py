"""Format detection, parsing, serialization, and dot-path lookup for JSON, YAML, and CSV."""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Any, Optional

import yaml

from datafmt.flatten import normalize_for_csv, unflatten_dict

SUPPORTED_FORMATS = ("json", "yaml", "csv")

_EXT_MAP = {
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".csv": "csv",
}


class DataFormatError(Exception):
    """User-facing error with a clean CLI message."""


def detect_format(path: str, explicit: Optional[str] = None) -> str:
    """Resolve data format from an explicit flag or file extension."""
    if explicit:
        fmt = explicit.lower().strip()
        if fmt == "yml":
            fmt = "yaml"
        if fmt not in SUPPORTED_FORMATS:
            raise DataFormatError(f"Unsupported format '{explicit}'. Choose from: json, yaml, csv.")
        return fmt

    if path == "-":
        raise DataFormatError("Cannot auto-detect format for stdin/stdout ('-'). Pass --from / --to.")

    ext = Path(path).suffix.lower()
    if ext not in _EXT_MAP:
        raise DataFormatError(
            f"Cannot detect format for '{path}'. Use .json, .yaml/.yml, .csv, or pass --from/--to."
        )
    return _EXT_MAP[ext]


def _infer_scalar(raw: str) -> Any:
    """Convert common CSV string values into native Python types when --infer-types is used."""
    text = raw.strip()
    if text == "":
        return None
    lower = text.lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    if lower in ("null", "none"):
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        pass
    return raw


def parse_text(
    text: str,
    fmt: str,
    infer_types: bool = False,
    unflatten: bool = False,
    delimiter: str = ".",
) -> Any:
    """Parse raw text into Python objects according to the given format."""
    try:
        if fmt == "json":
            return json.loads(text)
        if fmt == "yaml":
            return yaml.safe_load(text)
        if fmt == "csv":
            reader = csv.DictReader(io.StringIO(text))
            if not reader.fieldnames:
                return []
            rows: list[dict[str, Any]] = []
            for row in reader:
                if None in row:
                    raise DataFormatError(
                        f"CSV row {reader.line_num} has extra columns beyond header {reader.fieldnames}."
                    )
                parsed = {
                    k: (_infer_scalar(v) if infer_types and v is not None else v)
                    for k, v in row.items()
                }
                rows.append(unflatten_dict(parsed, delimiter=delimiter) if unflatten else parsed)
            return rows
    except json.JSONDecodeError as exc:
        raise DataFormatError(f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}") from exc
    except yaml.YAMLError as exc:
        raise DataFormatError(f"Invalid YAML: {exc}") from exc

    raise DataFormatError(f"Unsupported format: {fmt}")


def dump_data(
    data: Any,
    fmt: str,
    pretty: bool = True,
    indent: int = 2,
    sort_keys: bool = False,
    flatten: bool = True,
    delimiter: str = ".",
) -> str:
    """Serialize Python objects into JSON, YAML, or CSV text."""
    if fmt == "json":
        if pretty:
            return json.dumps(data, indent=indent, sort_keys=sort_keys, ensure_ascii=False) + "\n"
        return json.dumps(data, separators=(",", ":"), sort_keys=sort_keys, ensure_ascii=False) + "\n"

    if fmt == "yaml":
        return yaml.safe_dump(
            data,
            sort_keys=sort_keys,
            allow_unicode=True,
            default_flow_style=False,
        )

    if fmt == "csv":
        rows = normalize_for_csv(data, flatten=flatten, delimiter=delimiter)
        if not rows:
            return ""
        fieldnames: list[str] = []
        for row in rows:
            for key in row.keys():
                if key not in fieldnames:
                    fieldnames.append(key)
        if sort_keys:
            fieldnames.sort()

        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        for row in rows:
            serialized = {}
            for key in fieldnames:
                value = row.get(key)
                if value is None:
                    serialized[key] = ""
                elif isinstance(value, (dict, list)):
                    serialized[key] = json.dumps(value, ensure_ascii=False)
                else:
                    serialized[key] = value
            writer.writerow(serialized)
        return buf.getvalue()

    raise DataFormatError(f"Unsupported format: {fmt}")


def load_file(
    path: str,
    fmt: Optional[str] = None,
    infer_types: bool = False,
    unflatten: bool = False,
    delimiter: str = ".",
    stdin_text: Optional[str] = None,
) -> tuple[Any, str]:
    """Read and parse a file path (or '-' for stdin), returning (data, detected_format)."""
    resolved_fmt = detect_format(path, explicit=fmt)
    if path == "-":
        if stdin_text is None:
            raise DataFormatError("No stdin input provided.")
        text = stdin_text
    else:
        file_path = Path(path)
        if not file_path.exists():
            raise DataFormatError(f"File not found: {path}")
        text = file_path.read_text(encoding="utf-8")

    return (
        parse_text(text, resolved_fmt, infer_types=infer_types, unflatten=unflatten, delimiter=delimiter),
        resolved_fmt,
    )


def get_by_path(data: Any, query: str) -> Any:
    """Resolve a dot-separated path (e.g. 'services.api.ports.0') inside parsed data."""
    if not query or query == ".":
        return data

    current = data
    for segment in query.split("."):
        if isinstance(current, dict):
            if segment not in current:
                raise DataFormatError(f"Key '{segment}' not found while resolving path '{query}'.")
            current = current[segment]
        elif isinstance(current, list):
            try:
                index = int(segment)
            except ValueError as exc:
                raise DataFormatError(
                    f"Expected list index at '{segment}' while resolving path '{query}'."
                ) from exc
            if index < 0 or index >= len(current):
                raise DataFormatError(
                    f"Index {index} out of range (length {len(current)}) at path '{query}'."
                )
            current = current[index]
        else:
            raise DataFormatError(f"Cannot traverse into scalar value at '{segment}' (path '{query}').")
    return current


def validate_csv_consistency(text: str) -> list[str]:
    """Check a CSV document for missing or extra columns per row."""
    warnings: list[str] = []
    reader = csv.reader(io.StringIO(text))
    rows = list(reader)
    if not rows:
        return ["CSV file is empty."]
    expected = len(rows[0])
    for line_no, row in enumerate(rows[1:], start=2):
        if len(row) != expected:
            warnings.append(f"Line {line_no}: expected {expected} columns, found {len(row)}.")
    return warnings
