#!/usr/bin/env python3
"""Existing synthetic NTPC CSV LIST and paired email-only label privacy."""
import ast
import copy
import csv
import hashlib
import io
import json
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit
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
    funcs = {"_RawPairHTML","_TourismDetail","utc","_tourism_match_hash","_open_data_detail_is_held","_mark_open_data_list_only",
             "_ntpc_day","_ntpc_candidate_review","_ce_has_visible_label"}
    tree = ast.parse(source)
    keep, seen = [], set()
    for n in tree.body:
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in funcs:
            keep.append(n)
            seen.add(n.name)
        elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in const:
            keep.append(n)
            seen.add(n.targets[0].id)
    assert seen == const | funcs, (const|funcs)-seen
    env = {"re":re,"datetime":datetime,"timedelta":timedelta,"timezone":timezone,"hashlib":hashlib,"HTMLParser":HTMLParser,"urljoin":urljoin,"urlsplit":urlsplit}
    exec(compile(ast.Module(body=keep,type_ignores=[]),"<exact source subset>","exec"),env)
    eid="a"*32
    baseline = {"id":eid,"title":"合成展覽","activeDate":"12/01/2026",
                "activeEndDate":"12/30/2026","className":"藝文休閒","author":"新北市立圖書館",
                "place":"示範展覽室","address":"新北市板橋區測試路1號",
                "aboutUrl":env["_NTPC_DETAIL"]+eid,"modifiedDate":"2026-12-01",
                "people1Mail":"unused@example.invalid"}
    # Same synthetic source fixture: the separate email column is already ignored.
    # Reuse it inside fields that are actually emitted, without any source capture.
    mail="unused@example.invalid"
    cases=[
      ("LIST exact",{},False,True,"藝文休閒"),
      ("LIST dates and digits",{"title":"2026-12-13 展覽 00812345678","place":"測試路123號"},False,True,"藝文休閒"),
      ("LIST punctuation and @ without email",{"title":"Art @ 2026","place":"館 A.B"},False,True,"藝文休閒"),
      ("LIST title email",{"title":"合成展覽 "+mail},False,False,None),
      ("LIST place email",{"place":mail+" 展覽室"},False,False,None),
      ("LIST category email",{"className":"藝文 "+mail},False,True,None),
      ("LIST absent category",{"className":""},False,True,None),
      ("LIST ignored address email",{"address":mail},False,True,"藝文休閒"),
      ("LIST ignored author email",{"author":mail},False,True,"藝文休閒"),
      ("PAIR exact",{},True,True,"藝文休閒"),
      ("PAIR numeric address",{"address":"新北市板橋區測試路123號"},True,True,"藝文休閒"),
      ("PAIR title email",{"title":"合成展覽 "+mail},True,False,None),
      ("PAIR location address email",{"address":"測試路1號 "+mail},True,False,None),
      ("PAIR venue email",{"place":"展覽室 "+mail},True,False,None),
      ("PAIR category email",{"className":"藝文 "+mail},True,False,None),
    ]
    passed=0
    for name,changes,pair,accepted,category in cases:
        row=dict(baseline,**changes)
        original=copy.deepcopy(row)
        target=io.StringIO(newline="")
        w=csv.DictWriter(target,fieldnames=list(row));w.writeheader();w.writerow(row)
        raw=target.getvalue().encode()
        kw={"detail_hold":"NOT_ATTEMPTED"}
        if pair:
            role,place=("活動場地",row["place"]) if name=="PAIR venue email" else ("活動地址",row["address"])
            detail=(f'<main><h1>{row["title"]}</h1><dl><dt>{role}</dt><dd>{place}</dd></dl></main>').encode()
            kw={"detail":detail,"detail_url":row["aboutUrl"],"detail_sha256":hashlib.sha256(detail).hexdigest()}
        try:
            d=env["_ntpc_candidate_review"](listing=raw,list_url=env["_NTPC_LIST"]+"?page=0&size=100",
                   event_id=eid,list_sha256=hashlib.sha256(raw).hexdigest(),as_of=env["utc"]("2026-12-12T15:00:00+08:00"),**kw)
            out,=d["review_rows"]
            expected_location=row["address"] if pair else row["place"]
            ok=accepted and out["title"]==row["title"] and out["location"]==expected_location
            ok=ok and out["_candidate"]["source_category"]==category
            ok=ok and out["_candidate"]["field_evidence"]["Category"]==("LIST_ONLY" if category else "UNKNOWN")
            ok=ok and mail not in json.dumps(d,ensure_ascii=False)
            ok=ok and d["release_state"]==env["HOLD"] and d["native_get"]==d["published_delta"]==0
            ok=ok and d["commit_permitted"] is False and row==original
        except ValueError as exc:
            ok=not accepted and str(exc)=="NTPC_REQUIRED_FIELDS_HOLD"
        passed+=ok
        print(("PASS " if ok else "FAIL ")+name)
    print(f"NTPC_EMAIL_LABEL_PRIVACY {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("Usage: test_ntpc_email_label_privacy_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:
        source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
