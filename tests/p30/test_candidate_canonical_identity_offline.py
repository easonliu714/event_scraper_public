#!/usr/bin/env python3
"""Existing candidate example: pure canonical identity validation only."""
import ast
import copy
import sys
from collections import Counter
from datetime import datetime
from urllib.parse import urlparse

def audit(event,_args):
    if event.startswith(("socket.","subprocess.","sqlite3.connect")):
        raise RuntimeError("unexpected side effect "+event)

def run(source):
    names={"_https","normalize_record","build_candidate_dataset"}
    constants={"REVIEW_SCOPE","REQUIRED","MAX_ROWS"}
    tree=ast.parse(source)
    keep=[];seen=set()
    for n in tree.body:
        if isinstance(n,ast.FunctionDef) and n.name in names:
            keep.append(n);seen.add(n.name)
        elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in constants:
            keep.append(n);seen.add(n.targets[0].id)
    assert seen==names|constants
    env={"Counter":Counter,"datetime":datetime,"urlparse":urlparse}
    exec(compile(ast.Module(body=keep,type_ignores=[]),"<exact source subset>","exec"),env)
    def example(id="A-01-1234",source="1234",platform="KKTIX"):
        return {
            "title":"測試演出 2026","url":"https://example.org/events/"+source,
            "platform":platform,"type":"音樂會/演唱會",
            "scraped_at":"2026-11-01T17:00:00+08:00",
            "date":"2026-11-21 19:30","location":"臺北市","price":"未確認",
            "_candidate":{"record_id":id,"scope":env["REVIEW_SCOPE"],"decision":"REVIEW",
                "platform_id":"01","source_event_id":source,"source_class":"A",
                "sources":["https://example.org/events/"+source],
                "hold_reasons":["票券 Session ID 未確認"],"golden_accepted":False,
                "formal_field_pass":False,"published":False,"ticket_session_id":None,"inventory":None}}
    build=env["build_candidate_dataset"]
    p="CANONICAL_PLATFORM_ID_UNKNOWN";s="SOURCE_ID_UNVERIFIED"
    def altered(field,value):
        e=example("second")
        e["_candidate"][field]=value
        return e
    cases=[("exact canonical",[example()],1,[]),
           ("exact duplicate",[example(),example("second")],1,["DUPLICATE_CANONICAL_ID"])]
    cross=example("B-05-1234","1234","OPENTIX")
    cross["_candidate"]["platform_id"]="05"
    cases.append(("cross-platform same event",[example(),cross],2,[]))
    cases.append(("distinct opaque event",[example(),example("third","001234")],2,[]))
    for field,value,reason in [
        ("platform_id"," 01",p),("platform_id","01 ",p),("platform_id","\t01",p),
        ("platform_id","01\u3000",p),("source_event_id"," 1234",s),("source_event_id","1234 ",s),
        ("source_event_id","\t1234",s),("source_event_id","1234\u3000",s),
        ("platform_id",None,p),("source_event_id",1234,s),("platform_id"," ",p),("source_event_id","",s)]:
        row=altered(field,value);cases.append((field+" "+repr(value)+" alone",[row],0,[reason]))
        cases.append((field+" "+repr(value)+" after canonical",[example(),row],1,[reason]))
        cases.append((field+" "+repr(value)+" before canonical",[row,example()],1,[reason]))
    passed=0
    for label,records,count,reasons in cases:
        before=copy.deepcopy(records)
        data,report=build(records)
        got=[x for row in report["rejected"] for x in row["reasons"]]
        ok=len(data)==count and got==reasons and records==before
        ok=ok and report["previewRows"]==count and report["formalFieldAccepted"]==0
        ok=ok and report["goldenAccepted"]==report["published"]==0
        ok=ok and report["releaseState"]=="HARD_HOLD_NO_PUBLICATION"
        if count:
            ok=ok and data[0]["_candidate"]["platform_id"]=="01" and data[0]["_candidate"]["source_event_id"]=="1234"
        passed+=ok
        print(("PASS " if ok else "FAIL ")+label)
    print(f"CANDIDATE_CANONICAL_IDENTITY {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2: raise SystemExit("Usage: test_candidate_canonical_identity_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f: source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
