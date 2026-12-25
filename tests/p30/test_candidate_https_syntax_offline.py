#!/usr/bin/env python3
"""Candidate HTTPS URL evidence syntax, pure existing example shape."""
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
    valid=["https://example.org/events/1234","https://example.org:443/events/1234",
           "https://例子.example/活動/音樂?date=2026-11-21#票價",
           "HTTPS://example.org/events/hello%20world","https://example.org:8443/event?id=A%20B",
           "https://[::1]:443/events/1234"]
    invalid=[" https://example.org/events/1234","\x00https://example.org/events/1234",
             "https://example.org/ev\nents/1234","https://example.org/events/1234\t",
             "https://example.org/events/hello world","https://example.org/events/\u00a0hello",
             "https://example.org/events/\x7fhello","https://example.org/events/\x81hello",
             "https://example.org:abc/events/1234","https://example.org:65536/events/1234",
             "https://example.org:-1/events/1234","https://@example.org/events/1234",
             "https://:@example.org/events/1234","https://user@example.org/events/1234",
             "http://example.org/events/1234", "https:///events/1234"]
    passed=0;total=0
    for expected,values in ((True,valid),(False,invalid)):
        for url in values:
            for axis in ("bound row","extra receipt"):
                total+=1;raw=example()
                m=raw["_candidate"]
                if axis=="bound row":
                    raw["url"]=url;m["sources"]=[url];m["field_evidence"]["date"]["source"]=url
                else:
                    m["sources"].append(url)
                before=copy.deepcopy(raw)
                row,reasons=env["normalize_record"](raw)
                if expected:
                    ok=row is not None and not reasons and row["url"]==raw["url"]
                    ok=ok and row["date"]==raw["date"] and row["_candidate"]["sources"]==m["sources"]
                    ok=ok and row["_candidate"]["field_evidence"]["date"]["source"]==m["field_evidence"]["date"]["source"]
                    ok=ok and row["_candidate"]["published"] is False
                else:
                    desired=["INVALID_OFFICIAL_URL","OFFICIAL_SOURCE_EVIDENCE_MISSING"] if axis=="bound row" else ["OFFICIAL_SOURCE_EVIDENCE_MISSING"]
                    ok=row is None and reasons==desired
                ok=ok and raw==before
                passed+=ok;print(("PASS " if ok else "FAIL ")+axis+" "+repr(url))
    print(f"CANDIDATE_HTTPS_SYNTAX {passed}/{total}")
    return passed==total

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("Usage: test_candidate_https_syntax_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
