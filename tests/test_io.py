import pytest

from datafmt.io_utils import (
    DataFormatError,
    detect_format,
    dump_data,
    get_by_path,
    parse_text,
    validate_csv_consistency,
)


def test_detect_format():
    assert detect_format("a.json") == "json"
    assert detect_format("a.yaml") == "yaml"
    assert detect_format("a.yml") == "yaml"
    assert detect_format("a.csv") == "csv"
    assert detect_format("-", explicit="yml") == "yaml"
    with pytest.raises(DataFormatError):
        detect_format("-")
    with pytest.raises(DataFormatError):
        detect_format("a.txt")


def test_roundtrip_json_yaml_csv():
    data = [{"id": 1, "name": "alpha", "active": True}, {"id": 2, "name": "beta", "active": False}]
    yaml_text = dump_data(data, "yaml")
    assert parse_text(yaml_text, "yaml") == data

    csv_text = dump_data(data, "csv")
    parsed_csv = parse_text(csv_text, "csv", infer_types=True)
    assert parsed_csv == data

    json_text = dump_data(parsed_csv, "json", pretty=False)
    assert parse_text(json_text, "json") == data


def test_csv_unflatten_and_invalid_json():
    csv_text = "user.name,user.age\nAlice,30\n"
    rows = parse_text(csv_text, "csv", infer_types=True, unflatten=True)
    assert rows == [{"user": {"name": "Alice", "age": 30}}]

    with pytest.raises(DataFormatError, match="Invalid JSON"):
        parse_text("{bad json", "json")


def test_get_by_path():
    data = {"services": [{"name": "gateway", "port": 8081}]}
    assert get_by_path(data, "services.0.port") == 8081
    with pytest.raises(DataFormatError):
        get_by_path(data, "services.5.port")
    with pytest.raises(DataFormatError):
        get_by_path(data, "missing")


def test_validate_csv_consistency():
    assert validate_csv_consistency("a,b\n1,2\n3,4\n") == []
    issues = validate_csv_consistency("a,b\n1,2,3\n")
    assert len(issues) == 1
