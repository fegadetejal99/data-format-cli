import json

from datafmt.cli import main


def test_cli_convert_yaml_to_json_and_diff(tmp_path, capsys):
    left = tmp_path / "config.yaml"
    right = tmp_path / "config.json"
    left.write_text("service: api\nport: 8080\n", encoding="utf-8")
    right.write_text(json.dumps({"service": "api", "port": 9090}), encoding="utf-8")

    rc = main(["convert", str(left), "--to", "json", "--sort-keys"])
    assert rc == 0
    out = capsys.readouterr().out
    assert json.loads(out) == {"port": 8080, "service": "api"}

    rc = main(["diff", str(left), str(right), "--format", "json", "--exit-code"])
    assert rc == 1
    diff_out = json.loads(capsys.readouterr().out)
    assert diff_out["summary"]["changed"] == 1


def test_cli_validate_and_get(tmp_path, capsys):
    sample = tmp_path / "users.csv"
    sample.write_text("id,email\n1,a@example.com\n2,b@example.com\n", encoding="utf-8")

    assert main(["validate", str(sample)]) == 0
    assert "valid CSV" in capsys.readouterr().out

    assert main(["get", str(sample), "1.email"]) == 0
    assert capsys.readouterr().out.strip() == "b@example.com"


def test_cli_diff_no_differences_returns_zero(tmp_path, capsys):
    a = tmp_path / "a.yaml"
    b = tmp_path / "b.json"
    a.write_text("k: v\n", encoding="utf-8")
    b.write_text('{"k": "v"}', encoding="utf-8")

    assert main(["diff", str(a), str(b), "--exit-code"]) == 0
    assert "No differences found." in capsys.readouterr().out


def test_cli_error_exit_code(capsys):
    assert main(["validate", "does-not-exist.json"]) == 2
    assert "File not found" in capsys.readouterr().err
