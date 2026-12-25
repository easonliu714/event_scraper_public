#!/usr/bin/env python3
"""Candidate row/field observation provenance, pure existing example shape."""
import ast
import copy
import sys
from datetime import datetime
from urllib.parse import urlparse

def audit(event,_args):
    if event.startswith(("socket.","subprocess.","sqlite3.connect")):
        raise RuntimeError("unexpected side effect "+event)

def run(source):
    tree=ast.parse(source)
    names={"_https","normalize_record"}
    constants={"REVIEW_SCOPE","REQUIRED"}
    keep=[];seen=set()
    for n in tree.body:
        if isinstance(n,ast.FunctionDef) and n.name in names:
            keep.append(n);seen.add(n.name)
        elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in constants:
            keep.append(n);seen.add(n.targets[0].id)
    assert seen==names|constants
    env={"datetime":datetime,"urlparse":urlparse}
    exec(compile(ast.Module(body=keep,type_ignores=[]),"<exact source subset>","exec"),env)
    def example():
        url="https://example.org/events/1234"
        stamp="2026-11-01T17:00:00+08:00"
        return {"title":"測試演出 2026","url":url,"platform":"KKTIX",
                "type":"音樂會/演唱會","scraped_at":stamp,"date":"2026-11-21 19:30",
                "_candidate":{"record_id":"A-01-1234","scope":env["REVIEW_SCOPE"],
                    "decision":"REVIEW","platform_id":"01","source_event_id":"1234",
                    "source_class":"A","sources":[url],"hold_reasons":["Session UNKNOWN"],
                    "golden_accepted":False,"formal_field_pass":False,"published":False,
                    "field_evidence":{"date":{"value":"2026-11-21 19:30","source":url,
                        "observed_at":stamp,"role":"EVENT_DATE","decision":"REVIEW"}}}}
    cases=[]
    for stamp in ["2026-11-01T17:00:00+08:00","2026-11-01T09:00:00Z",
                  "2024-02-29T09:00Z","2026-11-01T09:00:00.123456-05:30",
                  "2026-11-01 09:00:00+05:45","2026-11-01T09:00:00+0800",
                  "2026-11-01T09:00:00+08","2026-11-01T09:00:00-0530","2026-11-01T09:00:00+00"]:
        cases.extend((("row",stamp,True),("field",stamp,True)))
    for stamp in ["2026-11-01T09:00:00+08:60","2026-11-01T09:00:00-00:60",
                  "2026-11-01T09:00:00+08:00:30","2026-11-01T09:00:00+0860",
                  "2026-11-01T09:00:00-00:00","2026-11-01T09:00:00-0000","2026-11-01T09:00:00-00",
                  "2026-11-01X09:00:00Z","2026-11-01T09:00:00.1234567Z",
                  "2026-11-01T24:00:00Z","2026-02-29T09:00:00Z",
                  "2026-11-01T09:00:00",None]:
        cases.extend((("row",stamp,False),("field",stamp,False)))
    passed=0
    for axis,stamp,valid in cases:
        raw=example()
        if axis=="row": raw["scraped_at"]=stamp
        else: raw["_candidate"]["field_evidence"]["date"]["observed_at"]=stamp
        before=copy.deepcopy(raw)
        row,reasons=env["normalize_record"](raw)
        ok=raw==before
        if axis=="row" and not valid:
            ok=ok and row is None and reasons==["OBSERVATION_TIME_UNVERIFIED"]
        else:
            ok=ok and not reasons and row is not None
            if row:
                meta=row["_candidate"]
                ok=ok and not meta["published"] and not meta["golden_accepted"] and not meta["formal_field_pass"]
                ok=ok and row["scraped_at"]==before["scraped_at"]
                if valid:
                    ok=ok and row["date"]==before["date"] and meta["field_evidence"]["date"]["observed_at"]==before["_candidate"]["field_evidence"]["date"]["observed_at"]
                else:
                    ok=ok and row["date"]=="未確認" and "date" not in meta["field_evidence"] and "FIELD_DATE_PROVENANCE_HOLD" in meta["hold_reasons"]
        passed+=ok
        print(("PASS " if ok else "FAIL ")+axis+" "+repr(stamp))
    print(f"CANDIDATE_OBSERVATION_TIMESTAMP {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("Usage: test_candidate_observation_timestamp_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f: source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
