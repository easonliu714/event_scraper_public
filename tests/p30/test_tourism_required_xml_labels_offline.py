#!/usr/bin/env python3
"""Existing synthetic Tourism LIST required XML component visibility."""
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
    labels={"EventName":"測試市集","City":"臺北市","Town":"中正區","StreetAddress":"測試路1號"}
    cases=[("original",None,None,True),
           ("visible multilingual title","EventName","Cafe\u0301 市集👩\u200d🎨",True),
           ("visible numeric street","StreetAddress","測試路123號",True),
           ("visible mixed city","City","\u2800臺北市",True),
           ("visible symbol title","EventName","★",True)]
    for tag in labels:
        for desc,val in (("zero width","\u200b\u200d"),("blank glyph","\u2800\u3164"),("marks","\u0301\ufe0f"),("space"," ")):
            cases.append((tag+" "+desc,tag,val,False))
    passed=0
    for desc,tag,val,accepted in cases:
        current=dict(labels)
        if tag:current[tag]=val
        body=listing if tag is None else listing.replace(
             (f"<{tag}>{labels[tag]}</{tag}>").encode(),(f"<{tag}>{val}</{tag}>").encode())
        try:
            result=env["tourism_7778_review"](listing=body,event_id=eid,
             as_of=env["utc"]("2026-12-12T15:00:00+08:00"),list_sha256=hashlib.sha256(body).hexdigest(),
             detail_hold="NOT_ATTEMPTED")
            row,=result["review_rows"]
            ok=accepted and row["title"]==current["EventName"] and row["location"]=="".join(current[k] for k in ("City","Town","StreetAddress"))
            ok=ok and row["_candidate"]["field_evidence"]["Title"]=="LIST_ONLY"
            ok=ok and row["_candidate"]["field_evidence"]["Location"]=="LIST_ONLY"
            ok=ok and result["native_get"]==result["published_delta"]==result["independently_accepted_fields"]==0
            ok=ok and result["commit_permitted"] is False and result["release_state"]==env["HOLD"]
        except ValueError as exc:
            ok=not accepted and str(exc)=="TOURISM_FIELD_HOLD:"+tag
        passed+=ok;print(("PASS " if ok else "FAIL ")+desc)
    print(f"TOURISM_REQUIRED_XML_LABELS {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("Usage: test_tourism_required_xml_labels_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
