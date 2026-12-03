import json

import pytest

from printmedic.cli import main


def test_inventory_lists_simulated_queues(core, capsys):
    assert main(["inventory"], core=core) == 0
    out = capsys.readouterr().out
    assert "SIM HP OfficeJet Pro 9010" in out and "paused" in out


def test_probe_prints_json(core, capsys):
    assert main(["probe", "198.51.100.80"], core=core) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["host"] == "198.51.100.80" and data["verdict"] == "ipp_ok"


def test_probe_rejects_invalid_host(core, capsys):
    assert main(["probe", "$(calc)"], core=core) == 2
    assert "invalid host" in capsys.readouterr().err


def test_diagnose_exit_code_and_export(core, tmp_path, capsys):
    report = tmp_path / "r.json"
    assert main(["diagnose", "--symptom", "blank_pages", "--export", str(report)], core=core) == 1
    assert "PM-Q-001" in capsys.readouterr().out
    data = json.loads(report.read_text(encoding="utf-8"))
    assert data["redacted"] is True and data["sessions"][0]["findings"]


def test_unknown_symptom_is_rejected(core):
    with pytest.raises(SystemExit) as exc:
        main(["diagnose", "--symptom", "blank_page"], core=core)
    assert exc.value.code == 2


def test_inventory_json(core, capsys):
    assert main(["inventory", "--json"], core=core) == 0
    devices = {d["name"]: d for d in json.loads(capsys.readouterr().out)}
    hp = devices["SIM HP OfficeJet Pro 9010"]
    assert hp["queue"]["state"] == "paused" and hp["connection"]


def test_diagnose_json_stays_parseable_with_export(core, tmp_path, capsys):
    assert main(["diagnose", "--json", "--export", str(tmp_path / "r.md")], core=core) == 1
    out = capsys.readouterr()
    data = json.loads(out.out)
    assert "report written" in out.err
    q001 = next(f for f in data["findings"] if f["code"] == "PM-Q-001")
    assert q001["certainty"] == "confirmed" and q001["title"] and q001["evidence"]
    assert data["summary"]["total"] == len(data["findings"])


def test_diagnose_category_limits_checks(core, capsys):
    assert main(["diagnose", "--json", "--category", "service", "--category", "defaults"], core=core) == 0
    codes = {f["code"] for f in json.loads(capsys.readouterr().out)["findings"]}
    assert codes == {"PM-DEF-001"}


def test_diagnose_single_printer(core, capsys):
    assert main(["diagnose", "--json", "--printer", "SIM Canon PIXMA TS5350", "--symptom", "faded"],
                core=core) == 0
    targets = {f["target"] for f in json.loads(capsys.readouterr().out)["findings"]}
    assert targets == {"SIM Canon PIXMA TS5350"}


def test_diagnose_unknown_printer(core, capsys):
    assert main(["diagnose", "--printer", "No Such Printer"], core=core) == 2
    assert "no printer queue" in capsys.readouterr().err
