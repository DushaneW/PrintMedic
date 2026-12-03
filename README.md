# PrintMedic

[![CI](https://github.com/DushaneW/PrintMedic/actions/workflows/ci.yml/badge.svg)](https://github.com/DushaneW/PrintMedic/actions/workflows/ci.yml)

A Windows desktop tool for finding out why a printer does not print, and fixing the parts that
can be fixed from the PC. It reads the Windows print subsystem, talks to network printers over
IPP/IPPS, finds them with mDNS/DNS-SD and WS-Discovery, and shows every finding with the evidence
behind it.

Repairs are never applied silently. Each one shows a preview of what will change, waits for the
user to confirm, then re-reads the system state and reports whether the fix actually took.

## What it checks

- Print Spooler service state and start type
- queue state: paused, "Use printer offline", error and user-intervention flags
- stuck and errored print jobs
- missing ports and drivers, driver/device vendor mismatches, duplicate queues
- USB printers with no driver or a PnP problem code
- network reachability of each printer host, limited to the printing ports
  (631, 443, 9100, 515, 80 and the port configured on the queue)
- network adapters stuck on a self-assigned 169.254.x.x address
- printer state, state reasons, job acceptance and supply levels reported over IPP
- user-reported symptoms (blank pages, streaks, paper jam, ...), which are matched against
  the evidence and never reported as more certain than the evidence allows

## What it can fix

From the PC, after confirmation: resume a paused queue, turn off "Use printer offline", set the
default printer, remove one job or clear a queue, restart the Print Spooler (asks for elevation),
print a test page, and add a printer as an IPP queue when the existing port no longer works.

Physical problems (jams, empty cartridges, open covers) and maintenance (head cleaning,
alignment) get step-by-step instructions instead. None of the supported vendors document an
interface a third-party app may use for those.

## Limits

- Windows 10 and 11 only. There is no CUPS or macOS adapter.
- Supply levels are shown only when the printer reports them over IPP. USB printers usually
  don't.
- No telemetry and no internet access. The only external pages it opens are a fixed list of
  vendor support sites, in the browser, when the user asks.

Settings, history and the log file live in `%LOCALAPPDATA%\PrintMedic`. Set `PRINTMEDIC_DATA_DIR`
to use another folder.

## Running it

Python 3.12 or newer:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m printmedic
```

## Command-line interface

`printmedic-cli` is read-only. It never repairs anything; that needs the consent dialog in the
desktop app.

```powershell
printmedic-cli inventory
printmedic-cli probe 192.168.1.40
printmedic-cli diagnose --symptom blank_pages --export report.html
printmedic-cli diagnose --printer "Office Laser" --category queues --category jobs
printmedic-cli --lang pl diagnose
```

`inventory` and `diagnose` take `--json` for scripting. `--symptom` and `--category` can be
repeated; `printmedic-cli diagnose --help` lists the accepted values.

`--export` writes Markdown, HTML or JSON depending on the file extension. Usernames, the
computer name, IP and MAC addresses, serial numbers and document names are redacted unless you
pass `--no-redact`.

`diagnose` exits with 1 when it confirms a fault of high severity or worse, 0 otherwise.
Invalid arguments, an invalid host or an unknown printer name exit with 2.

## Development

```powershell
.venv\Scripts\python -m pytest -q
.venv\Scripts\python -m ruff check printmedic tests
.venv\Scripts\python -m mypy
```

Most tests run against a simulated print subsystem. On Windows,
`tests/test_windows_adapter.py::test_real_windows_inventory_is_readable` also reads the real
spooler (read-only); it is skipped elsewhere.

To build a standalone folder with `PrintMedic.exe`:

```powershell
.venv\Scripts\python -m pip install -e ".[package]"
.venv\Scripts\pyinstaller --noconfirm packaging/printmedic.spec
```

## License

MIT. Runtime dependencies: Qt for Python / PySide6 (LGPL-3.0) and python-zeroconf (LGPL-2.1).
