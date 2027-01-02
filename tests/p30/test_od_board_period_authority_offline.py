#!/usr/bin/env python3
"""Pure Board timestamp admission from existing synthetic City/Tourism LIST fixtures."""
import ast, copy, hashlib, json, re, sys
from datetime import datetime, timedelta, timezone
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit

def audit(event,_args):
    if event.startswith(("socket.","subprocess.","sqlite3.connect")):
        raise RuntimeError("unexpected side effect "+event)

def run(source):
    constants={"HOLD","_TOURISM_7778","_TOURISM_LICENSE","_TOURISM_ID","_TOURISM_TZ",
       "_TOURISM_LIST_CAP","_TOURISM_DETAIL_CAP","_OPEN_DATA_DETAIL_HOLDS","_NTPC_CATALOGUE","_NTPC_ID",
       "_CE_CATALOGUE","_CE_KIND","_CE_CAP","_CE_MAX_ROWS","_CE_ID","_CE_CONTACT",
       "_CITY121340_CATALOGUE","_CITY121340_KIND","_MOC6478_CATALOGUE","_MOC6478_KIND","_MOC6478_UID","_CITY121340_COUNT_FIELDS","_OD_BOARD_KIND","_OD_CLOCK"}
    names={"utc","_mark_open_data_list_only","_tourism_match_hash","_ce_safe_text","_ce_has_visible_label",
       "_ce_day","_ce_json","_city121340_required_text","_city121340_period","taipei_city_121340_list_review",
       "_od_board_catalogues","_od_period_has_ended","_od_label_key","_od_board_row","_build_open_data_review_board",
       "_od_review_clock","_gov_od_hash","_RawPairHTML","_TourismDetail","_tourism_list_record",
       "_tourism_detail_bound","_open_data_detail_is_held","tourism_7778_review"}
    tree=ast.parse(source); keep=[];seen=set()
    for n in tree.body:
        if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names:
            keep.append(n);seen.add(n.name)
        elif isinstance(n,ast.Assign) and len(n.targets)==1 and isinstance(n.targets[0],ast.Name) and n.targets[0].id in constants:
            keep.append(n);seen.add(n.targets[0].id)
    assert seen==names|constants,(names|constants)-seen
    env={"re":re,"hashlib":hashlib,"json":json,"datetime":datetime,"timedelta":timedelta,"timezone":timezone,
      "HTMLParser":HTMLParser,"urljoin":urljoin,"urlsplit":urlsplit}
    exec(compile(ast.Module(body=keep,type_ignores=[]),"<exact source subset>","exec"),env)
    as_of=env["utc"]("2026-12-12T10:00:00Z")
    def city(start,end):
        raw=json.dumps([{"DataSN":"alpha","title":"展覽測試","地點":"示範展覽室","活動開始時間":start,"活動結束時間":end}],ensure_ascii=False).encode()
        return env["taipei_city_121340_list_review"](raw=raw,list_sha256=hashlib.sha256(raw).hexdigest(),
           catalogue=env["_CITY121340_CATALOGUE"],observed_at=as_of,as_of=as_of)
    city_packet=city("2026-12-12T12:00:00+08:00","2026-12-14T20:00:00+08:00")
    day_packet=city("2026-12-12","2026-12-14")
    listing="""<EventList xmlns="https://media.taiwan.net.tw/standard/schema/2.0">
      <UpdateTime>2026-12-12T08:00:00+08:00</UpdateTime>
      <Events><Event><EventID>Event_A15010000H_999999</EventID>
      <EventName>測試市集</EventName><StartDateTime>2026-12-13T10:00:00+08:00</StartDateTime>
      <EndDateTime>2026-12-13T15:45:00+08:00</EndDateTime>
      <EventStatus>EventScheduled</EventStatus><UpdateTime>2026-12-11T08:00:00+08:00</UpdateTime>
      <PostalAddress><City>臺北市</City><Town>中正區</Town><StreetAddress>測試路1號</StreetAddress></PostalAddress>
      </Event></Events></EventList>""".encode()
    tourism=env["tourism_7778_review"](listing=listing,event_id="Event_A15010000H_999999",
        as_of=as_of,list_sha256=hashlib.sha256(listing).hexdigest(),detail_hold="NOT_ATTEMPTED")
    def board(packet):
        raw=json.dumps(packet,ensure_ascii=False).encode()
        return env["_build_open_data_review_board"]([(raw,hashlib.sha256(raw).hexdigest())],as_of)
    cases=[]
    for label,packet in (("City",city_packet),("Tourism",tourism)):
        cases.append((label+" original",packet,{},True,1,0))
        for end in ("2026-12-15T09:30:00+05:45","2026-12-15T09:30:00.123456Z",
                    "2026-12-15T09:30:00-05:30"):
            cases.append((label+" valid "+end,packet,{"period_end_at":end},True,1,0))
        cases.append((label+" expired canonical",packet,{"period_start_at":"2026-12-10T00:00:00Z",
                     "period_end_at":"2026-12-11T00:00:00Z"},True,0,1))
        for field,bad in (("period_start_at","2026-12-10T00:00:00+08:60"),
           ("period_end_at","2026-12-15T09:30:00+08:60"),("period_end_at","2026-12-15T09:30:00-00:00"),
           ("period_end_at","2026-12-15X09:30:00Z"),("period_end_at","2026-12-15T24:00:00Z")):
            cases.append((label+" invalid "+field+" "+bad,packet,{field:bad},False,0,0))
        cases.append((label+" malformed expired",packet,{"period_start_at":"2026-12-10T00:00:00Z",
                     "period_end_at":"2026-12-11T00:00:00+08:60"},False,0,0))
    cases.append(("City calendar unchanged",day_packet,{},True,1,0))
    passed=0
    for label,packet,edits,valid,ncards,expired in cases:
        current=copy.deepcopy(packet)
        current["review_rows"][0]["_candidate"].update(edits)
        before=copy.deepcopy(current)
        try:
            result=board(current)
            ok=valid and len(result["cards"])==ncards and result["coverage"]["expired_rows"]==expired
            ok=ok and result["release_state"]==env["HOLD"] and result["native_get"]==result["published_delta"]==0
            if valid and ncards and "period_end_at" in edits:
                ok=ok and result["cards"][0]["period_end"]==env["utc"](edits["period_end_at"]).isoformat()
        except ValueError:
            ok=not valid
        ok=ok and current==before
        passed+=ok;print(("PASS " if ok else "FAIL ")+label)
    print(f"OD_BOARD_PERIOD_AUTHORITY {passed}/{len(cases)}")
    return passed==len(cases)

if __name__=="__main__":
    if len(sys.argv)!=2:raise SystemExit("Usage: test_od_board_period_authority_offline.py <source.py>")
    with open(sys.argv[1],encoding="utf-8") as f:source=f.read()
    sys.addaudithook(audit)
    sys.exit(0 if run(source) else 1)
