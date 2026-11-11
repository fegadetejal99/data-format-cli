import json

from datafmt.diff import compute_diff, format_diff_json, format_diff_markdown, format_diff_text


def test_diff_detects_added_removed_changed():
    left = {"a": 1, "b": 2, "c": {"x": "old"}}
    right = {"a": 1, "c": {"x": "new"}, "d": 4}
    entries = compute_diff(left, right)
    assert [(e.kind, e.path) for e in entries] == [
        ("removed", "b"),
        ("changed", "c.x"),
        ("added", "d"),
    ]


def test_diff_bool_vs_int():
    entries = compute_diff({"flag": True}, {"flag": 1})
    assert len(entries) == 1
    assert entries[0].kind == "changed"


def test_diff_ignore_order_and_ignore_paths():
    left = {"ports": [80, 443], "meta": {"ts": "t1"}, "name": "api"}
    right = {"ports": [443, 80], "meta": {"ts": "t2"}, "name": "api"}
    entries = compute_diff(left, right, ignore_order=True, ignore_paths=("meta.*",))
    assert entries == []


def test_diff_lists_by_key():
    left = [{"id": "1", "role": "viewer"}, {"id": "2", "role": "admin"}]
    right = [{"id": "2", "role": "owner"}, {"id": "3", "role": "viewer"}]
    entries = compute_diff(left, right, list_key="id")
    assert [(e.kind, e.path) for e in entries] == [
        ("removed", "$[id=1]"),
        ("changed", "$[id=2].role"),
        ("added", "$[id=3]"),
    ]


def test_diff_formatters():
    entries = compute_diff({"a": 1}, {"a": 2, "b": 3})
    text = format_diff_text(entries, use_color=False)
    assert "~ a: 1 -> 2" in text
    assert "+ b: 3" in text

    md = format_diff_markdown(entries)
    assert "| Change | Path | Old | New |" in md

    parsed = json.loads(format_diff_json(entries))
    assert parsed["hasDifferences"] is True
    assert parsed["summary"] == {"added": 1, "removed": 0, "changed": 1}
