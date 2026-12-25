#!/usr/bin/env python3
"""Existing synthetic Tourism LIST/DETAIL full status binding regression."""
import ast
import hashlib
import re
import sys
from datetime import datetime,timedelta,timezone
from html.parser import HTMLParser
from urllib.parse import urljoin,urlsplit

def audit(event,_args):
    if event.startswith(("socket.","subprocess.","sqlite3.connect")):raise RuntimeError("unexpected side effect "+event)

def run(source):
    constants={"HOLD","_TOURISM_7778","_TOURISM_LICENSE","_TOURISM_ID","_TOURISM_TZ",
               "_TOURISM_LIST_CAP","_TOURISM_DETAIL_CAP","_OPEN_DATA_DETAIL_HOLDS"}
    names={"_ce_has_visible_label","utc","_RawPairHTML","_TourismDetail","_tourism_match_hash","_tourism_list_record",
           "_tourism_detail_bound","_open_data_detail_is_held","_mark_open_data_list_only","tourism_7778_review"}
    tree=ast.parse(source)
    keep=[];seen=set()
    for n in tree.body:
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names:
            keep.append(n);seen.add(n.name)
        elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in constants:
            keep.append(n);seen.add(n.targets[0].id)
    assert seen==names|constants,(names|constants)-seen
    env={"re":re,"hashlib":hashlib,"datetime":datetime,"timedelta":timedelta,"timezone":timezone,
         "HTMLParser":HTMLParser,"urljoin":urljoin,"urlsplit":urlsplit}
    exec(compile(ast.Module(body=keep,type_ignores=[]),"<exact source subset>","exec"),env)
    eid="Event_A15010000H_999999"
    listing="""<EventList xmlns="https://media.taiwan.net.tw/standard/schema/2.0">
      <UpdateTime>2026-12-12T08:00:00+08:00</UpdateTime>
      <Events><Event><EventID>Event_A15010000H_999999</EventID>
      <EventName>測試市集</EventName><StartDateTime>2026-12-13T10:00:00+08:00</StartDateTime>
      <EndDateTime>2026-12-13T15:45:00+08:00</EndDateTime>
      <EventStatus>EventScheduled</EventStatus><UpdateTime>2026-12-11T08:00:00+08:00</UpdateTime>
      <PostalAddress><City>臺北市</City><Town>中正區</Town><StreetAddress>測試路1號</StreetAddress></PostalAddress>
      </Event></Events></EventList>""".encode()
    address="臺北市中正區測試路1號"
    normal=f'<dt>郵政地址</dt><dd>100 {address}</dd>'
    time_status="""<dt>活動起始日期時間</dt><dd>2026-12-13 10:00</dd>
      <dt>活動結束日期時間</dt><dd>2026-12-13 15:45</dd>
      <dt>活動狀態</dt><dd>活動照期舉行</dd>"""
    periods="""<dt>活動起始日期時間</dt><dd>2026-12-13 10:00</dd>
      <dt>活動結束日期時間</dt><dd>2026-12-13 15:45</dd>"""
    status="<dt>活動狀態</dt><dd>活動照期舉行</dd>"
    rescheduled="<dt>活動狀態</dt><dd>活動改期</dd>"
    cancelled="<dt>活動狀態</dt><dd>活動取消</dd>"
    cases=[
      ("scheduled",normal+periods+status,"EventScheduled",True),
      ("rescheduled",normal+periods+rescheduled,"EventRescheduled",True),
      ("colon nested",normal+periods+"<dt><b>活動狀態</b>：</dt><dd>\n<span>活動照期舉行</span></dd>","EventScheduled",True),
      ("identical status repeat",normal+periods+status+status,"EventScheduled",True),
      ("hidden contradictory status",normal+periods+status+"<div hidden>"+cancelled+"</div>","EventScheduled",True),
      ("separate unrelated paragraph",normal+periods+status+"<p>其他導覽</p>","EventScheduled",True),
      ("cancelled suffix",normal+periods+status.replace("活動照期舉行","活動照期舉行（已取消）"),"EventScheduled",False),
      ("postponed suffix",normal+periods+status.replace("活動照期舉行","活動照期舉行 已延期"),"EventScheduled",False),
      ("rescheduled suffix",normal+periods+rescheduled.replace("活動改期","活動改期（已取消）"),"EventRescheduled",False),
      ("conflicting duplicate after",normal+periods+status+cancelled,"EventScheduled",False),
      ("conflicting duplicate before",normal+periods+cancelled+status,"EventScheduled",False),
      ("actual mismatch",normal+periods+cancelled,"EventScheduled",False),
      ("missing status",normal+periods,"EventScheduled",False),
      ("unstructured status",normal+periods+"<p>活動狀態 活動照期舉行</p>","EventScheduled",False),
      ("dangling status term",normal+periods+"<dt>活動狀態</dt><p>活動照期舉行</p>","EventScheduled",False),
      ("cross dl",normal+periods+"<dt>活動狀態</dt></dl><dl><dd>活動照期舉行</dd>","EventScheduled",False),
      ("nested unrelated dl",normal+periods+"<dl>"+status+"</dl>","EventScheduled",False),
      ("intervening content",normal+periods+status.replace("</dt>","</dt><p>其他</p>"),"EventScheduled",False),
      ("address mismatch retained",normal.replace(address,address+"之2")+periods+status,"EventScheduled",False),
      ("period mismatch retained",normal+periods.replace("15:45","16:45")+status,"EventScheduled",False),
      ("wrong identity retained",normal+periods+status,"EventCancelled",False),
    ]
    passed=0
    for label,body,source_status,accepted in cases:
        detail=(f'<main><p>ID: {eid}</p><h1>測試市集</h1><dl>'+body+'</dl></main>').encode()
        body_list=listing.replace(b"EventScheduled",source_status.encode())
        try:
            result=env["tourism_7778_review"](listing=body_list,event_id=eid,
             as_of=env["utc"]("2026-12-12T15:00:00+08:00"),list_sha256=hashlib.sha256(body_list).hexdigest(),
             detail=detail,detail_url="https://media.taiwan.net.tw/zh-tw/portal/travel/details/"+eid.lower(),
             detail_sha256=hashlib.sha256(detail).hexdigest())
            row,=result["review_rows"]
            ok=accepted and row["location"]==address and row["_candidate"]["field_evidence"]["Location"]=="LIST_DETAIL_EXACT"
            ok=ok and result["native_get"]==result["published_delta"]==result["independently_accepted_fields"]==0
            ok=ok and result["commit_permitted"] is False and result["release_state"]==env["HOLD"]
        except ValueError as exc:
            ok=not accepted and str(exc) in {"TOURISM_STATUS_NOT_CONFIRMED_HOLD","TOURISM_DETAIL_ADDRESS_MISMATCH_HOLD","TOURISM_DETAIL_PERIOD_MISMATCH_HOLD"}
        passed+=ok;print(("PASS " if ok else "FAIL ")+label)
    print(f"TOURISM_DETAIL_STATUS_EXACT {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("Usage: test_tourism_detail_status_exact_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
