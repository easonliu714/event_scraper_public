#!/usr/bin/env python3
"""Existing synthetic EventList fixture: exact local XML record clock regression."""
import ast
import re
import sys
from datetime import datetime, timezone
from xml.etree import ElementTree as ET

EVENT_ID = "Event_A15010000H_999999"
LIST = """<EventList xmlns="https://media.taiwan.net.tw/standard/schema/2.0">
      <UpdateTime>2026-12-12T08:00:00+08:00</UpdateTime>
      <Events><Event><EventID>Event_A15010000H_999999</EventID>
      <EventName>測試市集</EventName><StartDateTime>2026-12-13T10:00:00+08:00</StartDateTime>
      <EndDateTime>2026-12-13T15:45:00+08:00</EndDateTime>
      <EventStatus>EventScheduled</EventStatus><UpdateTime>2026-12-11T08:00:00+08:00</UpdateTime>
      <PostalAddress><City>臺北市</City><Town>中正區</Town><StreetAddress>測試路1號</StreetAddress></PostalAddress>
      </Event></Events></EventList>""".encode()

def audit(event, _args):
    if event.startswith(("socket.", "subprocess.", "sqlite3.connect")):
        raise RuntimeError("unexpected side effect " + event)

def run(source):
    names = {"_ce_has_visible_label","utc", "_tourism_list_record"}
    tree = ast.parse(source)
    keep = [n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name in names]
    assert {n.name for n in keep} == names
    env = {"re": re, "datetime": datetime, "timezone": timezone}
    exec(compile(ast.Module(body=keep, type_ignores=[]), "<exact source subset>", "exec"), env)
    parse = env["_tourism_list_record"]
    stamps = {"start": "2026-12-13T10:00:00+08:00",
              "end": "2026-12-13T15:45:00+08:00",
              "updated": "2026-12-11T08:00:00+08:00",
              "list_updated": "2026-12-12T08:00:00+08:00"}
    fields = {"start":"StartDateTime","end":"EndDateTime","updated":"UpdateTime","list_updated":"UpdateTime"}
    cases = [("original", "start", stamps["start"], "2026-12-13T02:00:00+00:00"),
             ("minutes","start","2026-12-13T10:00+08:00","2026-12-13T02:00:00+00:00"),
             ("micros","start","2026-12-13T10:00:00.123456+08:00","2026-12-13T02:00:00.123456+00:00"),
             ("UTC Z","end","2026-12-13T07:45:00Z","2026-12-13T07:45:00+00:00"),
             ("negative offset","start","2026-12-13T02:00:00-05:30","2026-12-13T07:30:00+00:00"),
             ("positive offset","start","2026-12-13T07:45:00+05:45","2026-12-13T02:00:00+00:00")]
    for field, original in stamps.items():
        cases.append((field + " offset-minute overflow", field, original[:-5] + "08:60", None))
    for name, value in [("offset-hour overflow","2026-12-13T10:00:00+24:00"),
                        ("unknown offset","2026-12-13T10:00:00-00:00"),
                        ("offset second precision","2026-12-13T10:00:00+08:00:01"),
                        ("offset absent","2026-12-13T10:00:00"),
                        ("impossible day","2026-02-30T10:00:00+08:00"),
                        ("hour overflow","2026-12-13T24:00:00+08:00"),
                        ("minute overflow","2026-12-13T10:60:00+08:00"),
                        ("second overflow","2026-12-13T10:00:60+08:00")]:
        cases.append((name,"start",value,None))
    passed = 0
    for name, field, value, expected in cases:
        raw = LIST.replace(stamps[field].encode(), value.encode())
        try:
            rec = parse(raw, EVENT_ID)
            ok = expected is not None and rec[field].isoformat() == expected
            if ok:
                ok = rec["title"] == "測試市集" and rec["venue"] == "臺北市中正區測試路1號" and rec["status"] == "EventScheduled"
                ok = ok and all(rec[k].isoformat() == env["utc"](v).isoformat()
                                for k,v in stamps.items() if k != field)
        except ValueError as exc:
            ok = expected is None
            if not ok:
                print("unexpected clock rejection", str(exc))
        passed += ok
        print(("PASS " if ok else "FAIL ") + name)
    print(f"TOURISM_XML_CLOCK {passed}/{len(cases)}")
    return passed == len(cases)

if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Usage: test_tourism_xml_clock_offline.py <source.py>")
    with open(sys.argv[1], encoding="utf-8") as f:
        source = f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
