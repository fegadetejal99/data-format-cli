"""Command-line interface for datafmt (JSON, YAML, CSV converter and structural diff)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Optional, Sequence

from datafmt import __version__
from datafmt.diff import compute_diff, format_diff_json, format_diff_markdown, format_diff_text
from datafmt.io_utils import (
    DataFormatError,
    detect_format,
    dump_data,
    get_by_path,
    load_file,
    validate_csv_consistency,
)


def _read_stdin_if_needed(*paths: str) -> Optional[str]:
    if "-" in paths:
        return sys.stdin.read()
    return None


def _cmd_convert(args: argparse.Namespace) -> int:
    stdin_text = _read_stdin_if_needed(args.input)
    data, _ = load_file(
        args.input,
        fmt=args.from_fmt,
        infer_types=args.infer_types,
        unflatten=args.unflatten,
        delimiter=args.delimiter,
        stdin_text=stdin_text,
    )

    output_target = args.output or "-"
    target_fmt = detect_format(output_target, explicit=args.to_fmt)
    rendered = dump_data(
        data,
        target_fmt,
        pretty=not args.compact,
        indent=args.indent,
        sort_keys=args.sort_keys,
        flatten=not args.no_flatten,
        delimiter=args.delimiter,
    )

    if output_target == "-":
        sys.stdout.write(rendered)
    else:
        Path(output_target).write_text(rendered, encoding="utf-8")
    return 0


def _cmd_diff(args: argparse.Namespace) -> int:
    stdin_text = _read_stdin_if_needed(args.left, args.right)
    left_data, _ = load_file(
        args.left,
        fmt=args.left_fmt,
        infer_types=args.infer_types,
        unflatten=args.unflatten,
        stdin_text=stdin_text if args.left == "-" else None,
    )
    right_data, _ = load_file(
        args.right,
        fmt=args.right_fmt,
        infer_types=args.infer_types,
        unflatten=args.unflatten,
        stdin_text=stdin_text if args.right == "-" else None,
    )

    entries = compute_diff(
        left_data,
        right_data,
        ignore_order=args.ignore_order,
        ignore_paths=tuple(args.ignore or ()),
        list_key=args.key,
    )

    if args.output_format == "json":
        sys.stdout.write(format_diff_json(entries))
    elif args.output_format == "markdown":
        sys.stdout.write(format_diff_markdown(entries))
    else:
        use_color = sys.stdout.isatty() and not args.no_color
        sys.stdout.write(format_diff_text(entries, use_color=use_color))

    if args.exit_code and entries:
        return 1
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    stdin_text = _read_stdin_if_needed(args.input)
    fmt = detect_format(args.input, explicit=args.from_fmt)
    if args.input == "-":
        raw_text = stdin_text or ""
    else:
        file_path = Path(args.input)
        if not file_path.exists():
            raise DataFormatError(f"File not found: {args.input}")
        raw_text = file_path.read_text(encoding="utf-8")

    load_file(args.input, fmt=fmt, stdin_text=raw_text if args.input == "-" else None)
    if fmt == "csv":
        issues = validate_csv_consistency(raw_text)
        if issues:
            for issue in issues:
                sys.stderr.write(f"WARN: {issue}\n")
            return 1
    sys.stdout.write(f"OK: {args.input} is valid {fmt.upper()}.\n")
    return 0


def _cmd_get(args: argparse.Namespace) -> int:
    stdin_text = _read_stdin_if_needed(args.input)
    data, _ = load_file(
        args.input,
        fmt=args.from_fmt,
        infer_types=args.infer_types,
        stdin_text=stdin_text,
    )
    value = get_by_path(data, args.path)
    if isinstance(value, (dict, list)):
        sys.stdout.write(json.dumps(value, indent=2, ensure_ascii=False) + "\n")
    elif value is None:
        sys.stdout.write("null\n")
    elif isinstance(value, bool):
        sys.stdout.write(f"{str(value).lower()}\n")
    else:
        sys.stdout.write(f"{value}\n")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="datafmt",
        description="Convert, validate, query, and structurally diff JSON, YAML, and CSV files.",
    )
    parser.add_argument("-V", "--version", action="version", version=f"%(prog)s {__version__}")

    subparsers = parser.add_subparsers(dest="command", required=True)

    # convert
    p_conv = subparsers.add_parser("convert", help="Convert between JSON, YAML, and CSV.")
    p_conv.add_argument("input", help="Input file path (or '-' for stdin).")
    p_conv.add_argument("output", nargs="?", help="Output file path (defaults to stdout).")
    p_conv.add_argument("--from", dest="from_fmt", help="Explicit input format (json|yaml|csv).")
    p_conv.add_argument("--to", dest="to_fmt", help="Explicit output format (json|yaml|csv).")
    p_conv.add_argument("--compact", action="store_true", help="Minify JSON output.")
    p_conv.add_argument("--indent", type=int, default=2, help="JSON indentation spaces (default: 2).")
    p_conv.add_argument("--sort-keys", action="store_true", help="Sort keys/columns alphabetically.")
    p_conv.add_argument("--no-flatten", action="store_true", help="Do not flatten nested objects for CSV.")
    p_conv.add_argument("--unflatten", action="store_true", help="Rebuild nested objects from dot keys in CSV.")
    p_conv.add_argument("--delimiter", default=".", help="Delimiter for flatten/unflatten (default: '.').")
    p_conv.add_argument("--infer-types", action="store_true", help="Infer numbers/booleans/nulls from CSV.")
    p_conv.set_defaults(func=_cmd_convert)

    # diff
    p_diff = subparsers.add_parser("diff", help="Structurally diff two files across formats.")
    p_diff.add_argument("left", help="Left (old) file path (or '-' for stdin).")
    p_diff.add_argument("right", help="Right (new) file path (or '-' for stdin).")
    p_diff.add_argument("--left-from", dest="left_fmt", help="Explicit format for left file.")
    p_diff.add_argument("--right-from", dest="right_fmt", help="Explicit format for right file.")
    p_diff.add_argument(
        "--format",
        dest="output_format",
        choices=("text", "json", "markdown"),
        default="text",
        help="Diff output format (default: text).",
    )
    p_diff.add_argument("--ignore-order", action="store_true", help="Ignore list element order.")
    p_diff.add_argument(
        "--ignore",
        action="append",
        help="Dot path or glob pattern to ignore (repeatable, e.g. 'metadata.timestamp').",
    )
    p_diff.add_argument(
        "--key",
        help="Match rows/objects in lists by this field name instead of array index (e.g. 'id').",
    )
    p_diff.add_argument("--infer-types", action="store_true", help="Infer scalar types when reading CSV.")
    p_diff.add_argument("--unflatten", action="store_true", help="Unflatten dot-key CSV rows before diffing.")
    p_diff.add_argument("--no-color", action="store_true", help="Disable ANSI colors in text output.")
    p_diff.add_argument("--exit-code", action="store_true", help="Exit 1 when differences are found.")
    p_diff.set_defaults(func=_cmd_diff)

    # validate
    p_val = subparsers.add_parser("validate", help="Validate JSON, YAML, or CSV syntax and structure.")
    p_val.add_argument("input", help="File path (or '-' for stdin).")
    p_val.add_argument("--from", dest="from_fmt", help="Explicit format (json|yaml|csv).")
    p_val.set_defaults(func=_cmd_validate)

    # get
    p_get = subparsers.add_parser("get", help="Query a value by dot path (e.g. 'services.api.port').")
    p_get.add_argument("input", help="File path (or '-' for stdin).")
    p_get.add_argument("path", help="Dot-separated lookup path.")
    p_get.add_argument("--from", dest="from_fmt", help="Explicit format (json|yaml|csv).")
    p_get.add_argument("--infer-types", action="store_true", help="Infer scalar types when reading CSV.")
    p_get.set_defaults(func=_cmd_get)

    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.func(args)
    except DataFormatError as exc:
        sys.stderr.write(f"error: {exc}\n")
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
