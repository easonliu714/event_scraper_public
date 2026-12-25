#!/usr/bin/env python3
"""Existing synthetic NTPC CSV paired exact structural location."""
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
    address=baseline["address"];venue=baseline["place"]
    def pair(role,value):return f'<dt>{role}</dt><dd>{value}</dd>'
    a=pair("活動地址",address);v=pair("活動場地",venue)
    cases=[
      ("exact address",a,True,address,"LIST_DETAIL_ADDRESS_MATCH"),
      ("exact venue",v,True,venue,"LIST_DETAIL_VENUE_MATCH"),
      ("generic address",pair("活動地點",address),True,address,"LIST_DETAIL_ADDRESS_MATCH"),
      ("generic venue",pair("活動地點",venue),True,venue,"LIST_DETAIL_VENUE_MATCH"),
      ("both exact address precedence",a+v,True,address,"LIST_DETAIL_ADDRESS_MATCH"),
      ("wrong address but independent venue",pair("活動地址","其他地址")+v,True,venue,"LIST_DETAIL_VENUE_MATCH"),
      ("wrong venue but independent address",pair("活動場地","其他場地")+a,True,address,"LIST_DETAIL_ADDRESS_MATCH"),
      ("address suffix",pair("活動地址",address+"之2"),False,None,None),
      ("address floor suffix",pair("活動地址",address+" 2樓"),False,None,None),
      ("venue suffix",pair("活動場地",venue+"A館"),False,None,None),
      ("generic address suffix",pair("活動地點",address+"之2"),False,None,None),
      ("duplicate exact address",a+a,True,address,"LIST_DETAIL_ADDRESS_MATCH"),
      ("duplicate same address synonym",a+pair("地址",address),True,address,"LIST_DETAIL_ADDRESS_MATCH"),
      ("conflicting address synonym",a+pair("地址",address+"之2")+v,False,None,None),
      ("conflicting venue alias",v+pair("場地","其他場地")+a,False,None,None),
      ("conflicting generic",pair("活動地點",venue)+pair("活動地點",address),False,None,None),
      ("hidden conflict",a+"<div hidden>"+pair("活動地址","其他地址")+"</div>",True,address,"LIST_DETAIL_ADDRESS_MATCH"),
      ("nested multiline exact",'<dt><b>活動地址</b>：</dt><dd><span>新北市</span>\n<strong>板橋區測試路1號</strong></dd>',True,address,"LIST_DETAIL_ADDRESS_MATCH"),
      ("unstructured location",f"<p>活動地址 {address}</p>",False,None,None),
      ("extra ambiguous dd",a+"<dd>其他地址</dd>",False,None,None),
      ("cross dl",f"<dt>活動地址</dt></dl><dl><dd>{address}</dd>",False,None,None),
      ("nested unrelated dl",f"<dl>{a}</dl>",False,None,None),
      ("intervening paragraph",a.replace("</dt>","</dt><p>其他</p>"),False,None,None),
      ("unrelated orphan dd before valid dl","</dl><dd>其他說明</dd><dl>"+a,True,address,"LIST_DETAIL_ADDRESS_MATCH"),
      ("LIST only unchanged",None,True,venue,"LIST_ONLY"),
    ]
    passed=0
    for name,body,accepted,location,evidence in cases:
        row=dict(baseline)
        original=copy.deepcopy(row)
        target=io.StringIO(newline="")
        w=csv.DictWriter(target,fieldnames=list(row));w.writeheader();w.writerow(row)
        raw=target.getvalue().encode()
        kw={"detail_hold":"NOT_ATTEMPTED"}
        if body is not None:
            detail=(f'<main><h1>{row["title"]}</h1><dl>{body}</dl></main>').encode()
            kw={"detail":detail,"detail_url":row["aboutUrl"],"detail_sha256":hashlib.sha256(detail).hexdigest()}
        try:
            d=env["_ntpc_candidate_review"](listing=raw,list_url=env["_NTPC_LIST"]+"?page=0&size=100",
                   event_id=eid,list_sha256=hashlib.sha256(raw).hexdigest(),as_of=env["utc"]("2026-12-12T15:00:00+08:00"),**kw)
            out,=d["review_rows"]
            ok=accepted and out["title"]==row["title"] and out["location"]==location
            ok=ok and out["_candidate"]["field_evidence"]["Location"]==evidence
            ok=ok and d["release_state"]==env["HOLD"] and d["native_get"]==d["published_delta"]==0
            ok=ok and d["commit_permitted"] is False and row==original
        except ValueError as exc:
            ok=not accepted and str(exc)=="NTPC_DETAIL_LOCATION_HOLD"
        passed+=ok
        print(("PASS " if ok else "FAIL ")+name)
    print(f"NTPC_DETAIL_LOCATION_EXACT {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2:
        raise SystemExit("Usage: test_ntpc_detail_location_exact_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:
        source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
