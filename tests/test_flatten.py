from datafmt.flatten import flatten_dict, normalize_for_csv, unflatten_dict


def test_flatten_and_unflatten_nested_dict():
    source = {"service": {"name": "api", "ports": {"http": 8080}}, "active": True}
    flat = flatten_dict(source)
    assert flat == {"service.name": "api", "service.ports.http": 8080, "active": True}
    assert unflatten_dict(flat) == source


def test_flatten_scalar_list_and_object_list():
    source = {"tags": ["a", "b"], "items": [{"id": 1}, {"id": 2}]}
    flat = flatten_dict(source)
    assert flat["tags"] == "a,b"
    assert flat["items.0.id"] == 1
    assert flat["items.1.id"] == 2


def test_normalize_for_csv_handles_dict_and_list():
    assert normalize_for_csv({"a": {"b": 1}}) == [{"a.b": 1}]
    assert normalize_for_csv([{"id": 1}, {"id": 2}]) == [{"id": 1}, {"id": 2}]
    assert normalize_for_csv([1, 2]) == [{"value": 1}, {"value": 2}]
