#!/usr/bin/env python3
"""Existing synthetic NTPC CSV LIST-only required-label authority."""
import ast
import copy
import csv
import hashlib
import io
import re
import sys
from datetime import datetime, timedelta, timezone

def audit(event, _args):
    if event.startswith(("socket.", "subprocess.", "sqlite3.connect")):
        raise RuntimeError("unexpected side effect " + event)

def run(source):
    const = {"HOLD","_TOURISM_LIST_CAP","_TOURISM_DETAIL_CAP","_TOURISM_TZ","_TOURISM_LICENSE",
             "_NTPC_LIST","_NTPC_CATALOGUE","_NTPC_DETAIL","_NTPC_SITE_LICENSE","_NTPC_ID","_NTPC_HEADERS",
             "_OPEN_DATA_DETAIL_HOLDS"}
    funcs = {"utc","_tourism_match_hash","_open_data_detail_is_held","_mark_open_data_list_only",
             "_ntpc_day","_ntpc_candidate_review","_ce_has_visible_label"}
    tree = ast.parse(source)
    keep, seen = [], set()
    for n in tree.body:
        if isinstance(n,ast.FunctionDef) and n.name in funcs:
            keep.append(n)
            seen.add(n.name)
        elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in const:
            keep.append(n)
            seen.add(n.targets[0].id)
    assert seen == const | funcs, (const|funcs)-seen
    env = {"re":re,"datetime":datetime,"timedelta":timedelta,"timezone":timezone,"hashlib":hashlib}
    exec(compile(ast.Module(body=keep,type_ignores=[]),"<exact source subset>","exec"),env)
    eid="a"*32
    baseline = {"id":eid,"title":"合成展覽","activeDate":"12/01/2026",
                "activeEndDate":"12/30/2026","className":"藝文休閒","author":"新北市立圖書館",
                "place":"示範展覽室","address":"新北市板橋區測試路1號",
                "aboutUrl":env["_NTPC_DETAIL"]+eid,"modifiedDate":"2026-12-01",
                "people1Mail":"unused@example.invalid"}
    cases = [("original",{},True),("normal whitespace",{"title":" 合成  展覽 "},True),
             ("combining visible",{"title":"Cafe\u0301 展覽👩\u200d🎨"},True),
             ("actual symbol",{"place":"★"},True),("visible with filler",{"author":"\u2800圖書館"},True),
             ("optional fields absent",{"address":"","className":"","aboutUrl":""},True),
             ("author test office",{"author":"測試機關"},False),
             ("blank required",{"title":" "},False),("oversize required",{"place":"館"*301},False)]
    for field in ("title","place","author"):
        for name,value in (("zero width","\u200b\u200d"),("blank glyph","\u2800\u3164"),("marks","\u0301\ufe0f")):
            cases.append((field+" "+name,{field:value},False))
    passed=0
    for name,changes,accepted in cases:
        row=dict(baseline,**changes)
        original=copy.deepcopy(row)
        target=io.StringIO(newline="")
        w=csv.DictWriter(target,fieldnames=list(row))
        w.writeheader()
        w.writerow(row)
        raw=target.getvalue().encode()
        try:
            d=env["_ntpc_candidate_review"](listing=raw,list_url=env["_NTPC_LIST"]+"?page=0&size=100",
                  event_id=eid,list_sha256=hashlib.sha256(raw).hexdigest(),as_of=env["utc"]("2026-12-12T15:00:00+08:00"),
                  detail_hold="NOT_ATTEMPTED")
            out,=d["review_rows"]
            ok=accepted and out["title"]==" ".join(row["title"].split()) and out["location"]==" ".join(row["place"].split())
            ok=ok and out["_candidate"]["field_evidence"]["Title"]=="LIST_ONLY"
            ok=ok and d["release_state"]==env["HOLD"] and d["native_get"]==d["published_delta"]==0
            ok=ok and d["commit_permitted"] is False and d["source_ready"] is False
            ok=ok and row==original and b"unused@example.invalid" in raw
        except ValueError as exc:
            ok=not accepted and str(exc)=="NTPC_REQUIRED_FIELDS_HOLD"
        passed+=ok
        print(("PASS " if ok else "FAIL ")+name)
    print(f"NTPC_REQUIRED_LABELS {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("Usage: test_ntpc_required_labels_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:
        source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
