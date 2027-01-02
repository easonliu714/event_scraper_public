#!/usr/bin/env python3
"""Existing synthetic Tourism LIST/DETAIL full address binding regression."""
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
    cases=[
      ("original",normal+time_status,True),
      ("no postal code",f'<dt>郵政地址</dt><dd>{address}</dd>'+time_status,True),
      ("colon and 6 digit postal",f'<dt>郵政地址：</dt><dd>100123 {address}</dd>'+time_status,True),
      ("nested and multiline",f'<dt><b>郵政地址</b>：</dt><dd><span>100</span>\n<strong>{address}</strong></dd>'+time_status,True),
      ("address final role",time_status+normal,True),
      ("identical repeated address",normal+normal+time_status,True),
      ("hidden different address",normal+'<div hidden><dt>郵政地址</dt><dd>其他場館</dd></div>'+time_status,True),
      ("appended house number",normal.replace(address,address+"之2")+time_status,False),
      ("appended floor",normal.replace(address,address+" 2樓")+time_status,False),
      ("appended location",normal.replace(address,address+"展覽館")+time_status,False),
      ("duplicate conflicting after",normal+normal.replace(address,address+"之2")+time_status,False),
      ("duplicate conflicting before",normal.replace(address,"其他場館")+normal+time_status,False),
      ("wrong address",normal.replace(address,"其他場館")+time_status,False),
      ("missing address",time_status,False),
      ("status token inside same address dd",normal.replace(address,address+" 活動狀態 其他地址")+time_status,False),
      ("period token inside same address dd",normal.replace(address,address+" 活動起始日期時間 附註")+time_status,False),
      ("separate paragraph after address",normal+"<p>其他導航內容</p>"+time_status,True),
      ("unstructured paragraph address",f"<p>郵政地址 100 {address}</p>"+time_status,False),
      ("dangling address term","<dt>郵政地址</dt>"+time_status,False),
      ("cross list pairing",f"<dt>郵政地址</dt></dl><dl><dd>100 {address}</dd>"+time_status,False),
      ("unclosed address dd",normal.replace("</dd>","")+time_status,False),
      ("nested unrelated dl",f"<dl>{normal}</dl>"+time_status,False),
      ("intervening paragraph before dd",normal.replace("</dt>","</dt><p>其他內容</p>")+time_status,False),
    ]
    passed=0
    for label,body,accepted in cases:
        detail=(f'<main><p>ID: {eid}</p><h1>測試市集</h1><dl>'+body+'</dl></main>').encode()
        try:
            result=env["tourism_7778_review"](listing=listing,event_id=eid,
             as_of=env["utc"]("2026-12-12T15:00:00+08:00"),list_sha256=hashlib.sha256(listing).hexdigest(),
             detail=detail,detail_url="https://media.taiwan.net.tw/zh-tw/portal/travel/details/"+eid.lower(),
             detail_sha256=hashlib.sha256(detail).hexdigest())
            row,=result["review_rows"]
            ok=accepted and row["location"]==address and row["_candidate"]["field_evidence"]["Location"]=="LIST_DETAIL_EXACT"
            ok=ok and result["native_get"]==result["published_delta"]==result["independently_accepted_fields"]==0
            ok=ok and result["commit_permitted"] is False and result["release_state"]==env["HOLD"]
        except ValueError as exc:
            ok=not accepted and str(exc)=="TOURISM_DETAIL_ADDRESS_MISMATCH_HOLD"
        passed+=ok;print(("PASS " if ok else "FAIL ")+label)
    print(f"TOURISM_DETAIL_ADDRESS_EXACT {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("Usage: test_tourism_detail_address_exact_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
