#!/usr/bin/env python3
"""Synthetic exact historical prior role binding, no source/archived replay or persistence."""
import ast
import copy
import sys
from collections import Counter
from datetime import datetime,timezone
from types import SimpleNamespace
from urllib.parse import urlparse,urlsplit

def audit(event,_args):
    if event.startswith(("socket.","subprocess.","sqlite3.connect")):raise RuntimeError("unexpected side effect "+event)

def subset(source,funcs,consts,env):
    tree=ast.parse(source);keep=[];seen=set()
    for n in tree.body:
        if isinstance(n,ast.FunctionDef) and n.name in funcs:
            keep.append(n);seen.add(n.name)
        elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in consts:
            keep.append(n);seen.add(n.targets[0].id)
    assert seen==funcs|consts,(funcs|consts)-seen
    exec(compile(ast.Module(body=keep,type_ignores=[]),"<exact source subset>","exec"),env)
    return env

def run(source,core_source,archive_source):
    core=subset(core_source,{"_https","normalize_record","build_candidate_dataset"},
                {"REVIEW_SCOPE","REQUIRED","MAX_ROWS"},
                {"Counter":Counter,"datetime":datetime,"urlparse":urlparse})
    archived=subset(archive_source,{"validate_archived_prior"},{"HOLD","LIST","SOURCE_CLASS","HOLDS","SPECS"},
                   {"datetime":datetime,"timezone":timezone})
    env=subset(source,{"utc","validate_prior_binding"},{"REGISTRY","HISTORICAL_REPLAY_END_UTC"},
        {"datetime":datetime,"timezone":timezone,"urlsplit":urlsplit,
         "tainex":SimpleNamespace(LIST="https://www.tainex.com.tw/event",
            DETAIL="https://www.tainex.com.tw/event/691",TITLE="2026臺灣國際食品暨設備展"),
         "famiticket":SimpleNamespace(LIST="https://www.famiticket.com.tw/Home",
            DETAIL="https://www.famiticket.com.tw/Home/Activity/Info/MABvAE4ALwBxAEkAcQB3ADkAawB0AHUASgBlAGwAZwA3AGkAOQBsAEwATwBsAHIAOQBpADIANQBuAEkAcQBmAHYAZwBOADAAegBlAE0AQQBtAEwAZwA9AA2",
            TITLE="2026TECA台北國際音響大展｜超越雙11音響週年慶"),
         "validate_archived_prior":archived["validate_archived_prior"],"NATIVE_AUDIT_CLASS":archived["SOURCE_CLASS"]})
    now=env["utc"]("2026-11-10T07:55:00Z")
    raw=[]
    # Exact constructor field shape and registered constants; no inspect_one invocation.
    for spec in env["REGISTRY"].values():
        mod=spec["module"];eid=urlsplit(mod.DETAIL).path[len("/"+spec["namespace"]+"/"):]
        raw.append({"title":mod.TITLE,"url":mod.DETAIL,"platform":spec["platform"],"type":"展覽",
            "scraped_at":spec["replay_clock"],"date":"未確認","location":"未確認","price":"未確認",
            "_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW_WITH_HOLD",
             "platform_id":spec["platform_id"],"source_event_id":eid,
             "record_id":spec["platform_id"]+":"+spec["namespace"]+":"+eid,
             "source_class":"HISTORICAL_SOURCE_READER_REPLAY","sources":[mod.LIST,mod.DETAIL],
             "hold_reasons":["SOURCE_READER_NOT_INDEPENDENT_NATIVE_ATTESTATION",
             "HISTORICAL_OBSERVATION_NOT_CURRENT_SOURCE","EXHIBITION_PERIOD_NOT_SHOW_START",
             "TICKET_SESSION_AND_GENERAL_MIN_PRICE_NOT_ACCEPTED"],"field_evidence":{},
             "formal_field_pass":False,"golden_accepted":False,"published":False,"ticket_session_id":None,"inventory":None}})
    # Same archived constructor geometry, but no raw receipt replay or real archive access.
    for eid,spec in archived["SPECS"].items():
        raw.append({"title":spec["title"],"url":"https://www.tainex.com.tw/event/"+eid,"platform":"台北南港展覽館",
             "type":"展覽","scraped_at":spec["stamp"],"date":"未確認","location":"未確認","price":"未確認",
             "_candidate":{"scope":"CANDIDATE_PREVIEW_ONLY","decision":"REVIEW_WITH_HOLD","platform_id":"TAINEX",
              "source_event_id":eid,"record_id":"TAINEX:event:"+eid,"source_class":archived["SOURCE_CLASS"],
              "sources":list(spec["sources"]),"hold_reasons":archived["HOLDS"]+(["LIST_EDGE_NOT_ATTESTED_IN_SAME_NATIVE_RUN"] if eid=="690" else []),
              "field_evidence":{},"formal_field_pass":False,"golden_accepted":False,"published":False,"ticket_session_id":None,"inventory":None}})
    passed=total=0
    for original in raw:
        canonical,report=core["build_candidate_dataset"]([original])
        assert report["previewRows"]==1 and report["rejectedRows"]==0
        canonical=canonical[0];rid=canonical["_candidate"]["record_id"]
        for name,field,value,accepted,roundtrip in [
            ("exact prior",None,None,True,True),
            ("bare review","decision","REVIEW",False,True),
            ("invalid scope","scope","FORMAL",False,False),
            ("invalid decision","decision","PASS",False,False),
            ("wrong source id","source_event_id","wrong",False,True)]:
            row=copy.deepcopy(canonical)
            if field:row["_candidate"][field]=value
            before=copy.deepcopy(row);total+=1
            rows,report=core["build_candidate_dataset"]([row])
            ok=(len(rows)==1 and rows[0]==row)==roundtrip
            # Do not call plan; directly verify exact binding regardless of generic status.
            try:
                env["validate_prior_binding"](row,now);bound=True
            except ValueError:bound=False
            ok=ok and bound==accepted and before==row and report["published"]==0
            passed+=ok;print(("PASS " if ok else "FAIL ")+rid+" "+name)
    print(f"HISTORICAL_PRIOR_HOLD_ROLE {passed}/{total}")
    return passed==total

if __name__=="__main__":
    if len(sys.argv)!=4:raise SystemExit("Usage: test_historical_prior_hold_role_offline.py <multisource> <core> <bridge>")
    sources=[]
    for path in sys.argv[1:]:
        with open(path,encoding="utf-8") as f:sources.append(f.read())
    sys.addaudithook(audit)
    sys.exit(0 if run(*sources) else 1)
