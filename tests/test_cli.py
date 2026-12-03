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
