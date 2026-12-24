# data-format-cli

[![CI](https://github.com/fegadetejal99/data-format-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/fegadetejal99/data-format-cli/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.9%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A fast, minimal CLI to **convert, validate, query, and structurally diff** `JSON`, `YAML`, and `CSV` files — even **across different formats** (for example, diffing a `.yaml` config against a `.json` config or matching CSV rows by `id`).

Only one runtime dependency (`PyYAML`). Everything else uses the Python standard library.

## One-Line Install

```bash
pipx install git+https://github.com/fegadetejal99/data-format-cli.git
```

Or with `pip`:

```bash
pip install git+https://github.com/fegadetejal99/data-format-cli.git
```

## Quick Examples

### 1. Convert between formats (and pipes)
```bash
# YAML -> sorted JSON
datafmt convert examples/config-v1.yaml --to json --sort-keys

# Nested JSON -> flat CSV (with dot-separated headers)
datafmt convert examples/config-v2.json out.csv

# CSV -> typed nested JSON
datafmt convert examples/users.csv --to json --infer-types

# Read from stdin
cat examples/config-v1.yaml | datafmt convert - --from yaml --to json --compact
```

### 2. Cross-format structural diff
```bash
datafmt diff examples/config-v1.yaml examples/config-v2.json --ignore-order
```
Output:
```text
~ features.retries: 2 -> 3
+ features.tracing: true
~ port: 8080 -> 9090

Summary: 1 added, 0 removed, 2 changed.
```

CI & PR-friendly options:
```bash
# Output a Markdown table for PR comments
datafmt diff old.yaml new.json --format markdown

# Output machine-readable JSON and exit 1 if changes exist
datafmt diff old.yaml new.json --format json --exit-code

# Match CSV or list-of-object rows by a key column instead of array index
datafmt diff users-old.csv users-new.csv --key id

# Ignore volatile fields with glob patterns
datafmt diff a.json b.json --ignore "metadata.*" --ignore "updatedAt"
```

### 3. Validate syntax & CSV column consistency
```bash
datafmt validate examples/config-v1.yaml
datafmt validate examples/users.csv
```

### 4. Query a nested value by dot path
```bash
datafmt get examples/config-v2.json features.retries
# 3

datafmt get examples/users.csv 0.name
# Alice
```

## Exit Codes

| Code | Meaning |
| --- | --- |
| `0` | Success (or no differences found with `diff --exit-code`) |
| `1` | Differences found (`diff --exit-code`) or CSV consistency warnings (`validate`) |
| `2` | Invalid input, missing file, or syntax error |

## Local Development

```bash
git clone https://github.com/fegadetejal99/data-format-cli.git
cd data-format-cli
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
pytest -v
```

## License

MIT — see [LICENSE](./LICENSE).
