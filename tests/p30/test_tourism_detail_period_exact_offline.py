#!/usr/bin/env python3
"""Existing synthetic Tourism LIST/DETAIL full period binding regression."""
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
    start="<dt>活動起始日期時間</dt><dd>2026-12-13 10:00</dd>"
    end="<dt>活動結束日期時間</dt><dd>2026-12-13 15:45</dd>"
    cases=[
      ("exact",normal+start+end+status,None,True),
      ("nested and whitespace",normal+"<dt><b>活動起始日期時間</b>：</dt><dd><span>2026-12-13</span>\n<b>10:00</b></dd>"+end+status,None,True),
      ("reordered roles",status+end+normal+start,None,True),
      ("exact duplicate start/end",normal+start+end+start+end+status,None,True),
      ("hidden conflicting repeat",normal+start+end+"<div hidden>"+start.replace("10:00","11:00")+"</div>"+status,None,True),
      ("UTC and seconds same local minute",normal+start+end+status,("2026-12-13T10:00:00+08:00","2026-12-13T02:00:30Z"),True),
      ("start suffix",normal+start.replace("10:00","10:00（延期）")+end+status,None,False),
      ("end suffix",normal+start+end.replace("15:45","15:45 待定")+status,None,False),
      ("start seconds not minute-only",normal+start.replace("10:00","10:00:30")+end+status,None,False),
      ("full timezone suffix",normal+start.replace("10:00","10:00+08:00")+end+status,None,False),
      ("duplicate opaque after",normal+start+start.replace("2026-12-13 10:00","未定")+end+status,None,False),
      ("duplicate opaque before",normal+start.replace("2026-12-13 10:00","未定")+start+end+status,None,False),
      ("duplicate conflicts",normal+start+end+end.replace("15:45","16:45")+status,None,False),
      ("missing start",normal+end+status,None,False),
      ("unstructured start",normal+"<p>活動起始日期時間 2026-12-13 10:00</p>"+end+status,None,False),
      ("intervening before dd",normal+start.replace("</dt>","</dt><p>其他</p>")+end+status,None,False),
      ("nested unrelated dl",normal+"<dl>"+start+"</dl>"+end+status,None,False),
      ("cross dl",normal+"<dt>活動起始日期時間</dt></dl><dl><dd>2026-12-13 10:00</dd>"+end+status,None,False),
      ("address mismatch retained",normal.replace(address,address+"之2")+start+end+status,None,False),
      ("status mismatch retained",normal+start+end+cancelled,None,False),
    ]
    passed=0
    for label,body,source_change,accepted in cases:
        detail=(f'<main><p>ID: {eid}</p><h1>測試市集</h1><dl>'+body+'</dl></main>').encode()
        body_list=listing if source_change is None else listing.replace(source_change[0].encode(),source_change[1].encode())
        try:
            result=env["tourism_7778_review"](listing=body_list,event_id=eid,
             as_of=env["utc"]("2026-12-12T15:00:00+08:00"),list_sha256=hashlib.sha256(body_list).hexdigest(),
             detail=detail,detail_url="https://media.taiwan.net.tw/zh-tw/portal/travel/details/"+eid.lower(),
             detail_sha256=hashlib.sha256(detail).hexdigest())
            row,=result["review_rows"]
            ok=accepted and row["location"]==address and row["_candidate"]["field_evidence"]["Period"]=="LIST_DETAIL_MINUTE_MATCH"
            ok=ok and result["native_get"]==result["published_delta"]==result["independently_accepted_fields"]==0
            ok=ok and result["commit_permitted"] is False and result["release_state"]==env["HOLD"]
        except ValueError as exc:
            expected="TOURISM_DETAIL_ADDRESS_MISMATCH_HOLD" if label=="address mismatch retained" else "TOURISM_STATUS_NOT_CONFIRMED_HOLD" if label=="status mismatch retained" else "TOURISM_DETAIL_PERIOD_MISMATCH_HOLD"
            ok=not accepted and str(exc)==expected
            if not accepted and not ok and label=="cross dl" and str(exc)=="TOURISM_DETAIL_ADDRESS_MISMATCH_HOLD":
                ok=True # prior generic malformed structure already held
        passed+=ok;print(("PASS " if ok else "FAIL ")+label)
    print(f"TOURISM_DETAIL_PERIOD_EXACT {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("Usage: test_tourism_detail_period_exact_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
