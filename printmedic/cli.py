"""Read-only command-line interface for scripting and support: inventory, probe, diagnose, export.

The CLI never performs repairs; those require the interactive consent flow in the desktop app.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from printmedic import __version__
from printmedic.app_core import AppCore
from printmedic.core.cancel import CancelToken
from printmedic.core.models import Device
from printmedic.core.validation import ValidationError
from printmedic.diagnostics.catalog import render
from printmedic.diagnostics.checks import CATEGORIES, SYMPTOMS
from printmedic.i18n import set_language, tr
from printmedic.network.probe import interpret
from printmedic.services import reports
from printmedic.services.history import session_to_dict
from printmedic.services.settings import Settings


def _device_dict(d: Device) -> dict[str, Any]:
    q = d.queue
    return {
        "id": d.device_id, "name": d.display_name, "vendor": d.vendor_name, "model": d.model,
        "connection": d.connection.value, "host": d.host,
        "queue": None if q is None else {"state": q.state.value, "flags": q.status_flags, "driver": q.driver,
                                         "port": q.port, "default": q.is_default, "jobs": len(q.jobs)},
        "usb": None if d.usb is None else {"instance_id": d.usb.instance_id, "driver_missing": d.usb.driver_missing},
    }


def main(argv: list[str] | None = None, core: AppCore | None = None) -> int:
    p = argparse.ArgumentParser(prog="printmedic-cli", description="PrintMedic read-only CLI")
    p.add_argument("--lang", choices=("en", "pl"), default="en")
    p.add_argument("--version", action="version", version=f"PrintMedic {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)
    inv = sub.add_parser("inventory", help="list printers, ports, drivers and USB devices")
    inv.add_argument("--json", action="store_true", help="print JSON instead of a table")
    pr = sub.add_parser("probe", help="check printing ports and IPP on a host")
    pr.add_argument("host")
    dg = sub.add_parser("diagnose", help="run all diagnostic checks")
    dg.add_argument("--symptom", action="append", default=[], choices=SYMPTOMS)
    dg.add_argument("--category", action="append", choices=CATEGORIES,
                    help="run only checks in this category (repeatable)")
    dg.add_argument("--printer", metavar="QUEUE", help="diagnose only this installed printer queue")
    dg.add_argument("--export", type=Path, help="write a redacted report (.md/.html/.json)")
    dg.add_argument("--no-redact", action="store_true")
    dg.add_argument("--json", action="store_true", help="print findings as JSON")
    args = p.parse_args(argv)
    set_language(args.lang)

    core = core or AppCore(settings=Settings(language=args.lang))
    if args.cmd == "inventory":
        devices = core.refresh()
        if args.json:
            print(json.dumps([_device_dict(d) for d in devices], indent=2, ensure_ascii=False))
            return 0
        for d in devices:
            state = d.queue.state.value if d.queue else ("driver missing" if d.usb and d.usb.driver_missing else "-")
            print(f"{d.display_name:<48} {d.vendor_name:<10} {d.connection.value:<8} {state:<18} "
                  f"{d.host or ''}")
        return 0
    if args.cmd == "probe":
        try:
            res = core.probe(args.host)
        except ValidationError as exc:
            print(f"printmedic-cli: invalid host {args.host!r} ({exc})", file=sys.stderr)
            return 2
        print(json.dumps({"host": res.host, "addresses": res.addresses, "dns_error": res.dns_error,
                          "ports": {str(k): v.value for k, v in res.ports.items()},
                          "verdict": interpret(res),
                          "ipp": None if not res.ipp else {"uri": res.ipp.uri, "state": res.ipp.state,
                                                           "reasons": res.ipp.state_reasons,
                                                           "model": res.ipp.make_and_model}}, indent=2))
        return 0
    target = None
    if args.printer:
        target = "queue:" + args.printer
        if core.device(target) is None and not any(d.device_id == target for d in core.refresh()):
            print(f"printmedic-cli: no printer queue named {args.printer!r}", file=sys.stderr)
            return 2
    session = core.diagnose(target=target, categories=args.category, symptoms=args.symptom, cancel=CancelToken())
    if args.json:
        findings = [{**f.to_dict(), "title": render(f.code, args.lang, f.params)["title"]} for f in session.findings]
        print(json.dumps({"session_id": session.session_id, "summary": session.summary, "findings": findings,
                          "errors": session.errors}, indent=2, ensure_ascii=False))
    else:
        for f in session.findings:
            t = render(f.code, args.lang, f.params)
            print(f"[{f.certainty.value:<9}] [{f.severity.name:<8}] {f.code:<15} {t['title']}")
            for e in f.evidence:
                print(f"      - {e.fact}  ({e.source}, {e.origin.value})")
        if not session.findings:
            print(tr("diag.no_findings"))
    if args.export:
        rep = reports.build_report([session_to_dict(session)], [], lang=args.lang, tr=tr, redact=not args.no_redact)
        reports.export(rep, args.export, tr)
        print(f"report written to {args.export}", file=sys.stderr if args.json else sys.stdout)
    return 1 if any(f.certainty.value == "confirmed" and f.severity >= 3 for f in session.findings) else 0


if __name__ == "__main__":
    sys.exit(main())
